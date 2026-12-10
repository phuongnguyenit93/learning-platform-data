# Đối chiếu tính đúng cùng khả năng tiếp tục phục vụ sau tranh chấp

Khi nhiều request cùng đọc hoặc cập nhật một tài nguyên, hệ thống phải giải quyết tranh chấp để bảo vệ dữ liệu. Nhưng xử lý đúng xung đột chỉ là một nửa yêu cầu. Dịch vụ cũng cần tiếp tục phục vụ các thao tác hợp lệ trong giới hạn đã cam kết, giải phóng tài nguyên sau khi xung đột kết thúc và phục hồi mà không để lại dữ liệu sai hoặc công việc bị kẹt.

Một bài kiểm thử độ tin cậy vì vậy cần trả lời đồng thời hai câu hỏi:

- **Tính đúng (correctness):** mọi kết quả commit có tuân thủ invariant nghiệp vụ và consistency guarantee đã chọn không?
- **Khả năng tiếp tục phục vụ (continued service):** trong khi contention xảy ra, request có được xử lý, từ chối hoặc trì hoãn theo policy có giới hạn và dễ dự đoán không?

Một hệ thống có thể giữ dữ liệu đúng bằng cách khóa mọi thao tác rất lâu, nhưng khi đó người dùng không thể hoàn tất công việc. Ngược lại, hệ thống có thể giữ throughput cao bằng cách bỏ qua xung đột, nhưng tạo số dư âm, đặt chỗ vượt tồn kho hoặc ghi đè cập nhật. Mục tiêu kiểm thử là tìm được hành vi vừa bảo vệ dữ liệu vừa duy trì tiến triển có kiểm soát.

Bài học này thuộc chương **Đồng thời và tranh chấp** của module **kiểm thử độ tin cậy**, tập trung vào **Đối chiếu tính đúng cùng khả năng tiếp tục phục vụ sau tranh chấp**. Nội dung kết hợp invariant dữ liệu, consistency model, xử lý conflict, đo SLI/SLO, fault injection và bằng chứng phục hồi theo RTO/RPO.

## 1. Hai trục đánh giá phải được kiểm tra cùng nhau

### 1.1. Tính đúng của dữ liệu và nghiệp vụ

Tính đúng không chỉ có nghĩa database không báo lỗi. Kết quả sau khi nhiều thao tác đồng thời hoàn tất phải thỏa mãn các quy tắc nghiệp vụ.

Ví dụ với tồn kho:
- Số lượng đã giữ chỗ không vượt lượng có thể bán.
- Một reservation chỉ được xác nhận một lần.
- Hủy reservation phải trả lại đúng số lượng.
- Tổng số lượng khả dụng, đã giữ và đã bán phải được đối soát theo mô hình dữ liệu.
- Một request timeout rồi retry không được tạo hai đơn hàng.

Với tài khoản:
- Debit và credit của một chuyển khoản phải cân bằng.
- Không có hai lần ghi nợ cho cùng logical transfer.
- Số dư không vi phạm giới hạn nghiệp vụ.
- Giao dịch đã commit không biến mất sau khi response bị mất.

Các quy tắc này được gọi là **invariant**. Invariant cần được viết thành điều kiện có thể kiểm tra tự động, không chỉ mô tả bằng câu chữ.

### 1.2. Khả năng tiếp tục phục vụ

Khả năng tiếp tục phục vụ không có nghĩa mọi request đều phải thành công bất kể tải. Dịch vụ cần có policy rõ ràng khi contention vượt năng lực:
- Request được phục vụ trong giới hạn latency.
- Request có thể chờ trong queue hữu hạn.
- Request không thể xử lý được từ chối sớm với lỗi có thể hiểu và xử lý.
- Retry có giới hạn và không khuếch đại tải vô hạn.
- Một tenant hoặc request class không chiếm hết tài nguyên chung.
- Khi tranh chấp giảm, backlog được drain và throughput phục hồi.
- Các thao tác quan trọng không bị starvation ngoài wait budget.

Một hệ thống từ chối một phần request theo admission policy có thể đang hoạt động đúng. Một hệ thống trả success nhanh nhưng ghi sai dữ liệu thì không đạt.

### 1.3. Ma trận kết quả

| Tính đúng | Tiếp tục phục vụ | Diễn giải |
|---|---|---|
| Đạt | Đạt | Mục tiêu mong muốn: dữ liệu đúng và tiến triển ổn định |
| Đạt | Không đạt | An toàn dữ liệu nhưng contention làm dịch vụ kẹt hoặc suy giảm quá mức |
| Không đạt | Đạt | Throughput có vẻ tốt nhưng có lost update, duplicate hoặc invariant violation |
| Không đạt | Không đạt | Vừa sai dữ liệu vừa mất khả năng phục vụ |

Không gộp hai trục thành một điểm trung bình. Một vi phạm invariant quan trọng không được bù bằng throughput cao.

## 2. Xác định invariant trước khi tạo tải

Invariant là điều kiện phải luôn đúng ở trạng thái được phép quan sát, đặc biệt sau commit và sau phục hồi. Cần phân loại invariant theo phạm vi.

### 2.1. Invariant ở một bản ghi

Ví dụ:
- Quantity không âm.
- Version tăng đơn điệu.
- State chỉ chuyển theo transition hợp lệ.
- Một record không thể ở hai trạng thái terminal mâu thuẫn.
- Owner và fencing token phải khớp khi ghi.

### 2.2. Invariant giữa nhiều bản ghi

Ví dụ:
- Tổng debit bằng tổng credit trong một transfer.
- Một order chỉ tham chiếu đến một payment authorization hợp lệ.
- Tổng reservation không vượt inventory capacity.
- Một user không có hai active lease cho cùng một resource nếu policy yêu cầu exclusive ownership.
- Parent record và child records được tạo hoặc cập nhật theo transaction boundary đã định.

### 2.3. Invariant theo thời gian và lịch sử

Một số quy tắc không thể kiểm tra chỉ bằng cách nhìn trạng thái cuối:
- Một thao tác đã trả success phải có kết quả bền vững theo contract.
- Sau khi client đã đọc một version mới, lần đọc sau không được quay về version cũ nếu guarantee là monotonic reads.
- Một operation đã commit không được thực hiện lại side effect khi message redelivery.
- Hai thao tác không thể được sắp thứ tự theo một lịch sử hợp lệ nếu chúng vi phạm real-time ordering được cam kết.

Cần lưu operation history để kiểm tra những invariant phụ thuộc thứ tự.

### 2.4. Ví dụ invariant dạng kiểm tra

~~~python
def assert_inventory_invariants(stock, reservations, sold):
    assert stock >= 0
    assert reservations >= 0
    assert sold >= 0
    assert reservations + sold <= stock

def assert_transfer_invariants(debits, credits, transfer_id):
    assert debits[transfer_id] == credits[transfer_id]
~~~

Đây là ví dụ minh họa. Trong hệ thống thực, cần xác định rõ stock là tổng capacity hay lượng còn lại, reservation có thể hết hạn hay không và ledger có bút toán bù trừ. Oracle phải khớp chính xác với semantics nghiệp vụ.

## 3. Chọn consistency guarantee phù hợp

Không thể đánh giá kết quả concurrent nếu chưa xác định hệ thống hứa hẹn mức nhất quán nào.

### 3.1. Atomicity

Một thao tác hoặc transaction phải được xem như hoàn tất toàn bộ hoặc không có phần nào được commit trong phạm vi atomic boundary. Nếu thao tác gồm nhiều hệ thống, atomicity end-to-end không tự có; cần workflow, saga, outbox/inbox hoặc compensation.

### 3.2. Isolation và serializability

Isolation quy định các transaction đồng thời có thể quan sát ảnh hưởng của nhau như thế nào. Serializable isolation yêu cầu kết quả tương đương với một thứ tự tuần tự hợp lệ của các transaction, dù chúng thực thi đồng thời.

Serializable không đồng nghĩa mọi request có thể đọc kết quả mới nhất theo thời gian thực giữa nhiều replica. Cần phân biệt transaction isolation với consistency của distributed read.

### 3.3. Linearizability

Linearizability yêu cầu mỗi operation có thể được xem như xảy ra tại một thời điểm duy nhất giữa lúc invocation và response, đồng thời giữ thứ tự real-time: nếu A hoàn tất trước khi B bắt đầu, A phải đứng trước B trong lịch sử tuần tự tương đương.

Guarantee này hữu ích với counter, lock, reservation, leader state hoặc API cần quan sát thứ tự cập nhật chặt chẽ. Nó có thể đòi hỏi coordination và ảnh hưởng availability khi partition.

### 3.4. Eventual consistency

Eventual consistency cho phép replica hoặc projection tạm thời khác nhau, nhưng nếu không có cập nhật mới và hệ thống hội tụ, các bản sao cuối cùng sẽ hội tụ theo semantics đã định.

Kiểm thử eventual consistency cần có:
- Giới hạn hội tụ hoặc mục tiêu convergence time.
- Cách đọc được phép thấy stale state.
- Quy tắc xử lý write conflict.
- Đảm bảo không mất acknowledged write theo durability contract.
- Kiểm tra monotonicity hoặc read-your-writes nếu API hứa hẹn.

Không được gọi một stale read là lỗi nếu contract cho phép, nhưng phải xác minh nó nằm trong giới hạn và không làm vi phạm invariant nghiệp vụ.

### 3.5. Đọc lại contract trước khi kết luận

| Guarantee | Câu hỏi kiểm thử |
|---|---|
| Read-your-writes | Client có thấy cập nhật của chính mình sau khi ghi thành công không? |
| Monotonic reads | Một client có bị lùi về version cũ hơn đã quan sát không? |
| Monotonic writes | Cập nhật của một client có giữ thứ tự đã gửi không? |
| Causal consistency | Quan hệ nhân quả giữa các thao tác có được giữ không? |
| Linearizability | Có thể sắp lịch sử theo thứ tự real-time hợp lệ không? |
| Eventual consistency | Các replica có hội tụ trong giới hạn đã định không? |
| Serializable transaction | Kết quả có tương đương một thứ tự transaction tuần tự không? |

Một API có thể dùng các guarantee khác nhau cho endpoint khác nhau. Ghi rõ contract cho từng critical operation.

## 4. Các lỗi dữ liệu thường gặp khi có tranh chấp

### 4.1. Lost update

Hai request cùng đọc version cũ rồi ghi toàn bộ record. Ghi sau ghi đè thay đổi của ghi trước.

Ví dụ:
- Số lượng ban đầu là 10.
- Request A đọc 10 và trừ 2.
- Request B cũng đọc 10 và trừ 3.
- A ghi 8.
- B ghi 7.
- Kết quả đúng phải là 5, nhưng hệ thống lưu 7.

Cách bảo vệ:
- Atomic update tại database.
- Optimistic concurrency với version/compare-and-set.
- Pessimistic lock trong transaction ngắn.
- Một owner duy nhất cho key nếu semantics cho phép.

### 4.2. Write skew

Hai transaction đọc các giá trị khác nhau rồi cập nhật các bản ghi riêng biệt. Mỗi transaction thấy điều kiện ban đầu vẫn đúng, nhưng kết hợp hai ghi lại vi phạm invariant toàn cục.

Ví dụ, quy tắc yêu cầu luôn có ít nhất một bác sĩ trực. Hai transaction cùng thấy hai bác sĩ đang trực và mỗi transaction cho một người nghỉ. Nếu chỉ khóa bản ghi của người tương ứng, cả hai có thể commit và không còn ai trực.

Cần dùng isolation phù hợp, khóa hoặc constraint thể hiện invariant toàn cục.

### 4.3. Duplicate side effect

Client timeout sau khi server đã commit, rồi gửi lại thao tác. Nếu server không nhận diện logical operation cũ, side effect có thể lặp.

Ví dụ:
- Payment authorization đã thành công.
- Response bị mất.
- Client retry.
- Payment được authorize lần nữa.

Dùng idempotency key, unique constraint hoặc deduplication record tại nơi commit side effect.

### 4.4. Partial commit giữa nhiều hệ thống

Một service ghi database thành công nhưng publish event thất bại. Consumer khác không biết thay đổi đã xảy ra. Hoặc payment thành công nhưng order state không được cập nhật.

Cần transactional outbox/inbox, saga, reconciliation và trạng thái trung gian rõ ràng. Không giả định một transaction database tự bao trùm các network call.

### 4.5. Stale read và read-after-write

Một write đã được xác nhận ở primary, nhưng request tiếp theo đọc từ replica chưa bắt kịp. Client nhìn thấy dữ liệu cũ.

Nếu API cam kết read-your-writes, đây là lỗi. Nếu API cho phép eventual consistency, cần kiểm tra stale window và convergence. Cần ghi version hoặc commit token để đối chiếu.

## 5. Phân biệt conflict được xử lý đúng và lỗi bị che giấu

Conflict không nhất thiết là lỗi. Optimistic concurrency có thể từ chối một cập nhật với version conflict; database có thể abort một transaction deadlock victim. Đó là hành vi đúng nếu caller nhận kết quả rõ và có thể retry an toàn.

Các kết quả cần phân biệt:
- **Committed:** operation đã commit và có bằng chứng bền vững.
- **Rejected:** operation bị từ chối trước commit theo policy.
- **Aborted:** transaction rollback và không để lại partial state.
- **Conflict:** version/lock conflict được báo rõ.
- **Timed out, outcome unknown:** caller không biết server đã commit chưa.
- **Compensated:** side effect đã xảy ra và được bù theo workflow.
- **Duplicate suppressed:** retry được nhận diện là cùng logical operation.
- **Pending:** operation còn đang xử lý và có trạng thái truy vấn được.

Timeout không đồng nghĩa aborted. Nếu outcome chưa rõ, caller cần tra cứu operation ID hoặc idempotency key trước khi thử lại.

## 6. Cơ chế điều phối tranh chấp

### 6.1. Optimistic concurrency control

Ứng dụng đọc record kèm version rồi ghi với điều kiện version chưa đổi. Nếu version đã thay đổi, update bị từ chối và caller phải đọc lại hoặc trả conflict.

Ưu điểm:
- Không giữ lock lâu trong lúc tính toán.
- Phù hợp khi conflict tương đối hiếm.
- Có thể scale tốt với nhiều thao tác độc lập.

Rủi ro:
- Retry storm khi conflict thường xuyên.
- Công việc tính toán lại nhiều lần.
- Một hot key có thể khiến nhiều caller liên tục thua.
- Retry phải giữ idempotency và deadline.

### 6.2. Pessimistic locking

Transaction khóa tài nguyên trước khi cập nhật. Các caller khác chờ hoặc timeout.

Ưu điểm:
- Giảm việc nhiều caller cùng tính trên state cũ.
- Phù hợp với invariant cần tuần tự hóa.
- Conflict được biểu hiện qua wait/lock timeout.

Rủi ro:
- Lock wait tăng latency.
- Deadlock khi thứ tự lock không nhất quán.
- Một transaction dài có thể chặn nhiều caller.
- Lock contention làm giảm throughput.

Giữ transaction ngắn, thống nhất lock order và không gọi dependency ngoài khi đang giữ lock nếu có thể.

### 6.3. Atomic primitive và compare-and-set

Counter, reservation hoặc state transition có thể được thực hiện bằng atomic update, compare-and-set hoặc conditional write tại nơi lưu trữ. Điều kiện và cập nhật cần nằm trong cùng thao tác nguyên tử.

Không đọc giá trị ở client, tính toán rồi ghi lại nếu một atomic operation có thể biểu diễn invariant. Tuy nhiên, atomic update cho một field không tự bảo đảm invariant giữa nhiều record.

### 6.4. Lease và fencing token

Lease cấp quyền sử dụng tài nguyên trong một khoảng thời gian. Khi lease hết hạn, owner mới có thể được cấp quyền. Nhưng owner cũ có thể vẫn chạy sau pause hoặc network partition và nghĩ mình còn quyền.

Fencing token là số thứ tự tăng đơn điệu được gắn với quyền sở hữu. Tài nguyên đích từ chối thao tác từ token cũ hơn. Chỉ hết TTL không đủ để ngăn stale owner ghi dữ liệu.

## 7. Giữ dịch vụ tiếp tục phục vụ khi contention tăng

Dịch vụ cần định nghĩa hành vi khi số waiter, conflict hoặc lock duration tăng.

Các biện pháp:
- **Bounded queue:** giới hạn số công việc chờ và tuổi công việc.
- **Admission control:** từ chối sớm khi không còn capacity.
- **Per-key serialization:** tuần tự hóa thao tác trên hot key.
- **Bulkhead:** tách tài nguyên giữa các workload hoặc tenant.
- **Fair scheduling:** tránh một nhóm request bị starvation.
- **Backpressure:** điều tiết producer theo tốc độ consumer.
- **Load shedding:** bỏ hoặc từ chối công việc không quan trọng theo policy.
- **Deadline propagation:** tránh giữ tài nguyên sau khi request đã hết hạn.
- **Retry budget:** giới hạn tải phát sinh từ conflict hoặc timeout.

Không nên tăng queue vô hạn để che giấu contention. Queue dài có thể giữ request đã hết deadline, tiêu thụ memory và kéo dài thời gian phục hồi.

### 7.1. Degraded mode

Một service có thể tiếp tục phục vụ một phần chức năng khi tài nguyên bị tranh chấp:
- Cho phép đọc nhưng tạm từ chối ghi vào hot key.
- Tạm dừng tác vụ nền không thiết yếu.
- Giảm concurrency của một dependency.
- Ưu tiên request có deadline gần hoặc criticality cao theo policy.
- Trả trạng thái pending có thể truy vấn thay vì giữ connection mở quá lâu.

Degraded mode cần được thiết kế trước và có metric. Không âm thầm bỏ bước nghiệp vụ hoặc trả success khi side effect chưa commit.

### 7.2. Fairness và giới hạn chờ

Throughput tổng có thể tốt trong khi một tenant hoặc request class bị đói. Theo dõi wait age theo:
- Tenant.
- Priority class.
- Endpoint.
- Resource key.
- Reader/writer.
- Foreground/background work.

Đặt wait budget hoặc aging policy. Một công việc quá hạn phải có hành vi xác định: được ưu tiên, bị từ chối, hết hạn hoặc chuyển sang queue khác.

## 8. Retry và idempotency trong môi trường contention

Conflict thường dẫn đến retry, nhưng retry thiếu kiểm soát có thể làm contention tăng thêm.

Một retry policy an toàn cần:
1. Chỉ retry lỗi được phân loại là transient hoặc conflict có thể giải quyết bằng đọc lại.
2. Có giới hạn số attempt.
3. Dùng backoff và jitter để tránh đồng bộ.
4. Tôn trọng deadline tổng.
5. Giữ logical operation ID ổn định.
6. Dùng idempotency cho side effect.
7. Ghi attempt ID riêng.
8. Dừng retry khi đã hết budget hoặc outcome chưa rõ cần reconciliation.

Ví dụ pseudo-code:

~~~python
def update_with_retry(operation_id, deadline, max_attempts):
    for attempt in range(max_attempts):
        remaining = deadline.monotonic_remaining()
        if remaining <= 0:
            raise TimeoutError("operation deadline exhausted")

        current = read_state()
        try:
            return compare_and_set(
                expected_version=current.version,
                new_value=calculate(current),
                operation_id=operation_id,
                timeout=remaining,
            )
        except VersionConflict:
            if attempt + 1 == max_attempts:
                raise
            sleep(backoff_with_jitter(attempt, deadline))
~~~

Đây là pseudocode. Trong triển khai thật, cần bảo đảm compare-and-set và deduplication được thực hiện ở nơi có authority; không tạo operation ID mới cho mỗi retry.

### 8.1. Không nhầm attempt với logical operation

Một logical operation có thể có nhiều attempt. Báo cáo cần tách:
- Logical operations accepted.
- Attempts sent.
- Conflicts.
- Aborts.
- Retries.
- Logical operations committed.
- Logical operations rejected.
- Operations có outcome unknown.

Nếu chỉ đếm attempts, retry storm có thể làm throughput trông cao dù số nghiệp vụ hoàn tất không tăng.

## 9. Kiểm tra correctness bằng history và oracle

Để xác minh concurrent behavior, cần ghi lịch sử invocation/response của mỗi operation.

Một history record có thể gồm:
- Logical operation ID.
- Attempt ID.
- Operation type và input.
- Invocation time.
- Response time.
- Result/status.
- Version trước và sau.
- Resource/key được cập nhật.
- Transaction/commit ID.
- Idempotency key đã giả danh.
- Instance/region và config version.

### 9.1. Sequential reference model

Viết một mô hình tuần tự đơn giản thể hiện semantics đúng của nghiệp vụ. Sau khi test concurrent hoàn tất, so sánh history thực với các thứ tự tuần tự hợp lệ.

Ví dụ với inventory:
- reserve(qty) chỉ thành công nếu available >= qty.
- release(reservation_id) chỉ được thực hiện một lần.
- confirm(reservation_id) chỉ chuyển một reservation hợp lệ sang sold.
- Tổng reserved + sold không vượt capacity.

Reference model là oracle độc lập; không dùng cùng implementation code với service nếu điều đó có thể lặp lại cùng bug.

### 9.2. Linearizability checking

Nếu API hứa linearizability, kiểm tra xem có thể sắp các operation thành thứ tự tuần tự thỏa:
- Semantics của reference model.
- Quan hệ real-time: operation A hoàn tất trước khi B bắt đầu thì A đứng trước B.
- Mỗi response tương ứng với kết quả hợp lệ.

Một test chỉ so sánh trạng thái cuối có thể bỏ sót lịch sử không hợp lệ đã bị một update sau đó che lấp. History checker giúp phát hiện lỗi thứ tự.

### 9.3. Serializable history

Với transaction database, có thể kiểm tra lịch sử tương đương một lịch tuần tự theo isolation contract. Serializability không tự đồng nghĩa linearizability; linearizability còn giữ real-time order của các operation.

### 9.4. Eventual convergence

Với hệ thống eventual consistency, kiểm tra:
- Không có acknowledged update bị mất ngoài durability contract.
- Replica hội tụ sau khi ngừng ghi mới.
- Convergence time nằm trong giới hạn.
- Các invariant không bị vi phạm trong trạng thái được phép quan sát.
- Read-your-writes/monotonic reads được giữ nếu API cam kết.

Không áp dụng linearizability checker cho API được thiết kế eventual consistency nếu contract không yêu cầu; dùng oracle tương ứng với consistency model.

## 10. Tạo contention có thể tái lập

Một test hữu ích cần điều khiển được mức tranh chấp và có thể lặp lại.

### 10.1. Hot key và phân bố tải

Các profile thường dùng:
- **Uniform:** request phân bố tương đối đều trên các key.
- **Zipf/skewed:** một số key nhận phần lớn traffic.
- **Single hot key:** nhiều worker cùng tranh một tài nguyên.
- **Burst:** nhiều request đến cùng lúc.
- **Mixed workload:** read, write, background job và retry cùng hoạt động.
- **Long holder:** một thao tác giữ lock hoặc connection lâu hơn bình thường.

Uniform load có thể không phát hiện contention trên hot key. Cần test cả phân bố thực tế và worst-case có kiểm soát.

### 10.2. Đồng bộ thời điểm bắt đầu

Barrier hoặc coordinated start có thể làm nhiều worker bắt đầu cùng lúc để tạo race window. Tuy nhiên, không nên chỉ dùng barrier rồi kết luận về production; cần thêm profile arrival rate liên tục và burst theo thời gian.

Ví dụ harness minh họa:

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

workers = 32
start_gate = Barrier(workers)

def contender(operation_id, resource_id):
    start_gate.wait()
    return service.update(
        resource_id=resource_id,
        operation_id=operation_id,
    )

with ThreadPoolExecutor(max_workers=workers) as pool:
    futures = [
        pool.submit(contender, f"op-{i}", "hot-resource")
        for i in range(workers)
    ]
    results = [future.result() for future in futures]
~~~

Harness cần được điều chỉnh cho client thật. Ghi latency, response, operation ID và kết quả; sau đó đọc lại state chuẩn và chạy invariant checker. Không để thread pool của load generator trở thành bottleneck.

## 11. Fault injection trong lúc có contention

Fault injection giúp kiểm tra hành vi khi resource holder, coordinator hoặc dependency bị gián đoạn đúng lúc có tranh chấp.

| Fault | Điểm tiêm | Câu hỏi cần xác minh |
|---|---|---|
| Process crash | Sau khi lấy lock, trước commit | Lock có được giải phóng? Transaction có rollback? |
| Network timeout | Sau khi server có thể đã commit | Client có tra cứu outcome trước retry không? |
| Database failover | Trong lúc nhiều transaction đang chờ | Acknowledged write và recovery có đúng contract? |
| Lock holder pause | Trong critical section | Lease/fencing có ngăn stale owner ghi không? |
| Connection reset | Trong transaction hoặc commit response | Kết quả unknown có được reconcile không? |
| Queue consumer restart | Sau side effect, trước ack | Redelivery có idempotent không? |
| Retry burst | Khi conflict rate tăng | Retry budget/backoff có giữ tải hữu hạn? |
| Hot partition | Một key/partition nhận burst | Các key khác có tiếp tục phục vụ? |
| Partial dependency failure | Một dependency chậm, dependency khác bình thường | Bulkhead có cô lập contention? |
| Clock/timer disturbance | Lease hoặc deadline path | Duration và expiry có dùng clock phù hợp? |

Tiêm từng fault riêng trước, sau đó mới kết hợp contention và fault nếu cần. Mỗi lần chạy cần target, duration, Run ID, stop condition và phương án gỡ fault.

## 12. Quy trình kiểm thử từ baseline đến phục hồi

### Bước 1: Xác định contract

Ghi consistency guarantee, invariant, logical operation, retry semantics, idempotency và hành vi khi conflict.

### Bước 2: Ghi baseline

Thu thập throughput logical operation, latency, error rate, lock wait, pool utilization, queue age, conflict rate và resource saturation.

### Bước 3: Tạo workload

Chạy uniform, hot-key, burst và mixed workload. Bắt đầu với mức thấp để xác minh oracle, sau đó tăng concurrency theo nấc.

### Bước 4: Tạo tranh chấp

Cho nhiều operation cùng đọc/ghi một key hoặc tập resource có quan hệ. Ghi history đầy đủ và đảm bảo test harness có thể đối soát.

### Bước 5: Tiêm fault

Restart process, pause lock holder, làm chậm dependency hoặc failover store trong thời điểm đã chọn. Theo dõi cả resource owner và waiter.

### Bước 6: Kiểm tra tính đúng

Chạy invariant checker, history checker hoặc reconciliation. Phân biệt committed, aborted, rejected và outcome unknown. Không suy luận từ HTTP status đơn lẻ.

### Bước 7: Kiểm tra khả năng tiếp tục phục vụ

Đo success rate, logical throughput, p95/p99, wait age, rejection, queue drain và fairness theo nhóm. Xác minh degraded mode hoặc admission control đúng policy.

### Bước 8: Gỡ fault và phục hồi

Xác minh lock/connection được release, transaction không còn orphan, retry dừng, queue drain và service trở về stable window. Đo thời gian từ detection đến phục hồi ổn định.

## 13. Metric và bằng chứng cần thu thập

| Nhóm | Metric/evidence | Ý nghĩa |
|---|---|---|
| Logical throughput | committed operations/sec | Có bao nhiêu nghiệp vụ thực sự hoàn tất? |
| Attempt volume | attempts per logical operation | Retry có khuếch đại tải không? |
| Correctness | invariant violations, duplicate/missing operation | Dữ liệu có còn đúng? |
| History | invocation/response, version, commit order | Có lịch sử hợp lệ theo consistency model? |
| Conflict | version conflict, serialization abort, deadlock victim | Mức tranh chấp ra sao? |
| Lock | wait/hold duration, owner, waiter count | Tài nguyên bị giữ bao lâu? |
| Queue | depth, oldest age, rejected/expired work | Công việc có bị kẹt? |
| Resource | thread, connection, semaphore, CPU, memory | Resource nào là bottleneck? |
| Availability | successful critical requests, rejection, timeout | Người dùng còn được phục vụ không? |
| Fairness | wait age và throughput theo tenant/class | Có nhóm bị starvation không? |
| Recovery | first progress, queue drain, stable window | Khi nào service phục hồi ổn định? |
| Durability | acknowledged writes, recovery point, reconciliation | RPO có được đáp ứng? |

Gắn metric với Run ID, operation ID, attempt ID, tenant/test class, resource key đã giả danh, version và timestamp. Duration trong một process nên dùng monotonic clock; timestamp UTC phục vụ đối chiếu sự kiện giữa hệ thống.

### 13.1. Đo hai SLI riêng

Không dùng một SLI tổng hợp để thay cho cả tính đúng và khả năng phục vụ.

Ví dụ:
- Correctness SLI: tỷ lệ logical operation commit không vi phạm invariant.
- Service SLI: tỷ lệ request hợp lệ được hoàn tất trong latency budget hoặc nhận rejection có kiểm soát.
- Recovery SLI: thời gian từ khi fault được gỡ đến khi throughput và error rate duy trì trong stable window.

Invariant violation quan trọng có thể được xem là điều kiện fail tuyệt đối, kể cả khi tỷ lệ rất nhỏ.

## 14. Xác minh phục hồi sau tranh chấp

Khi contention giảm hoặc fault được gỡ, hệ thống cần trở về trạng thái có thể phục vụ ổn định.

Kiểm tra:
- Lock, lease và semaphore không còn owner mồ côi.
- Transaction bị abort đã rollback và nhả resource.
- Connection pool trở về mức bình thường.
- Queue backlog được drain theo tốc độ an toàn.
- Retry rate giảm về baseline.
- Operation có outcome unknown được reconcile.
- Idempotency record vẫn đủ để chặn duplicate trong retry window.
- Replica hoặc projection hội tụ theo contract.
- Không có stale writer tiếp tục ghi.
- Fairness và wait age trở về giới hạn.
- Critical SLI duy trì trong stable window.

### 14.1. RTO và RPO trong bối cảnh contention

RTO là thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn. Với contention, mốc kết thúc không nên chỉ là lần request đầu tiên thành công; cần định nghĩa service restored là khi critical operation duy trì SLI trong stable window.

RPO là mức dữ liệu có thể mất chấp nhận được sau sự cố. Nếu một write đã được xác nhận thành công, contract durability quyết định nó có được phép mất sau failover hay không. Ghi nhận commit position, acknowledged operation IDs và reconciliation để chứng minh.

Nếu contention chỉ gây abort các transaction chưa commit, RPO có thể không phát sinh mất dữ liệu đã xác nhận; nhưng vẫn cần kiểm tra operation unknown, side effect bên ngoài và event chưa publish.

## 15. Ví dụ: nhiều request cùng giữ chỗ tồn kho

Giả sử một sản phẩm còn 5 đơn vị. Có 20 request đồng thời, mỗi request muốn giữ 1 đơn vị.

Invariant:
- Số reservation thành công không vượt 5.
- Available quantity không âm.
- Mỗi logical request chỉ có tối đa một reservation.
- Request bị từ chối không tạo reservation.
- Sau retry hoặc message redelivery, reservation không bị nhân đôi.

Kịch bản:
1. Khởi tạo stock = 5.
2. Đồng bộ 20 worker bắt đầu reserve cùng lúc.
3. Ghi operation ID, attempt ID và response.
4. Một số worker có thể thành công; số còn lại nhận conflict hoặc insufficient stock.
5. Inject một số timeout sau khi server commit nhưng trước khi client nhận response.
6. Retry cùng logical operation ID.
7. Đối soát reservation ledger và stock counter.

Kết quả hợp lệ:
- Chính xác tối đa 5 reservation được commit.
- Retry của operation đã commit trả lại kết quả cũ hoặc nhận diện duplicate.
- Các operation còn lại được từ chối có kiểm soát.
- Không có lock hoặc queue bị kẹt sau khi contention giảm.
- Các request độc lập cho sản phẩm khác vẫn tiếp tục được phục vụ.

Nếu throughput thấp nhưng invariant đúng, cần điều tra lock scope, hot-key serialization và queue policy. Nếu throughput cao nhưng có hơn 5 reservation, hệ thống vi phạm correctness.

## 16. Ví dụ: tranh chấp cập nhật số dư

Hai logical transfer đồng thời sử dụng cùng tài khoản nguồn. Một transaction đọc balance, kiểm tra đủ tiền rồi ghi debit. Nếu kiểm tra và cập nhật không nằm trong cùng atomic boundary, cả hai có thể cùng thấy số dư đủ và cùng commit.

Cần xác minh:
- Kiểm tra balance và debit được thực hiện nguyên tử.
- Ledger entry có unique transfer ID.
- Debit và credit cân bằng.
- Retry không tạo debit lần hai.
- Transaction abort không để lại bút toán một phía.
- Sau failover, acknowledged transfer vẫn tồn tại theo durability contract.
- Request khác không bị block vô hạn bởi một transaction giữ lock lâu.

Một conditional update như “debit chỉ khi balance đủ” có thể giúp bảo vệ invariant ở một record; ledger nhiều bản ghi vẫn cần transaction hoặc workflow reconciliation phù hợp.

## 17. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Không có invariant violation hoặc lịch sử operation không hợp lệ theo contract.
- Không có duplicate/missing side effect sau retry, abort hoặc redelivery.
- Conflict được trả về hoặc retry theo semantics đã định.
- Logical throughput và latency nằm trong SLO ở các mức contention đã thử.
- Queue, lock wait và resource utilization có giới hạn.
- Không có workload class/tenant bị starvation vượt wait budget.
- Degraded mode/admission control hoạt động đúng khi capacity cạn.
- Sau khi gỡ fault, transaction và resource được giải phóng.
- Backlog drain và retry rate trở về vùng ổn định.
- RTO/RPO được xác minh bằng commit history và recovery evidence.

### Điều kiện dừng

- Bất kỳ invariant quan trọng nào bị vi phạm.
- Duplicate hoặc missing side effect không thể reconcile.
- Nhiều owner/stale writer cùng được chấp nhận.
- Lock wait hoặc queue age vượt safety threshold.
- Retry amplification vượt guardrail.
- Critical SLI vượt ngưỡng dừng.
- Fault lan ra ngoài tài nguyên hoặc tenant thử nghiệm.
- Test harness không còn tạo tải hoặc ghi history đáng tin cậy.

Dừng test ngay khi dữ liệu nghiệp vụ có nguy cơ bị hỏng hoặc fault vượt phạm vi. Không tiếp tục tăng concurrency chỉ để thu được một con số throughput cao hơn.

## 18. Đọc kết quả và phân loại nguyên nhân

- **Correctness pass, service pass:** policy tranh chấp và capacity đáp ứng mục tiêu.
- **Correctness pass, service degraded:** lock scope, hot key, queue hoặc fairness cần tối ưu.
- **Correctness fail, service pass:** thiếu atomicity, idempotency, version check hoặc consistency guarantee.
- **Correctness fail, service fail:** có thể có deadlock, resource exhaustion, recovery defect hoặc fault lan truyền.
- **Conflict rate cao nhưng invariant giữ đúng:** có thể là tải hot-key; đánh giá throughput, retry cost và admission policy.
- **Timeout với outcome unknown:** cần tra cứu commit record trước retry.
- **Backlog không drain sau fault:** có thể có orphan worker, lock chưa release hoặc retry loop.
- **Replica không hội tụ:** kiểm tra replication, event loss, conflict resolution và recovery process.

Báo cáo phải nêu rõ contract đã dùng, profile tải, số logical operations, số attempts, invariant checker result và stable recovery window. Không kết luận chung “đạt” chỉ từ HTTP success rate.

## 19. Mẫu đặc tả thí nghiệm

~~~yaml
experiment_id: REL-CONTENTION-CORRECTNESS-009
scenario: concurrent-reservation-with-intermittent-timeout
objective: Verify data invariants and bounded service progress under contention

scope:
  environment: isolated-reliability-test
  resource: inventory-item-test-009
  consistency_contract: atomic-reservation
  run_id: REL-CONTENTION-CORRECTNESS-009-R01

initial_state:
  stock_capacity: 5
  reserved_quantity: 0
  sold_quantity: 0

workload:
  concurrent_workers: 20
  logical_operations: 20
  operation: reserve-one-unit
  start_mode: synchronized-burst
  retry_policy:
    max_attempts: 3
    backoff: exponential-with-jitter
    stable_operation_id: true

faults:
  - type: response-timeout-after-commit
    target: reservation-response-path
    duration_seconds: 10
  - type: short-database-latency
    target: test-database
    duration_seconds: 15

invariants:
  - reserved_quantity >= 0
  - sold_quantity >= 0
  - reserved_quantity + sold_quantity <= stock_capacity
  - one_reservation_per_logical_operation
  - committed_operation_is_not_lost

observations:
  - logical_operations_accepted
  - logical_operations_committed
  - attempts_per_operation
  - conflict_count
  - transaction_abort_count
  - lock_wait_p95
  - queue_oldest_age
  - critical_request_success_rate
  - p95_latency
  - invariant_violation_count
  - duplicate_side_effect_count
  - unknown_outcome_count
  - recovery_stable_window

acceptance:
  - All invariants remain valid
  - No logical operation creates duplicate reservation
  - Unknown outcomes are reconciled before retry
  - Service remains within approved latency and progress budgets
  - Other resource keys remain serviceable
  - Backlog and retry rate return to baseline after fault removal

stop_conditions:
  - Any inventory invariant is violated
  - Duplicate or missing committed operation is detected
  - Fault escapes the isolated test resource
  - Critical SLI exceeds stop threshold
  - Evidence collection becomes unreliable

recovery:
  - Remove injected faults
  - Reconcile operation IDs and reservation ledger
  - Confirm locks and connections are released
  - Drain bounded queues
  - Verify stable throughput and correctness window

evidence:
  - Operation invocation/response history
  - Database transaction and commit records
  - Conflict and retry logs
  - Invariant checker output
  - Queue, lock and resource metrics
  - UTC timeline and run manifest
~~~

Các giá trị là ví dụ để minh họa. Capacity, concurrency, latency budget, retry count và stop threshold phải dựa trên workload và SLO của môi trường thử.

## 20. Những sai lầm thường gặp

- **Chỉ đo throughput:** có thể bỏ sót lost update hoặc duplicate.
- **Chỉ kiểm tra trạng thái cuối:** một lịch sử operation sai có thể bị update sau che lấp.
- **Không định nghĩa consistency contract:** kết luận stale read là lỗi hoặc chấp nhận dữ liệu sai không có cơ sở.
- **Coi timeout là rollback:** server có thể đã commit.
- **Tạo operation ID mới cho retry:** deduplication không còn nhận ra cùng logical operation.
- **Retry vô hạn khi conflict:** tăng contention và giảm khả năng phục vụ.
- **Dùng lock quá rộng:** correctness đạt nhưng throughput và fairness suy giảm.
- **Giữ lock qua network call:** làm thời gian giữ tài nguyên khó dự đoán.
- **Chỉ test tải phân bố đều:** bỏ sót hot key và tenant skew.
- **Chỉ test burst:** không phát hiện starvation kéo dài hoặc backlog steady-state.
- **Dùng cùng implementation làm oracle:** test có thể lặp lại cùng logic sai.
- **Bỏ qua outcome unknown:** retry có thể tạo side effect trùng.
- **Không đo recovery stable window:** một request thành công đầu tiên không chứng minh dịch vụ đã phục hồi.
- **Không đối soát acknowledged writes:** bỏ sót mất dữ liệu sau failover.
- **Không kiểm tra fairness:** throughput tổng tốt nhưng một nhóm request không tiến triển.

## 21. Checklist kiểm thử tính đúng và khả năng tiếp tục phục vụ

- [ ] Đã định nghĩa invariant ở cấp record, transaction, nghiệp vụ và lịch sử.
- [ ] Đã ghi consistency guarantee cho từng critical operation.
- [ ] Đã xác định logical operation ID, attempt ID và idempotency key.
- [ ] Đã phân biệt committed, aborted, rejected, conflict và outcome unknown.
- [ ] Có reference model/oracle độc lập để kiểm tra kết quả.
- [ ] Đã chọn history checker phù hợp với linearizability, serializability hoặc eventual consistency.
- [ ] Đã thử uniform, hot-key, burst, skewed và mixed workload.
- [ ] Đã thử optimistic conflict, pessimistic lock và retry behavior phù hợp.
- [ ] Đã kiểm tra timeout, cancellation, lease expiry và fencing.
- [ ] Đã thử fault tại các điểm trước/sau commit và trước response/ack.
- [ ] Đã đo logical throughput riêng với attempt throughput.
- [ ] Đã đo lock wait, queue age, resource utilization và fairness.
- [ ] Admission control, bounded queue, backpressure và degraded mode có policy rõ.
- [ ] Không có invariant violation, duplicate hoặc missing side effect.
- [ ] Sau fault, lock/connection được release và backlog drain.
- [ ] Acknowledged writes, RPO/RTO và stable recovery window được xác minh.
- [ ] Có stop condition, Run ID, timeline và evidence truy vết được.

## 22. Ghi nhớ

Kiểm thử tranh chấp phải chứng minh hai điều riêng biệt: dữ liệu vẫn đúng và dịch vụ vẫn có tiến triển. Correctness được đánh giá bằng invariant, consistency contract và lịch sử operation; continued service được đánh giá bằng logical throughput, latency, rejection có kiểm soát, fairness và khả năng phục hồi.

Hãy tạo contention có thể tái lập, kiểm tra hot key và retry, tiêm fault ở các ranh giới commit, rồi đối chiếu history với reference model. Sau khi gỡ fault, xác minh transaction, lock, connection và queue được giải phóng; acknowledged operation không mất hoặc lặp; SLI/SLO trở lại stable window và RTO/RPO đáp ứng mục tiêu đã định.
