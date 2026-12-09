# Xác định hợp đồng đầu cuối thay vì suy diễn từ một từ khóa khai báo

Một từ khóa khai báo thường cho biết ý định ở một lớp của hệ thống: SELECT mô tả dữ liệu cần truy vấn, @Transactional yêu cầu transaction infrastructure áp dụng chính sách giao dịch, @Async yêu cầu thực thi bất đồng bộ, còn replicas: 3 mô tả số bản sao mong muốn. Nhưng chỉ nhìn từ khóa không đủ để kết luận toàn bộ thao tác sẽ làm gì, thay đổi trạng thái nào, có nguyên tử hay không, lỗi được xử lý ra sao và khi nào kết quả trở nên nhìn thấy được.

Muốn hiểu một thao tác đầu cuối, cần xác định **hợp đồng** giữa caller, mã khai báo, engine, resource và hệ thống bên ngoài. Hợp đồng phải nói rõ đầu vào, tiền điều kiện, kết quả, tác dụng phụ, ranh giới transaction, hành vi khi lỗi, retry, tính nhất quán và cách quan sát. Từ khóa chỉ là một phần bằng chứng; ngữ nghĩa thực tế còn phụ thuộc provider, cấu hình, runtime, đường gọi và môi trường triển khai.

Bài viết trình bày cách xây dựng hợp đồng có thể kiểm chứng cho các mô hình khai báo thường gặp trong lập trình khai báo: SQL, Java Stream, Spring annotation, DSL và desired-state controller. Mục tiêu là giúp người đọc xác định hành vi đầu cuối thay vì suy đoán từ tên annotation hoặc một câu lệnh riêng lẻ.

## 1. Từ khóa khai báo không phải toàn bộ hợp đồng

Hãy xét các ví dụ:

~~~sql
SELECT balance
FROM accounts
WHERE account_id = :id;
~~~

~~~java
@Transactional
public void transfer(Money amount) {
    // ...
}
~~~

~~~java
customers.stream()
    .filter(Customer::isActive)
    .map(Customer::email)
    .toList();
~~~

~~~yaml
deployment:
  replicas: 3
~~~

Mỗi đoạn mô tả một phần ý định:

- SQL nêu tập dữ liệu cần lấy.
- @Transactional gắn transaction metadata vào một phương thức.
- Stream mô tả pipeline biến đổi dữ liệu.
- Desired state nêu trạng thái tài nguyên cần đạt.

Nhưng các đoạn trên chưa trả lời đầy đủ:

- Ai là thành phần diễn giải khai báo?
- Khai báo có được phát hiện và kích hoạt trong runtime này không?
- Dữ liệu đầu vào có hợp lệ và có quyền thực hiện không?
- Thao tác có đọc hoặc thay đổi resource nào?
- Những thay đổi nào thuộc cùng transaction?
- Nếu timeout xảy ra, thao tác đã thành công hay chưa?
- Gọi lại có tạo thêm tác dụng phụ không?
- Kết quả có xuất hiện ngay ở nơi đọc tiếp theo không?
- Có thể chứng minh hành vi bằng test, log, trace hoặc trạng thái runtime nào?

Một từ khóa có thể gợi ý câu trả lời, nhưng không thể thay thế hợp đồng đầu cuối.

## 2. Mô hình hợp đồng đầu cuối

Có thể mô tả hợp đồng của một thao tác bằng các thành phần sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Chủ thể và phạm vi | Ai gọi, thao tác thuộc resource hoặc aggregate nào? |
| Trigger | Điều gì làm thao tác bắt đầu? |
| Input | Tham số, cấu hình, state và context nào được dùng? |
| Preconditions | Điều kiện nào phải đúng trước khi thực hiện? |
| Guarantees | Khi thành công, hệ thống cam kết điều gì? |
| Side effects | Database, message, file hoặc dịch vụ nào bị tác động? |
| Transaction boundary | Những thay đổi nào commit/rollback cùng nhau? |
| Concurrency | Xử lý xung đột, locking và version như thế nào? |
| Failure semantics | Lỗi nào có thể xảy ra và trạng thái sau lỗi là gì? |
| Retry/idempotency | Có thể gọi lại an toàn không? Dùng định danh nào? |
| Timing/visibility | Kết quả có hiệu lực và nhìn thấy từ khi nào? |
| Security | Principal nào được phép đọc hoặc thay đổi? |
| Observability | Dùng ID, log, metric, trace hoặc trạng thái nào để xác minh? |
| Versioning | Hợp đồng phụ thuộc phiên bản schema, provider hoặc runtime nào? |

Không phải mọi thao tác đều cần tài liệu dài cho tất cả mục. Tuy nhiên, những mục ảnh hưởng đến tính đúng đắn, dữ liệu hoặc side effect phải được xác định trước khi dựa vào khai báo.

### Bốn lớp cần kiểm tra

~~~text
1. Declarative source
   Keyword, annotation, query, DSL, desired state
             |
             v
2. Interpretation
   Compiler, parser, provider, framework, controller
             |
             v
3. Runtime execution
   Plan, proxy, transaction, scheduler, resource adapter
             |
             v
4. Observable outcome
   Data, external effects, errors, timing, consistency
~~~

Một khai báo đúng cú pháp có thể không được diễn giải vì thiếu provider hoặc condition. Metadata được diễn giải đúng vẫn có thể không tạo tác động mong muốn nếu đường gọi không đi qua proxy. Runtime có thể thực hiện đúng nhưng kết quả vẫn chưa hiển thị ở read model bất đồng bộ. Vì vậy, cần kiểm tra cả bốn lớp.

## 3. Phân biệt cú pháp, ngữ nghĩa và bảo đảm vận hành

Một cách tránh suy diễn là tách ba câu hỏi:

1. **Cú pháp có hợp lệ không?** Parser/compiler chấp nhận khai báo?
2. **Ngữ nghĩa được định nghĩa thế nào?** Provider/framework diễn giải nó ra sao?
3. **Bảo đảm vận hành là gì?** Hệ thống thật có thể cam kết điều gì khi thành công, thất bại hoặc chạy đồng thời?

Ví dụ, @Transactional có thể là annotation hợp lệ trên method. Spring transaction infrastructure có thể nhận ra metadata đó. Nhưng để cam kết hai lệnh ghi cùng commit, cần kiểm tra method có được gọi qua proxy, transaction manager nào đang tham gia, repository dùng resource nào và lỗi có kích hoạt rollback theo rule không.

Tương tự, một YAML desired-state có thể hợp lệ theo schema nhưng controller có thể thiếu quyền tạo resource. Cú pháp hợp lệ không đồng nghĩa trạng thái mục tiêu đã đạt.

### Hợp đồng cần gắn với phiên bản

Ngữ nghĩa có thể thay đổi theo:

- Phiên bản Java, framework hoặc thư viện.
- Database engine, driver và isolation level.
- Cấu hình compiler, annotation processor hoặc build plugin.
- Spring proxy mode, transaction manager và executor.
- DSL version, parser và function registry.
- Controller version, API version và policy.

Khi ghi hợp đồng, nên nêu phiên bản hoặc cấu hình có ảnh hưởng đáng kể. Nếu không, cùng một đoạn khai báo có thể tạo hành vi khác giữa môi trường phát triển và production.

## 4. Áp dụng hợp đồng cho SQL query

Ví dụ:

~~~sql
SELECT id, total, status
FROM orders
WHERE customer_id = :customer_id
  AND status = 'PAID'
ORDER BY created_at DESC;
~~~

Không nên chỉ ghi hợp đồng là “SELECT nên chỉ đọc”. Hợp đồng đầy đủ hơn cần xác định:

- Input: customer_id và principal đang gọi.
- Preconditions: principal có quyền xem đơn hàng của customer đó.
- Result: các đơn hàng đã thanh toán thuộc customer, theo thứ tự mới nhất.
- Side effects nghiệp vụ: không thay đổi trạng thái đơn hàng.
- Consistency: query đọc từ primary, replica hay snapshot nào?
- Concurrency: có lock không, isolation level nào?
- Performance: index và giới hạn pagination nào được kỳ vọng?
- Failure: timeout, connection failure và lỗi quyền được biểu diễn ra sao?

### SELECT không tự bảo đảm mọi thứ đều thuần

Một câu SELECT thông thường thường được dùng cho query, nhưng SQL có thể gọi function, sequence, extension hoặc locking clause. SELECT ... FOR UPDATE lấy lock; một function do người dùng định nghĩa có thể có tác dụng phụ tùy database.

Vì vậy, cần kiểm tra:

- Function được gọi có side effect không?
- Có locking clause hay isolation behavior đặc biệt không?
- Có truy cập foreign data hoặc dịch vụ ngoài không?
- Query có tiêu thụ tài nguyên vượt giới hạn không?
- Caller có được phép đọc mọi hàng được trả về không?

Hợp đồng “read-only” thường nói rằng query không làm thay đổi trạng thái nghiệp vụ được quản lý. Nó không có nghĩa query không dùng CPU, I/O, connection hoặc lock.

### Hợp đồng cho query có pagination

Nếu query trả dữ liệu theo trang, cần xác định:

- Sort key có ổn định và đủ phân biệt không?
- Pagination dùng offset hay keyset?
- Dữ liệu có thể thay đổi giữa hai trang không?
- Có snapshot nhất quán xuyên suốt nhiều trang không?
- Client có thể thấy bản ghi lặp hoặc bị bỏ qua khi dữ liệu thay đổi không?

Một từ khóa LIMIT không giải quyết các câu hỏi về thứ tự ổn định hoặc snapshot. Hợp đồng pagination phải mô tả rõ consistency cần có.

## 5. Áp dụng hợp đồng cho SQL command

Ví dụ cập nhật số dư có điều kiện:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
~~~

Hợp đồng cần xác định:

- Input: account_id và amount.
- Preconditions: amount lớn hơn 0; account tồn tại; caller có quyền.
- Atomic condition: số dư phải đủ ngay tại thời điểm cập nhật.
- Success: đúng một hàng được cập nhật.
- Failure: zero rows có thể nghĩa account không tồn tại hoặc số dư không đủ; ứng dụng cần quyết định có phân biệt hai trường hợp hay không.
- Transaction: cập nhật này thuộc transaction nào cùng các ghi liên quan?
- Concurrency: điều kiện balance >= amount được kiểm tra cùng thao tác cập nhật.
- Retry: nếu connection mất sau khi database commit nhưng trước khi caller nhận kết quả, caller phải biết cách tra cứu trạng thái.

### Kiểm tra số hàng bị tác động là một phần hợp đồng

~~~java
int updated = jdbcTemplate.update(sql, amount, accountId, amount);

if (updated != 1) {
    throw new AccountDebitRejectedException();
}
~~~

Nếu bỏ qua số hàng bị tác động, ứng dụng có thể tiếp tục như thể đã ghi nợ thành công dù không có hàng nào được cập nhật.

Nếu cần cập nhật hai tài khoản, cả hai lệnh phải thuộc một transaction phù hợp. Nếu tài khoản nguồn bị ghi nợ nhưng tài khoản đích không tồn tại, transaction phải rollback thay đổi nguồn.

### Không suy diễn idempotency từ UPDATE

Một lệnh đặt balance thành một giá trị xác định có thể idempotent về trạng thái cuối. Một lệnh balance = balance - amount không idempotent khi gửi lại. Nếu timeout làm kết quả không rõ, cần idempotency key, ledger transaction ID hoặc cách tra cứu operation để tránh ghi nợ hai lần.

## 6. Áp dụng hợp đồng cho Java Stream

Ví dụ:

~~~java
List<InvoiceLine> overdueLines = invoices.stream()
    .filter(Invoice::isOverdue)
    .flatMap(invoice -> invoice.lines().stream())
    .filter(line -> line.remainingAmount().signum() > 0)
    .toList();
~~~

Hợp đồng pipeline nên mô tả:

- Nguồn dữ liệu có ổn định trong thời gian duyệt không?
- Predicate overdue dựa trên clock nào và timezone nào?
- Hàm mapping có thuần và stateless không?
- Có thay đổi source hoặc shared state không?
- Thứ tự kết quả có quan trọng không?
- Có thể dùng parallel stream không?
- Nếu một phần tử gây exception, kết quả tổng thể được xử lý thế nào?

### Lazy evaluation là một phần ngữ nghĩa

Các intermediate operation thường chỉ xây dựng pipeline. Chúng chạy khi có terminal operation. Short-circuit operation như findFirst, anyMatch hoặc limit có thể khiến không phải mọi phần tử đều được xử lý.

Do đó, side effect trong map, filter hoặc peek không phải hợp đồng đáng tin cậy để bảo đảm mỗi phần tử được ghi audit hoặc gọi API. Nếu cần xử lý tất cả phần tử, hãy dùng một command/loop có semantics lỗi, retry và tiến độ rõ ràng.

### Parallel stream thay đổi hợp đồng thực thi

Khi chuyển từ stream tuần tự sang parallel stream, cần xem lại:

- Hàm có thread-safe không?
- Có phụ thuộc thứ tự không?
- Collector có associative và phù hợp parallel reduction không?
- Shared mutable state có được loại bỏ không?
- Tài nguyên bên ngoài có chịu được concurrency không?
- Exception có thể xảy ra ở nhiều worker và được báo thế nào?

Parallel stream không tự thêm transaction hoặc rollback cho side effect. Nếu một worker gửi email rồi worker khác thất bại, email đã gửi không tự được thu hồi.

### Tách transformation khỏi side effect

~~~java
List<Reminder> reminders = overdueLines.stream()
    .map(Reminder::from)
    .toList();

reminderPublisher.publishBatch(reminders);
~~~

Phần Stream tạo danh sách Reminder; publisher là ranh giới side effect. Có thể unit-test mapping độc lập, sau đó integration-test publisher với broker thật hoặc test container.

## 7. Áp dụng hợp đồng cho Spring transaction

Ví dụ:

~~~java
@Transactional
public TransferResult transfer(
        AccountId source,
        AccountId destination,
        Money amount) {
    debit(source, amount);
    credit(destination, amount);
    return TransferResult.completed();
}
~~~

Annotation chỉ là metadata. Hợp đồng transaction phải làm rõ:

- Transaction management đã được bật chưa?
- Bean có do Spring quản lý không?
- Lời gọi có đi qua proxy không?
- Transaction manager nào được dùng?
- Các repository có tham gia cùng resource transaction không?
- Propagation và isolation là gì?
- Exception nào gây rollback?
- Có side effect ngoài database trong method không?
- Transaction commit ở thời điểm nào so với response của caller?

### Rollback rule không thể suy từ annotation đơn giản

Với cấu hình Spring mặc định thông thường, unchecked exception (RuntimeException) và Error kích hoạt rollback; checked exception không tự động rollback theo rule mặc định. rollbackFor và noRollbackFor có thể thay đổi hành vi.

~~~java
@Transactional(rollbackFor = IOException.class)
public void importFile() throws IOException {
    // đọc và ghi dữ liệu
}
~~~

Hợp đồng cần liệt kê loại lỗi nào khiến dữ liệu rollback. Nếu method bắt exception rồi không ném lại, transaction interceptor có thể không biết rằng thao tác bên trong thất bại.

### Ranh giới proxy là một phần hợp đồng

Trong proxy-based AOP, self-invocation thường không đi qua proxy:

~~~java
public void process() {
    save(); // lời gọi trên this
}

@Transactional
public void save() {
    // ...
}
~~~

Không thể kết luận save() có transaction riêng chỉ vì annotation nằm trên method. Cần xác minh đường gọi thực tế và cách proxy được tạo. Các lựa chọn thiết kế thường là đặt transaction ở public entry point được gọi qua proxy hoặc tách phần cần transaction sang bean khác.

### readOnly là hint, không phải rào chắn phổ quát

@Transactional(readOnly = true) có thể giúp transaction manager hoặc persistence provider tối ưu thao tác đọc. Mức enforcement phụ thuộc stack database/driver/provider; không nên coi nó là bảo đảm phổ quát rằng mọi lệnh ghi đều bị chặn.

Nếu yêu cầu bảo mật hoặc tính đúng đắn đòi hỏi không thể ghi, cần quyền database, connection/read-only enforcement hoặc cơ chế khác có thể kiểm chứng.

## 8. Hợp đồng cho desired-state controller

Ví dụ:

~~~yaml
deployment:
  name: billing-api
  replicas: 3
  image: registry.example/billing:v5
~~~

Từ khóa replicas không mô tả một lần gọi API cụ thể. Nó mô tả trạng thái mong muốn mà controller phải duy trì qua nhiều vòng reconcile.

Hợp đồng cần xác định:

- Ai sở hữu từng field của desired state?
- Controller nào chịu trách nhiệm thực hiện?
- Actual state được đọc từ nguồn nào?
- Khi desired state thay đổi, thời gian hội tụ mục tiêu là bao lâu?
- Nếu controller crash giữa chừng, lần reconcile sau tiếp tục thế nào?
- Side effect tạo/xóa tài nguyên có idempotent không?
- Khi nhiều controller tranh chấp field, conflict được giải quyết ra sao?
- Khi resource bị xóa khỏi desired state, controller có xóa tài nguyên thật không?
- Người dùng quan sát trạng thái tiến độ và lỗi ở đâu?

### Desired state không phải cam kết tức thời

Khi API chấp nhận manifest, điều đó thường chỉ xác nhận yêu cầu đã được lưu hoặc chấp nhận. Nó không nhất thiết có nghĩa ba replica đã sẵn sàng. Cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Accepted | Desired state được chấp nhận |
| Persisted | Desired state đã được lưu |
| Reconciling | Controller đang cố đạt mục tiêu |
| Progressing | Một phần thay đổi đã được áp dụng |
| Ready/Converged | Điều kiện sẵn sàng đã thỏa |
| Degraded/Failed | Không thể hội tụ hoặc có lỗi cần xử lý |

Hợp đồng API nên nói rõ client đang nhận xác nhận nào. Tránh dùng một response success chung khiến người dùng hiểu nhầm rằng trạng thái thực tế đã sẵn sàng.

### Reconcile phải chịu được chạy lặp

Controller có thể chạy lại do event trùng, retry hoặc resync định kỳ. Vì vậy, thao tác nên kiểm tra actual state trước khi tạo side effect và đưa tài nguyên về trạng thái mục tiêu một cách an toàn.

Ví dụ, nếu đã có đủ ba replica, reconcile tiếp theo không nên tạo thêm ba replica nữa. Nó phải nhận ra trạng thái đã đạt mục tiêu.

## 9. Hợp đồng cho DSL và cấu hình khai báo

Một DSL có thể mô tả policy hoặc workflow:

~~~yaml
retry:
  maxAttempts: 4
  retryOn:
    - TEMPORARY_UNAVAILABLE
  backoff:
    initial: 200ms
    maximum: 3s
~~~

Không nên suy ra toàn bộ semantics chỉ từ tên retry. Cần biết:

- Parser chấp nhận schema/version nào?
- maxAttempts tính cả lần gọi đầu hay chỉ số lần retry?
- Lỗi nào được coi là tạm thời?
- Timeout toàn bộ có giới hạn riêng không?
- Retry áp dụng cho thao tác có side effect không?
- Engine có yêu cầu idempotency key không?
- Backoff có jitter không?
- Hết retry thì trả lỗi, chuyển dead-letter hay mở circuit?
- Cấu hình mới có hiệu lực ngay hay chỉ khi process restart?

### Cấu hình hợp lệ không đồng nghĩa hành vi an toàn

Schema có thể xác nhận maxAttempts là số nguyên dương và initial là duration hợp lệ. Nhưng schema không thể tự chứng minh thao tác được retry là idempotent hoặc downstream chịu được tải tăng thêm.

Validation nên có nhiều tầng:

1. Parsing: cú pháp đúng.
2. Schema: field và kiểu dữ liệu đúng.
3. Semantic validation: các giá trị có quan hệ hợp lý.
4. Capability validation: runtime có hỗ trợ option này không?
5. Operational validation: policy có an toàn với side effect và tải thực tế không?

## 10. Ví dụ đầu cuối: tạo đơn hàng và phát OrderCreated

Giả sử một request tạo đơn hàng cần:

1. Lưu Order.
2. Lưu event OrderCreated.
3. Publish event để các hệ thống khác xử lý.
4. Cho phép client retry khi timeout.
5. Trả về trạng thái có thể quan sát.

### Hợp đồng cần công bố

| Thành phần | Hợp đồng |
|---|---|
| Input | customerId, lines, idempotencyKey |
| Preconditions | Khách hàng tồn tại, sản phẩm hợp lệ, số lượng dương |
| Invariant | Order có tổng tiền hợp lệ; không tạo hai đơn cho cùng một yêu cầu idempotent |
| Local transaction | Order và outbox record commit cùng nhau |
| External side effect | Outbox dispatcher publish OrderCreated |
| Delivery | Có thể publish lặp; consumer phải deduplicate |
| Retry | Cùng idempotency key trả về kết quả của thao tác đã xử lý |
| Visibility | Command response xác nhận commit; projection có thể cập nhật trễ |
| Failure | Có thể tra cứu operation/order bằng ID |
| Observability | Correlation ID, order ID, event ID, outbox state |

### Luồng thực thi

~~~text
Client request + idempotency key
              |
              v
        Validate command
              |
              v
      Claim idempotency key
              |
              v
       Local DB transaction
         |             |
         v             v
      Save Order   Save Outbox
         |             |
         +---- COMMIT -+
                       |
                       v
                Return order ID
                       |
                       v
               Outbox dispatcher
                       |
                       v
                  Message broker
                       |
                       v
              Idempotent consumer
                       |
                       v
                Read projection
~~~

Transaction database chỉ bảo vệ Order, outbox và idempotency record nếu chúng nằm trong cùng resource/transaction. Publish broker diễn ra ngoài transaction đó. Vì publish có thể lặp, consumer cần event ID hoặc khóa duy nhất để chống xử lý trùng.

### Các điểm lỗi cần kiểm tra

| Điểm lỗi | Trạng thái có thể xảy ra | Cách phục hồi |
|---|---|---|
| Validation thất bại | Chưa ghi dữ liệu | Trả lỗi, không retry tự động |
| DB rollback | Order và outbox không tồn tại | Caller có thể thử lại theo policy |
| Commit thành công, response mất | Order đã tồn tại nhưng client không biết | Dùng idempotency key tra cứu kết quả |
| Publish thất bại | Outbox còn pending | Dispatcher retry |
| Publish thành công, đánh dấu gửi thất bại | Message có thể được gửi lại | Consumer deduplicate |
| Consumer xử lý xong, ACK mất | Broker có thể giao lại | Consumer xử lý idempotent |
| Projection chậm | Order chưa xuất hiện trong read model | Báo trạng thái đang đồng bộ hoặc trả dữ liệu từ command |

Nếu chỉ nhìn @Transactional trên handler, ta không thể suy ra các bảo đảm về broker, consumer hay read projection. Hợp đồng đầu cuối mới chỉ ra được phạm vi atomicity và phần nào là eventual consistency.

## 11. Hợp đồng cần nói rõ mức bảo đảm, không dùng từ tuyệt đối tùy tiện

Các từ exactly once, atomic, safe, read-only và eventually consistent thường bị dùng quá rộng. Cần gắn chúng với phạm vi cụ thể.

| Từ thường dùng | Cần làm rõ |
|---|---|
| Exactly once | Trong phạm vi database transaction, broker delivery, consumer effect hay toàn workflow? |
| Atomic | Những resource nào tham gia cùng transaction? |
| Read-only | Không thay đổi dữ liệu nghiệp vụ, hay database thực sự chặn ghi? |
| Safe retry | Cùng key, cùng payload, trong thời hạn nào và ở tầng nào? |
| Eventual consistency | Thành phần nào hội tụ, độ trễ mục tiêu và cách phát hiện bị kẹt? |
| Durable | Đã ghi vào memory, local disk, replicated log hay database commit? |
| Success | Được tiếp nhận, đã commit, đã publish hay đã hội tụ? |

Ví dụ, broker có thể cung cấp delivery semantics riêng, nhưng side effect của consumer lên database vẫn cần transaction hoặc deduplication. Một workflow qua nhiều hệ thống không tự trở thành exactly-once chỉ vì một thành phần tuyên bố hỗ trợ exactly-once.

## 12. Kiểm thử hợp đồng theo từng lớp

Một hợp đồng tốt phải chuyển thành test có thể chạy và bằng chứng có thể quan sát.

### Kiểm thử cú pháp và metadata

- Parser/compiler chấp nhận khai báo hợp lệ.
- Khai báo sai bị từ chối với lỗi rõ.
- Annotation có đúng retention/target.
- DSL có schema version và default mong đợi.
- Condition/profile được đánh giá đúng.

### Kiểm thử ngữ nghĩa engine

- SQL trả đúng tập dữ liệu và execution plan phù hợp.
- Stream xử lý đúng dữ liệu, ordering và short-circuit semantics.
- Spring context đăng ký bean, proxy và advisor đúng.
- DSL interpreter áp dụng đúng retry/timeout policy.
- Controller chuyển desired state thành kế hoạch thay đổi đúng.

### Kiểm thử transaction và side effect

- Commit và rollback theo đúng loại lỗi.
- Không có side effect ngoài ý muốn khi validation thất bại.
- External call không bị hiểu nhầm là thuộc transaction database.
- Timeout sau commit không tạo duplicate khi retry.
- Outbox và consumer chịu được message trùng.
- Controller reconcile lặp không tạo thêm tài nguyên ngoài mục tiêu.

### Kiểm thử concurrency

- Hai command đồng thời không phá invariant.
- Optimistic lock conflict được xử lý rõ.
- Unique idempotency key ngăn hai request cùng tạo side effect.
- Parallel stream không sửa shared mutable state không an toàn.
- Nhiều controller không ghi đè field ngoài quyền sở hữu.

### Kiểm thử failure injection

Chủ động làm hỏng các điểm ranh giới:

- DB connection mất trước commit.
- Response mất sau commit.
- Downstream timeout sau khi đã nhận request.
- Broker unavailable.
- Consumer crash trước hoặc sau khi ghi dữ liệu.
- Controller restart giữa vòng reconcile.
- Read replica hoặc projection bị trễ.

Test chỉ chạy đường thành công không đủ để xác nhận hợp đồng side effect.

## 13. Quan sát để xác minh hợp đồng ở runtime

Mỗi thao tác quan trọng nên có định danh để nối các bước:

- Request ID hoặc command ID.
- Correlation ID và causation ID.
- Aggregate/resource ID.
- Transaction outcome.
- Idempotency key hoặc hash an toàn của key.
- Event ID và delivery attempt.
- Controller reconcile ID hoặc generation.
- Provider, schema và configuration version.

Các trạng thái hữu ích:

| Đối tượng | Trạng thái cần quan sát |
|---|---|
| Command | accepted, processing, succeeded, failed |
| Transaction | active, committed, rolled back |
| Outbox | pending, published, retrying, dead-letter |
| Consumer | received, processed, duplicate, failed |
| Desired state | observed generation, progressing, ready, degraded |
| Retry | attempt count, next attempt, terminal failure |

Không ghi token, secret hoặc payload nhạy cảm vào log. Dùng ID tham chiếu và metadata tối thiểu để truy vết.

Metric nên phản ánh cả thành công và độ trễ:

- Query/command latency.
- Transaction rollback rate.
- Duplicate command/event count.
- Retry count và retry exhaustion.
- Outbox oldest pending age.
- Consumer lag.
- Reconcile duration và số resource chưa hội tụ.
- Conflict count và số thao tác cần manual intervention.

## 14. Mẫu hợp đồng có thể dùng khi review

Với một thao tác khai báo quan trọng, có thể ghi ngắn gọn theo mẫu:

~~~text
Tên thao tác:
Mục tiêu:
Caller / owner:
Declarative source:
Consumer / engine / provider:
Version và config liên quan:

Input:
Preconditions:
Success result:
Invariants:

Read resources:
Write resources:
External side effects:
Transaction boundary:
Concurrency / conflict behavior:

Failure modes:
Retry policy:
Idempotency strategy:
Timing / visibility / consistency:

Authorization:
Observability IDs and states:
Contract tests:
~~~

Nếu chưa thể điền một mục quan trọng, đó là tín hiệu cần tìm hiểu thêm hoặc làm rõ yêu cầu trước khi tuyên bố hệ thống có bảo đảm tương ứng.

### Ví dụ review ngắn

Khai báo: @Transactional trên TransferService.transfer().

Không nên kết luận ngay: “Chuyển tiền là atomic”.

Hãy xác minh:

1. Caller lấy bean từ ApplicationContext hay tự tạo bằng new?
2. Lời gọi có qua proxy không?
3. Hai repository dùng cùng transaction manager/resource không?
4. Debit và credit có nằm trong cùng transaction?
5. Có kiểm tra đủ số hàng được cập nhật?
6. Exception nào kích hoạt rollback?
7. Optimistic/pessimistic locking bảo vệ cạnh tranh ra sao?
8. Có gọi payment provider hoặc gửi message trong transaction không?
9. Nếu response mất sau commit, caller tra cứu kết quả bằng gì?
10. Integration test nào chứng minh các điều kiện trên?

Chỉ sau khi có bằng chứng cho từng điều kiện, mới có thể mô tả chính xác mức atomicity của use case.

## 15. Những lỗi suy luận thường gặp

### Suy ra hành vi từ tên annotation

@Async không bảo đảm mọi lời gọi chạy ở thread khác; phải có async infrastructure và đường gọi phù hợp. @Transactional không tự biến nhiều hệ thống ngoài thành một transaction.

### Suy ra side effect từ cú pháp

Một pipeline Stream trông như phép biến đổi nhưng lambda có thể gọi API hoặc sửa shared state. Một SELECT có thể gọi function hoặc lấy lock.

### Suy ra thành công từ response tiếp nhận

HTTP 202 hoặc trạng thái accepted thường chỉ nói yêu cầu được tiếp nhận. Desired state chưa chắc đã hội tụ; event chưa chắc đã được consumer xử lý.

### Suy ra atomicity từ một annotation

Transaction chỉ bảo vệ resource được enlist trong transaction manager. HTTP, email và broker thường không rollback cùng database transaction.

### Suy ra retry an toàn từ timeout

Timeout chỉ nói caller không nhận được kết quả đúng hạn. Nó không chứng minh downstream chưa thực hiện side effect.

### Bỏ qua cấu hình và phiên bản

Cùng một khai báo có thể có semantics khác khi provider, proxy mode, isolation, schema hoặc controller version thay đổi.

### Chỉ kiểm thử happy path

Hợp đồng quan trọng nhất thường bộc lộ ở lúc crash, timeout, conflict, retry và chạy đồng thời. Không kiểm thử các trường hợp này thì chưa có đủ bằng chứng cho bảo đảm đầu cuối.

## 16. Quy trình xác định hợp đồng đầu cuối

Khi review một từ khóa hoặc cấu hình khai báo, hãy làm theo trình tự:

1. Xác định chính xác ý định nghiệp vụ, không bắt đầu từ tên annotation.
2. Xác định caller, input, resource và quyền sở hữu.
3. Tìm parser/compiler/provider/framework/controller diễn giải khai báo.
4. Xác nhận metadata hoặc cấu hình thực sự được kích hoạt trong runtime.
5. Xác định các read/write resource và side effect.
6. Chọn transaction boundary theo invariant cần bảo vệ.
7. Xác định concurrency, ordering và conflict behavior.
8. Liệt kê failure modes và trạng thái có thể tồn tại sau mỗi lỗi.
9. Thiết kế idempotency, retry, deduplication hoặc compensation.
10. Nêu thời điểm kết quả có hiệu lực và nơi có thể nhìn thấy.
11. Xác định security, version và operational configuration.
12. Viết test cho success, failure, timeout, duplicate và concurrency.
13. Gắn log/metric/trace để xác minh điều đã xảy ra.
14. Chỉ công bố những bảo đảm đã được kiểm tra và có bằng chứng.

## Kết luận

Một từ khóa khai báo mô tả ý định ở một lớp, còn hợp đồng đầu cuối mô tả điều hệ thống thực sự bảo đảm qua parser, provider, runtime, resource và các hệ thống bên ngoài. Để xác định hợp đồng, cần làm rõ input, preconditions, invariants, side effects, transaction boundary, concurrency, lỗi, retry, idempotency, thời điểm hiệu lực, consistency và observability. SELECT, Stream pipeline, @Transactional, DSL retry hay desired-state manifest đều cần được đánh giá trong ngữ cảnh engine và môi trường thực thi cụ thể. Khi hợp đồng được viết thành điều kiện có thể kiểm thử và được đối chiếu với trạng thái runtime, nhóm phát triển có thể giải thích chính xác hệ thống làm gì, thất bại ở đâu và phục hồi như thế nào.
