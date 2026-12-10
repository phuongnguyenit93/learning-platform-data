# Race condition, lost update và vi phạm bất biến

Một dịch vụ có thể vượt qua kiểm thử đơn luồng nhưng vẫn làm sai dữ liệu khi nhiều request cùng đọc và cập nhật một tài nguyên. Hai request có thể cùng thấy số lượng tồn kho bằng một rồi cùng xác nhận đơn hàng; hai worker có thể cùng xử lý một message; một giao dịch chuyển tiền có thể cập nhật tài khoản nguồn nhưng bị gián đoạn trước khi cập nhật tài khoản đích. Các request riêng lẻ đều có thể trả thành công, trong khi trạng thái cuối cùng vi phạm quy tắc nghiệp vụ.

Đây là nhóm lỗi đồng thời (concurrency bugs). Chúng thường khó tái hiện vì phụ thuộc vào thứ tự xen kẽ giữa các thao tác, thời điểm scheduler chuyển luồng, độ trễ mạng, transaction isolation, retry và failover. Một lần chạy không lỗi không chứng minh hệ thống an toàn khi có nhiều thao tác đồng thời.

Kiểm thử độ tin cậy cần xác định các bất biến nghiệp vụ, tạo interleaving có chủ đích, kiểm tra race condition và lost update, đồng thời xác minh cơ chế bảo vệ ở database, application và các service phân tán. Kết quả phải được đối chiếu từ dữ liệu cuối cùng và lịch sử thao tác, không chỉ dựa trên response của từng request.

## 1. Race condition là gì?

Race condition xảy ra khi kết quả của một thao tác phụ thuộc vào thứ tự hoặc thời điểm thực thi của các hoạt động đồng thời, trong khi thứ tự đó không được kiểm soát đủ để bảo đảm kết quả đúng.

Ví dụ, một hệ thống bán vé còn một chỗ:

1. Request A đọc available = 1.
2. Request B cũng đọc available = 1.
3. A kiểm tra đủ chỗ và quyết định đặt vé.
4. B cũng kiểm tra đủ chỗ và quyết định đặt vé.
5. Cả hai cùng ghi nhận đặt vé thành công.

Nếu không có cơ chế đồng bộ hoặc cập nhật nguyên tử, hệ thống có thể bán hai vé cho một chỗ. Mỗi request riêng lẻ đã thấy điều kiện hợp lệ, nhưng điều kiện không còn đúng tại thời điểm cả hai ghi.

Race condition không chỉ xuất hiện ở database. Nó có thể xảy ra giữa:

- Hai thread trong cùng process.
- Hai process trên cùng máy.
- Nhiều replica của một service.
- Nhiều consumer cùng đọc một queue.
- Nhiều service cập nhật cùng một business entity.
- Một thao tác nền và một request người dùng.
- Một tiến trình cũ tiếp tục ghi sau khi lease đã chuyển cho tiến trình mới.

### 1.1. Interleaving

Interleaving là cách các bước của nhiều thao tác xen kẽ nhau. Một thiết kế đúng phải bảo đảm mọi interleaving được phép đều giữ các bất biến cần thiết.

Ví dụ hai thao tác tăng bộ đếm:

```text
Giá trị ban đầu: counter = 10

Worker A: đọc counter -> 10
Worker B: đọc counter -> 10
Worker A: tính 10 + 1 -> 11
Worker B: tính 10 + 1 -> 11
Worker A: ghi 11
Worker B: ghi 11
```

Kết quả cuối là 11 dù có hai thao tác tăng thành công. Một lần cập nhật đã bị mất. Nếu các thao tác được thực hiện tuần tự, kết quả phải là 12.

### 1.2. Race không đồng nghĩa với lỗi ngẫu nhiên

Một race condition có thể tái diễn rất ổn định khi điều kiện interleaving giống nhau. Ngược lại, một lỗi ngẫu nhiên do mạng hoặc tài nguyên không nhất thiết là race condition. Để xác định nguyên nhân, cần ghi nhận:

- Các thao tác cùng truy cập tài nguyên nào.
- Những bước đọc, kiểm tra và ghi diễn ra ở đâu.
- Transaction boundary và isolation level.
- Lock, version hoặc compare-and-swap được sử dụng.
- Thứ tự bắt đầu, commit và hoàn tất.
- Retry, timeout hoặc process restart có chen vào không.

## 2. Lost update — cập nhật bị mất

Lost update xảy ra khi hai hoặc nhiều thao tác đọc cùng một phiên bản dữ liệu, tính toán kết quả riêng và ghi đè lên nhau. Một cập nhật đã được chấp nhận nhưng không còn phản ánh trong trạng thái cuối.

### 2.1. Ví dụ bộ đếm

Giả sử counter = 10. Hai request cùng thực hiện:

```text
value = read(counter)
write(counter, value + 1)
```

Nếu cả hai đọc trước khi bất kỳ request nào ghi, cả hai đều tính ra 11. Kết quả cuối chỉ tăng một đơn vị.

### 2.2. Ví dụ số dư tài khoản

Tài khoản có số dư 1.000. Hai giao dịch đồng thời:

- A trừ 200.
- B trừ 300.

Nếu cả hai đọc số dư 1.000 rồi ghi lần lượt 800 và 700, giao dịch cuối có thể ghi đè giao dịch trước. Số dư cuối là 700 thay vì 500. Nếu ledger vẫn ghi nhận cả hai giao dịch, số dư tổng hợp và số dư materialized có thể không khớp.

### 2.3. Ví dụ cập nhật hồ sơ

Hai người cùng sửa một hồ sơ:

- A đổi địa chỉ.
- B đổi số điện thoại.

Nếu mỗi client gửi toàn bộ bản ghi cũ kèm một field mới, thao tác sau có thể ghi đè thay đổi của thao tác trước. Đây vẫn là lost update dù hai người sửa hai field khác nhau.

### 2.4. Cách phát hiện

Để phát hiện lost update:

1. Tạo một giá trị ban đầu đã biết.
2. Gửi nhiều cập nhật đồng thời đến cùng một record hoặc business key.
3. Ghi lại số thao tác được xác nhận thành công.
4. Đọc trạng thái cuối từ nguồn có thẩm quyền.
5. Tính kết quả kỳ vọng theo tất cả thao tác được chấp nhận.
6. So sánh dữ liệu cuối, version và audit history.

Không chỉ kiểm tra response 200 hoặc số request thành công. Nếu mười request đều trả thành công nhưng counter chỉ tăng chín, hệ thống đã mất một cập nhật.

## 3. Bất biến nghiệp vụ (business invariants)

Bất biến là điều kiện phải luôn đúng ở mọi trạng thái hợp lệ của hệ thống. Kiểm thử đồng thời nên bắt đầu từ bất biến thay vì chỉ bắt đầu từ endpoint.

Ví dụ:

- Số dư tài khoản không được âm nếu nghiệp vụ cấm thấu chi.
- Tổng debit và credit của một giao dịch phải cân bằng.
- Số vé đã bán không vượt sức chứa.
- Một reservation chỉ được xác nhận cho một đơn hàng.
- Một idempotency key không tạo nhiều tác dụng nghiệp vụ.
- Một order đã PAID phải có payment record tương ứng.
- Một message chỉ tạo một kết quả nghiệp vụ cuối, dù có thể được giao nhiều lần.
- Version của entity không được lùi.
- Một job chỉ có một worker hợp lệ giữ quyền thực hiện tại một thời điểm.
- Số lượng hàng khả dụng không âm và không vượt tổng tồn thực tế.

### 3.1. Bất biến trạng thái và bất biến chuyển đổi

**Bất biến trạng thái** kiểm tra dữ liệu tại một thời điểm. Ví dụ available_stock >= 0.

**Bất biến chuyển đổi** kiểm tra mối quan hệ giữa trạng thái trước và sau. Ví dụ một thao tác chuyển tiền 100 phải làm tài khoản nguồn giảm 100 và tài khoản đích tăng 100, đồng thời tổng số dư không đổi.

Một hệ thống có thể thỏa bất biến trạng thái ở cuối nhưng vẫn có tác dụng phụ sai ở giữa. Ví dụ một đơn hàng được tạo hai lần rồi một bản ghi bị xóa để sửa; dữ liệu cuối có vẻ đúng nhưng hai email hoặc hai payment request đã được phát. Cần kiểm tra cả event, ledger, audit và external side effect.

### 3.2. Invariant cần được kiểm tra tại đúng phạm vi

Một invariant có thể áp dụng:

- Trong một row hoặc entity.
- Giữa nhiều row trong cùng database.
- Trên một aggregate hoặc tenant.
- Giữa nhiều service.
- Trên toàn hệ thống hoặc một khoảng thời gian.

Nếu invariant nằm trên nhiều row, kiểm tra riêng từng row có thể không phát hiện vi phạm. Nếu invariant nằm giữa nhiều service, một truy vấn database đơn lẻ không đủ; cần đối soát theo business key hoặc workflow ID.

## 4. Các dạng lỗi đồng thời thường gặp

| Dạng lỗi | Mô tả | Ví dụ |
|---|---|---|
| Lost update | Ghi đè một cập nhật đã được chấp nhận | Hai request tăng counter |
| Dirty read | Đọc dữ liệu chưa commit từ transaction khác | Đọc số dư tạm thời rồi transaction nguồn rollback |
| Non-repeatable read | Cùng một row cho kết quả khác trong một transaction | Đọc giá trước và sau khi transaction khác cập nhật |
| Phantom read | Truy vấn cùng điều kiện nhưng tập row thay đổi | Đếm reservation hai lần thấy số lượng khác |
| Write skew | Các transaction đọc cùng snapshot và ghi các row khác nhau làm vi phạm invariant chung | Hai bác sĩ cùng rời ca trực vì mỗi người thấy còn người kia |
| Check-then-act race | Kiểm tra điều kiện rồi hành động nhưng điều kiện thay đổi giữa hai bước | Kiểm tra tồn kho rồi tạo reservation |
| TOCTOU | Time-of-check và time-of-use cách nhau, trạng thái có thể đổi | Kiểm tra quyền file rồi mở file sau khi path bị thay |
| Duplicate execution | Cùng một tác dụng nghiệp vụ được thực hiện nhiều lần | Hai worker cùng xử lý một job |
| Stale write | Client hoặc replica cũ ghi đè phiên bản mới | Form cũ lưu lại toàn bộ record |
| Split ownership | Hai worker cùng tin rằng mình giữ quyền xử lý | Lease hết hạn nhưng worker cũ vẫn ghi |

Không phải mọi hệ quản trị dữ liệu đều cho phép mọi anomaly ở mọi isolation level. Cần đọc semantics của database đang dùng và tạo test để xác minh hành vi thực tế.

## 5. Write skew và vi phạm invariant nhiều bản ghi

Write skew là anomaly có thể xảy ra khi hai transaction cùng đọc một snapshot thỏa invariant, sau đó cập nhật các bản ghi khác nhau khiến trạng thái kết hợp không còn hợp lệ.

Ví dụ lịch trực có hai nhân viên A và B, quy tắc yêu cầu luôn có ít nhất một người trực:

1. Transaction A đọc thấy A và B đều đang trực.
2. Transaction B cũng đọc thấy A và B đều đang trực.
3. A đặt trạng thái của A thành OFF.
4. B đặt trạng thái của B thành OFF.
5. Hai transaction ghi các row khác nhau và cùng commit.

Mỗi transaction có thể không xung đột ở mức row, nhưng trạng thái cuối không còn ai trực. Một invariant trên tập dữ liệu đã bị vi phạm.

Các cách bảo vệ có thể gồm:

- Dùng isolation level đủ mạnh như SERIALIZABLE nếu database hỗ trợ và chi phí phù hợp.
- Khóa một row đại diện cho invariant hoặc aggregate.
- Thiết kế dữ liệu để các thao tác tranh chấp cùng một constraint/record.
- Dùng constraint hoặc trigger phù hợp.
- Chuyển quyết định vào một service/transaction có quyền sở hữu invariant.

Không nên thêm lock tùy tiện mà không xác định invariant đang bảo vệ. Khóa sai phạm vi có thể vẫn để lọt write skew hoặc làm giảm throughput quá mức.

## 6. Transaction isolation và giới hạn của từng mức

Isolation level xác định mức độ các transaction đồng thời có thể quan sát tác động của nhau. Tên gọi và chi tiết triển khai có thể khác giữa các database.

| Mức isolation | Bảo đảm khái quát | Điểm cần kiểm thử |
|---|---|---|
| Read Uncommitted | Có thể đọc dữ liệu chưa commit trong hệ thống hỗ trợ mức này | Dirty read và dữ liệu tạm thời |
| Read Committed | Chỉ đọc dữ liệu đã commit; các lần đọc có thể thấy phiên bản mới | Non-repeatable read, lost update tùy cách cập nhật và database |
| Repeatable Read | Giữ tính ổn định của row đã đọc theo semantics của database | Phantom và write skew tùy implementation |
| Snapshot Isolation | Transaction đọc snapshot nhất quán; xung đột ghi có thể bị phát hiện | Write skew trên các row khác nhau |
| Serializable | Kết quả tương đương một thứ tự tuần tự hợp lệ | Serialization failure, retry và throughput |

Không suy luận chỉ từ tên isolation level. Ví dụ, Repeatable Read của một database có thể dùng snapshot isolation; database khác có thể dùng khóa hoặc cơ chế khác. Cần xác minh tài liệu và hành vi của engine cụ thể.

### 6.1. Serializable có thể yêu cầu retry

Database có thể từ chối một transaction để bảo đảm kết quả tương đương thực thi tuần tự. Ứng dụng phải nhận diện serialization failure và retry toàn bộ transaction theo chính sách.

Kiểm thử cần xác minh:

- Transaction bị từ chối không để lại tác dụng một phần.
- Retry chạy lại toàn bộ logic từ snapshot mới.
- Retry có giới hạn và backoff.
- Side effect bên ngoài không bị lặp khi transaction được retry.
- Nếu hết retry budget, caller nhận lỗi rõ và workflow không bị đánh dấu thành công.

Không retry chỉ câu lệnh cuối nếu quyết định nghiệp vụ phụ thuộc vào các giá trị đã đọc trước đó. Phải chạy lại toàn bộ đơn vị transaction theo hợp đồng.

## 7. Các cơ chế bảo vệ lost update và race condition

### 7.1. Atomic operation

Nếu database hỗ trợ cập nhật nguyên tử, hãy để phép tính và ghi diễn ra trong cùng một câu lệnh thay vì đọc về ứng dụng rồi ghi lại.

Ví dụ tăng counter:

```sql
UPDATE counters
SET value = value + 1
WHERE counter_id = 'requests';
```

Ví dụ trừ tồn kho có điều kiện:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42'
  AND available >= 1;
```

Ứng dụng kiểm tra số row được cập nhật. Nếu không có row nào được cập nhật, điều kiện không còn đúng hoặc SKU không tồn tại. Cần phân biệt hai trường hợp nếu nghiệp vụ yêu cầu.

Atomic update giảm cửa sổ race giữa đọc và ghi. Tuy nhiên, nó không tự giải quyết invariant trải rộng nhiều bảng hoặc nhiều service.

### 7.2. Optimistic concurrency control

Optimistic locking dùng version hoặc token để phát hiện record đã thay đổi kể từ lúc đọc.

Ví dụ:

```sql
UPDATE account_profile
SET phone = '0900000000',
    version = version + 1
WHERE account_id = 'A-100'
  AND version = 7;
```

Nếu row count bằng 1, cập nhật đã áp dụng trên version dự kiến. Nếu bằng 0, record đã đổi hoặc không còn tồn tại; ứng dụng phải đọc lại, merge hoặc báo conflict theo nghiệp vụ.

Điều cần kiểm thử:

- Hai cập nhật cùng version không thể cùng ghi thành công nếu policy yêu cầu một winner.
- Client nhận conflict không âm thầm ghi đè dữ liệu mới.
- Retry đọc version mới và tính lại đúng.
- Version không bị reset hoặc lùi sau restore/failover.
- Mọi đường ghi đều tuân thủ version check.

Một endpoint dùng optimistic locking nhưng một background job khác bỏ qua version condition vẫn có thể gây lost update.

### 7.3. Pessimistic locking

Pessimistic locking khóa tài nguyên trước khi đọc hoặc cập nhật để ngăn transaction khác thực hiện thao tác xung đột trong thời gian khóa.

Ví dụ:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE sku = 'SKU-42'
FOR UPDATE;

-- Kiểm tra available và cập nhật trong cùng transaction.

COMMIT;
```

Khóa cần được giữ trong transaction và nhả khi commit hoặc rollback. Kiểm thử phải xem:

- Transaction khác có thực sự phải chờ hoặc bị từ chối không?
- Lock timeout có được xử lý đúng?
- Deadlock có được phát hiện và retry an toàn?
- Transaction có giữ lock quá lâu do gọi network bên trong không?
- Lock có được giải phóng khi process hoặc connection bị ngắt không?

Không giữ database lock trong khi gọi external API lâu nếu có thể tránh. Điều đó có thể làm lock contention lan rộng và cạn connection pool.

### 7.4. Unique constraint và conditional write

Một số race có thể được bảo vệ tốt nhất bằng constraint ở nơi dữ liệu được ghi:

- Unique constraint cho idempotency key.
- Unique constraint cho một reservation active trên business key.
- Check constraint cho giá trị không âm.
- Conditional update để chỉ chuyển trạng thái từ PENDING sang CONFIRMED một lần.

Ví dụ chuyển trạng thái có điều kiện:

```sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE order_id = 'ORD-501'
  AND status = 'PENDING';
```

Ứng dụng chỉ coi chuyển trạng thái thành công nếu có đúng một row được cập nhật. Lần cập nhật tiếp theo không thể chuyển lại từ PENDING vì điều kiện không còn đúng.

### 7.5. Compare-and-swap

Compare-and-swap (CAS) cập nhật giá trị chỉ khi giá trị hiện tại vẫn bằng giá trị đã quan sát. CAS thường dùng trong atomic variable, cache, key-value store hoặc API có ETag/version.

Ví dụ HTTP:

- Client đọc resource với version/ETag v7.
- Client gửi cập nhật kèm If-Match: v7.
- Server chỉ ghi nếu version vẫn là v7.
- Nếu resource đã đổi, server trả conflict/precondition failed.

Kiểm thử cần xác minh hai client cùng gửi v7 không thể cùng ghi đè thành công theo cùng điều kiện.

## 8. Concurrency ở nhiều service và worker

### 8.1. Idempotency không giống mutual exclusion

Idempotency bảo đảm lặp lại cùng operation identity không tạo thêm tác dụng nghiệp vụ. Mutual exclusion giới hạn số thao tác được thực hiện đồng thời trên một tài nguyên. Hai cơ chế giải quyết vấn đề khác nhau.

Ví dụ, hai worker nhận cùng một message:

- Idempotency/deduplication giúp lần xử lý lặp không tạo thêm payment.
- Lock hoặc partition ownership giúp tránh hai worker cùng xử lý trong cùng thời điểm.

Hệ thống vẫn cần idempotency ngay cả khi có lock, vì worker có thể crash sau commit nhưng trước ack. Ngược lại, idempotency không ngăn hai worker cùng tiêu thụ CPU, giữ lock hoặc gửi request đến dependency đồng thời.

### 8.2. Distributed lock và lease

Distributed lock có thể dùng để điều phối quyền xử lý giữa nhiều instance. Một lease thường có thời hạn; nếu worker không gia hạn, quyền có thể được chuyển cho worker khác.

Rủi ro:

- Worker cũ bị pause lâu và không biết lease đã hết hạn.
- Worker mới nhận lease và bắt đầu xử lý.
- Worker cũ tiếp tục chạy và ghi sau khi tỉnh lại.
- Cả hai worker cùng thực hiện side effect.

Một lock chỉ ở control plane không đủ nếu nơi ghi không kiểm tra quyền hiện hành. Có thể dùng fencing token tăng dần; storage hoặc service đích chỉ chấp nhận thao tác có token mới nhất.

### 8.3. Queue và partition ownership

Consumer group thường phân chia partition hoặc message giữa worker. Khi rebalance, một partition có thể chuyển từ worker cũ sang worker mới. Kiểm thử cần xác minh:

- Worker cũ dừng xử lý partition sau khi mất quyền.
- Offset chỉ commit đến vị trí đã xử lý bền vững.
- Worker mới bắt đầu từ checkpoint hợp lệ.
- Message có thể được giao lại nhưng không tạo tác dụng phụ trùng.
- Ordering theo partition được giữ nếu nghiệp vụ yêu cầu.

### 8.4. Nhiều service cập nhật cùng một nghiệp vụ

Nếu nhiều service cùng ghi trạng thái của một business entity, cần xác định owner của từng field hoặc aggregate. Tránh để hai service cùng quyết định một invariant mà không có giao thức phối hợp.

Có thể dùng:

- Một service sở hữu state transition.
- Command có version và điều kiện.
- Event có sequence/version.
- Saga với compensation.
- Reconciliation để phát hiện sai lệch.

Một hệ thống có eventual consistency có thể tạm thời có trạng thái khác nhau giữa service. Điều cần kiểm tra là trạng thái hội tụ theo thời hạn và không vi phạm các invariant không được phép tạm thời phá vỡ.

## 9. Thiết kế kiểm thử đồng thời có thể tái lập

### 9.1. Xác định tài nguyên tranh chấp

Trước khi tạo tải, ghi rõ:

- Entity, row, key, partition hoặc aggregate bị tranh chấp.
- Các thao tác đọc/ghi liên quan.
- Invariant phải giữ.
- Transaction boundary.
- Isolation level và cơ chế khóa/version.
- Những thao tác có thể retry hoặc có side effect.

Nếu không biết tài nguyên tranh chấp, một bài stress test lớn có thể tạo nhiều tải nhưng không kích hoạt đúng race cần tìm.

### 9.2. Dùng barrier để ép interleaving

Một test có thể dùng barrier hoặc latch để đồng bộ nhiều worker tại điểm quan trọng:

1. Khởi tạo một record với giá trị đã biết.
2. Mở hai database session độc lập.
3. Cho cả hai session đọc cùng version.
4. Dừng cả hai tại barrier sau bước đọc.
5. Đồng thời cho phép hai session tiếp tục ghi.
6. Đọc trạng thái cuối và kiểm tra invariant.

Cách này làm race dễ tái hiện hơn so với chỉ tăng số request ngẫu nhiên. Barrier chỉ dùng trong test harness; không thêm logic chờ vào production code.

### 9.3. Thử nhiều mức concurrency

Chạy các mức:

- Một worker để xác nhận baseline.
- Hai worker để ép race đơn giản.
- Số worker vừa phải để kiểm tra lock contention.
- Mức cao hơn để kiểm tra throughput, queue và tail latency.
- Hot key để nhiều thao tác tranh chấp cùng tài nguyên.
- Phân phối key rộng để so sánh với tải ít tranh chấp.

Ghi concurrency thực tế, không chỉ số thread được cấu hình. Connection pool, scheduler và giới hạn worker có thể làm số thao tác thực sự đồng thời thấp hơn mong đợi.

### 9.4. Kiểm tra cả thứ tự khác nhau

Với hai thao tác A và B, thử:

- A bắt đầu trước, B commit trước.
- B bắt đầu trước, A commit trước.
- Cả hai đọc cùng snapshot.
- Một thao tác bị delay trước commit.
- Một thao tác timeout sau commit.
- Một thao tác retry trong lúc thao tác kia vẫn chạy.
- Process restart hoặc failover ở giữa.

Một test chỉ chạy một interleaving có thể bỏ sót các đường thực thi khác.

### 9.5. Stress test và deterministic test

**Deterministic concurrency test** cố ý đồng bộ các worker để tạo một interleaving cụ thể. Nó hữu ích để tái hiện race đã biết.

**Stress test** tạo tải lớn hoặc nhiều interleaving khác nhau để tìm lỗi chưa biết. Nó hữu ích cho khám phá nhưng có thể khó tái hiện.

Nên dùng cả hai:

- Deterministic test để kiểm chứng cơ chế bảo vệ.
- Stress test để khám phá race dưới nhiều lịch thực thi.
- Khi phát hiện lỗi, ghi seed, request ID, transaction ID, thứ tự event và thời điểm để tái lập.

## 10. Ví dụ test: hai request đặt chỗ cuối cùng

Giả sử bảng inventory có một SKU với available = 1. Hai request đồng thời muốn giữ một sản phẩm.

### 10.1. Bất biến

Sau khi cả hai request hoàn tất:

- Số reservation thành công không vượt một.
- available không âm.
- Tổng số lượng đã giữ không vượt số lượng ban đầu.
- Một request bị từ chối phải nhận kết quả nghiệp vụ rõ.

### 10.2. Kịch bản

1. Reset inventory về available = 1.
2. Tạo hai request với hai order ID khác nhau.
3. Đồng bộ hai request để cùng bắt đầu tại bước reserve.
4. Gửi đồng thời.
5. Chờ cả hai hoàn tất.
6. Đọc inventory và reservation từ nguồn có thẩm quyền.
7. Kiểm tra đúng một reservation thành công và available = 0, hoặc hệ thống có một kết quả tương đương theo thiết kế.

### 10.3. Cách bảo vệ có thể kiểm chứng

Một cách là conditional update:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42'
  AND available >= 1;
```

Chỉ request cập nhật được một row mới được phép tiếp tục tạo reservation. Request còn lại phải nhận kết quả hết hàng hoặc conflict phù hợp.

Nếu reservation và inventory nằm ở hai service, cần thêm workflow state, idempotency và compensation. Không thể dựa vào một conditional update cục bộ để bảo vệ invariant xuyên service.

## 11. Ví dụ test: chuyển tiền giữa hai tài khoản

Giả sử A có 500, B có 100. Hai giao dịch đồng thời:

- T1 chuyển 300 từ A sang B.
- T2 chuyển 250 từ A sang B.

Invariant:

- Tổng số dư A + B không đổi.
- Không có tài khoản âm nếu không cho phép overdraft.
- Một transfer chỉ được ghi một lần.
- Debit và credit của cùng transfer phải cùng hoàn tất theo transaction contract.

Kết quả hợp lệ có thể là:

- Chỉ T1 thành công: A = 200, B = 400.
- Chỉ T2 thành công: A = 250, B = 350.
- Cả hai bị từ chối: A = 500, B = 100.

Không hợp lệ nếu cả hai báo thành công nhưng A chỉ giảm 300, B chỉ tăng 300; hoặc A giảm nhưng B không tăng; hoặc tổng số dư thay đổi ngoài phí được định nghĩa.

Nếu hai tài khoản nằm trong cùng database, có thể dùng một transaction bao phủ debit và credit, cùng kiểm tra số dư và khóa theo thứ tự nhất quán. Nếu hai tài khoản nằm ở hai service, cần saga/ledger và compensation; test phải bao phủ lỗi sau debit nhưng trước credit.

## 12. Lock contention, deadlock và starvation

### 12.1. Lock contention

Lock contention xảy ra khi nhiều transaction cùng cần một lock. Một mức contention nhỏ có thể bình thường; contention cao làm tăng thời gian chờ, giảm throughput và tăng p99 latency.

Theo dõi:

- Lock wait duration.
- Số transaction đang chờ.
- Lock timeout.
- Throughput khi tăng concurrency.
- Transaction duration.
- Hot key hoặc row có nhiều lần tranh chấp.

Một lock bảo vệ đúng invariant nhưng giữ quá lâu có thể làm dịch vụ không đạt SLO. Kiểm thử cần đánh giá cả correctness và hiệu năng.

### 12.2. Deadlock

Deadlock xảy ra khi các transaction giữ tài nguyên và chờ lẫn nhau tạo thành vòng chờ.

Ví dụ:

- T1 khóa row A rồi chờ row B.
- T2 khóa row B rồi chờ row A.

Database thường phát hiện deadlock và hủy một transaction. Ứng dụng cần xử lý lỗi, retry toàn transaction có giới hạn và backoff.

Giảm nguy cơ bằng cách:

- Khóa tài nguyên theo một thứ tự nhất quán.
- Giữ transaction ngắn.
- Tránh gọi mạng trong lúc giữ lock.
- Chỉ khóa các row cần thiết.
- Có timeout và quan sát lock wait.

### 12.3. Starvation

Starvation xảy ra khi một thao tác liên tục không được cấp tài nguyên hoặc lock vì các thao tác khác luôn được ưu tiên. Nó có thể làm một tenant hoặc request bị chờ vô thời hạn dù throughput tổng thể tốt.

Kiểm thử cần đo thời gian chờ theo nhóm, tenant hoặc loại công việc, không chỉ trung bình toàn hệ thống. Xác định fairness policy và giới hạn thời gian chờ nếu nghiệp vụ yêu cầu.

## 13. Retry có thể làm race condition nghiêm trọng hơn

Khi request timeout, client có thể retry trong lúc request đầu vẫn đang chạy. Hai lần thực thi có thể đồng thời cập nhật cùng tài nguyên.

Ví dụ:

1. Request A gửi lệnh tạo reservation.
2. Server bắt đầu xử lý nhưng response bị chậm.
3. Client timeout và gửi retry B.
4. A và B cùng xử lý một order.
5. Nếu thiếu idempotency, cả hai có thể giữ hàng hoặc tạo event.

Các biện pháp:

- Dùng idempotency key ổn định qua các lần retry.
- Lưu trạng thái operation và kết quả một cách bền vững.
- Dùng unique constraint cho operation identity.
- Đặt timeout và retry budget phù hợp.
- Không retry lỗi không an toàn.
- Tra cứu unknown outcome trước khi tạo operation mới.

Kiểm thử phải cố ý tạo response delay sau commit để xác minh retry không tạo tác dụng phụ trùng.

## 14. Quan sát và thu thập bằng chứng

### 14.1. Metric

Theo dõi:

- Request success/error rate theo operation.
- p50/p95/p99 latency.
- Số transaction commit, rollback và serialization failure.
- Optimistic conflict count.
- Lock wait, lock timeout và deadlock count.
- Connection pool active/waiting.
- Worker concurrency và queue depth.
- Retry count và idempotency conflict.
- Duplicate suppression count.
- Invariant violation count.
- Reconciliation backlog.

### 14.2. Log và trace

Gắn các thông tin có thể đối chiếu:

- Request ID và correlation ID.
- Business key hoặc entity ID.
- Transaction ID.
- Idempotency key ở dạng đã che/mã hóa nếu cần.
- Version trước và sau cập nhật.
- Worker/instance ID.
- Attempt number.
- Thời điểm bắt đầu, đọc, lock, commit và hoàn tất.
- Kết quả conflict, retry hoặc rollback.

Không ghi secret hoặc dữ liệu nhạy cảm. Tránh đưa request ID hoặc entity ID có cardinality cao vào metric label; dùng log và trace cho truy vấn chi tiết.

### 14.3. Kiểm tra dữ liệu cuối

Sau test, truy vấn nguồn có thẩm quyền và kiểm tra:

- Số thao tác được xác nhận so với số thay đổi dữ liệu.
- Counter hoặc tổng số lượng có đúng không.
- Không có giá trị âm hoặc vượt giới hạn.
- Version không bị lùi.
- Không có duplicate business key.
- Ledger và projection khớp theo thời hạn nhất quán.
- Event và side effect không bị phát lặp ngoài policy.

## 15. Quy trình kiểm thử race condition

**Bước 1 — Xác định invariant.** Viết điều kiện phải đúng trước và sau mọi thao tác đồng thời.

**Bước 2 — Xác định tài nguyên tranh chấp.** Chọn row, key, aggregate, partition hoặc workflow.

**Bước 3 — Đọc cơ chế bảo vệ.** Ghi isolation level, lock, version, CAS, constraint, idempotency và ownership.

**Bước 4 — Tạo dữ liệu nền.** Dùng ID duy nhất và trạng thái có thể đối soát.

**Bước 5 — Ép interleaving.** Dùng barrier/latch hoặc fault delay tại bước đọc, kiểm tra, commit và response.

**Bước 6 — Tăng concurrency.** Thử hai worker, nhiều worker, hot key và phân phối key rộng.

**Bước 7 — Chèn retry/restart.** Tạo timeout sau commit, worker restart hoặc lease transition.

**Bước 8 — Đối soát.** Kiểm tra response, transaction log, dữ liệu cuối, event, side effect và invariant.

**Bước 9 — Đánh giá hiệu năng.** Đo lock wait, conflict, throughput, p99 và queue khi concurrency tăng.

**Bước 10 — Lặp lại và ghi bằng chứng.** Lưu seed, interleaving, request ID, transaction ID và kết quả để tái hiện.

## 16. Các lỗi đánh giá thường gặp

- **Chỉ kiểm tra response:** nhiều request có thể cùng thành công nhưng dữ liệu cuối sai.
- **Chỉ chạy đơn luồng:** không tạo được interleaving gây race.
- **Stress mà không có invariant:** tải cao nhưng không biết điều gì được coi là sai.
- **Tin rằng ORM tự bảo vệ:** read-modify-write qua ORM vẫn có thể lost update.
- **Dựa vào lock ở một lớp:** một worker hoặc service khác có thể bỏ qua lock.
- **Dùng idempotency thay mutual exclusion:** ngăn duplicate effect nhưng không nhất thiết ngăn contention hoặc xử lý đồng thời.
- **Dùng lock nhưng không fencing:** worker cũ vẫn có thể ghi sau khi lease hết hạn.
- **Retry từng câu lệnh:** quyết định dựa trên snapshot cũ vẫn có thể sai.
- **Không kiểm tra write skew:** transaction ghi các row khác nhau nhưng vi phạm invariant chung.
- **Không kiểm tra side effect:** database đúng nhưng email, payment hoặc event bị lặp.
- **Chỉ kiểm tra tổng số:** hai sai lệch có thể bù trừ về số lượng.
- **Không đo lock wait:** correctness đạt nhưng latency và throughput suy giảm nghiêm trọng.

## 17. Checklist cho báo cáo kiểm thử

| Nhóm | Câu hỏi xác minh |
|---|---|
| Invariant | Điều kiện nghiệp vụ nào phải luôn đúng và ở phạm vi nào? |
| Contention target | Những request/worker nào cùng truy cập tài nguyên? |
| Interleaving | Đã ép hai hoặc nhiều thao tác đọc/ghi xen kẽ chưa? |
| Isolation | Database isolation level và semantics thực tế là gì? |
| Protection | Atomic update, lock, version, CAS hoặc constraint được dùng ở đâu? |
| Lost update | Số cập nhật được xác nhận có phản ánh đầy đủ trong trạng thái cuối không? |
| Write skew | Có transaction ghi row khác nhau nhưng làm sai invariant chung không? |
| Retry | Timeout sau commit có tạo duplicate hoặc ghi đè không? |
| Distributed ownership | Lease, lock và fencing có ngăn worker cũ tiếp tục ghi không? |
| Side effects | Event, payment, email, reservation và job có bị lặp không? |
| Performance | Lock wait, deadlock, conflict, p99 và throughput thay đổi thế nào? |
| Reconciliation | Ledger, projection, event và dữ liệu cuối có khớp không? |
| Evidence | Request ID, transaction ID, version, trace và lịch sử commit có được lưu không? |

## 18. Mẫu kết luận

**Mục tiêu:** [race/lost update/invariant cần kiểm tra].

**Tài nguyên tranh chấp:** [entity, row, key, partition hoặc workflow].

**Invariant:** [điều kiện trước/sau phải luôn đúng].

**Cơ chế bảo vệ:** [isolation, atomic operation, lock, version, CAS, constraint, idempotency hoặc fencing].

**Thiết kế test:** [concurrency, barrier/interleaving, workload, retry, timeout và restart].

**Kết quả:** [request thành công/thất bại, transaction commit/rollback, version và trạng thái cuối].

**Correctness:** [lost update, duplicate, write skew, invariant violation và reconciliation].

**Hiệu năng:** [lock wait, deadlock, conflict rate, throughput, p95/p99 và queue].

**Giới hạn:** [interleaving chưa thử, số lần lặp, database semantics hoặc môi trường].

**Kết luận:** [tiêu chí đạt/không đạt, rủi ro còn lại và hành động tiếp theo].

## 19. Ghi nhớ

Race condition là lỗi phụ thuộc vào thứ tự thực thi; lost update là trường hợp một cập nhật đã được chấp nhận bị ghi đè hoặc mất. Vi phạm invariant có thể xảy ra ngay cả khi từng transaction riêng lẻ đều hợp lệ, đặc biệt với write skew hoặc workflow nhiều service.

Kiểm thử cần bắt đầu từ invariant nghiệp vụ, tạo interleaving có thể tái lập, kiểm tra cơ chế bảo vệ tại nơi dữ liệu được ghi và đối soát trạng thái cuối cùng. Atomic update, optimistic/pessimistic locking, isolation, constraint, CAS, idempotency và fencing có phạm vi bảo vệ khác nhau; không có một cơ chế đơn lẻ giải quyết mọi race. Đánh giá độ tin cậy phải bao gồm cả correctness lẫn hiệu năng: lock contention, deadlock, starvation, retry và tail latency. Chỉ khi mọi thao tác được xác nhận đều được phản ánh đúng, side effect không bị nhân đôi và invariant vẫn giữ dưới tải đồng thời, hệ thống mới có bằng chứng đáng tin cậy về khả năng xử lý concurrency.
