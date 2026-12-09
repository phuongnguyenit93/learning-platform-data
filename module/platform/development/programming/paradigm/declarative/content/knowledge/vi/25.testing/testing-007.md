# Kiểm tra tính lũy đẳng, hội tụ và các cách chia dữ liệu

Một chương trình khai báo thường được thực thi nhiều lần: request có thể retry, stream có thể phát lại, worker có thể nhận trùng message, reconciler có thể chạy định kỳ và một phép tính có thể được chia cho nhiều partition. Để hệ thống vẫn đúng trong những tình huống đó, cần kiểm tra ba thuộc tính quan trọng: **tính lũy đẳng** (*idempotence*), **tính hội tụ** (*convergence*) và **tính đúng khi chia dữ liệu** (*partition correctness/invariance*).

Idempotence nói rằng lặp lại cùng một thao tác trong cùng điều kiện không làm thay đổi kết quả trạng thái sau lần đầu. Convergence nói rằng việc lặp lại một quy trình điều chỉnh sẽ đưa hệ thống tới trạng thái ổn định thỏa đặc tả mong muốn. Partition correctness nói rằng chia dữ liệu hoặc công việc thành nhiều phần, xử lý riêng rồi kết hợp phải giữ đúng semantics mà chương trình đã cam kết.

Ba thuộc tính này liên quan nhưng không thay thế nhau. Một thao tác có thể idempotent nhưng không hội tụ nếu nó luôn đặt trạng thái sai. Một reconciler có thể hội tụ dù từng bước không idempotent, nhưng retry khi lỗi có thể tạo side effect trùng lặp. Một phép tổng hợp có thể hội tụ theo từng worker nhưng cho kết quả sai khi cách chia partition làm mất dữ liệu hoặc gộp partial result không đúng.

## 1. Vì sao phải kiểm thử các thuộc tính này?

Trong hệ thống thực tế, một công việc hiếm khi chạy đúng một lần trong môi trường hoàn toàn ổn định.

- Client retry vì không nhận được response dù server có thể đã xử lý xong.
- Message broker giao lại message sau timeout hoặc worker crash.
- Stream replay một đoạn dữ liệu từ checkpoint.
- Controller định kỳ so sánh desired state với observed state.
- Database chia bảng thành partition hoặc query engine chia dữ liệu qua worker.
- Batch job chạy lại sau khi một phần đã ghi kết quả.
- Distributed task được chia nhỏ, chạy song song và tổng hợp kết quả.

Nếu thiết kế chỉ đúng khi mỗi lệnh chạy đúng một lần, không có lỗi và dữ liệu không đổi, hệ thống dễ tạo bản ghi trùng, tăng counter hai lần, gửi email lặp, bỏ sót partition hoặc không bao giờ hội tụ.

Kiểm thử các thuộc tính này giúp xác nhận hệ thống vẫn giữ invariant khi có retry, duplicate, partial failure, repartitioning, concurrency và drift.

## 2. Phân biệt idempotence, determinism, repeatability và convergence

Các thuật ngữ sau thường bị dùng lẫn nhau:

| Thuộc tính | Câu hỏi chính | Ý nghĩa |
|---|---|---|
| Idempotence | Lặp cùng thao tác có làm trạng thái thay đổi thêm không? | Áp dụng lại không tạo thêm thay đổi quan sát được sau lần đầu |
| Determinism | Cùng input/context có cho cùng output không? | Kết quả không phụ thuộc yếu tố ngẫu nhiên ngoài hợp đồng |
| Repeatability | Có thể chạy lại để tái tạo kết quả không? | Cần cố định dữ liệu, version, clock, seed và context phù hợp |
| Convergence | Lặp điều chỉnh có tiến tới trạng thái ổn định không? | Sai khác giảm hoặc cuối cùng đạt trạng thái mục tiêu |
| Partition invariance | Chia input khác nhau có giữ kết quả không? | Cách chia không làm đổi kết quả theo semantics đã định |

Ví dụ, `set status = 'PAID'` có thể idempotent nhưng không deterministic nếu nó đồng thời ghi timestamp hiện tại vào `updated_at`. Hàm random có thể deterministic khi cố định seed nhưng không idempotent nếu mỗi lần gọi cập nhật counter. Một reconciler có thể hội tụ về cấu hình mong muốn nhưng lần đầu vẫn phát sinh nhiều side effect.

## 3. Định nghĩa hình thức của tính lũy đẳng

Với phép biến đổi trạng thái (f), tính idempotent thường được mô tả:

\[
f(f(x)) = f(x)
\]

Sau khi áp dụng một lần, áp dụng lại không làm thay đổi kết quả cuối.

Ví dụ:

```text
setEnabled(true)
setEnabled(true)
```

Trạng thái cuối vẫn là `enabled = true`.

Ngược lại:

```text
incrementRetryCount()
incrementRetryCount()
```

Counter tăng hai lần, nên thao tác increment không idempotent.

### 3.1. Xác định đúng miền so sánh

Phải nói rõ `x` gồm những gì. Nếu chỉ so sánh resource state thì hai lần `PUT` có thể idempotent. Nếu tính cả audit log, metric, notification và response timestamp thì hai lần gọi có thể khác nhau.

Một hợp đồng thực tế thường xác định phần trạng thái nghiệp vụ cần giữ idempotent, đồng thời mô tả các event phụ trợ được phép phát sinh và cách khử trùng lặp chúng.

### 3.2. Idempotent result không nhất thiết có response giống hệt

Một API `PUT` có thể trả `200` ở lần đầu và `204` hoặc response khác ở lần sau. HTTP idempotence nói về effect dự kiến trên resource, không yêu cầu response bytes phải giống nhau.

### 3.3. Idempotence có thể phụ thuộc context

`setExpiration(now + 1 day)` không idempotent nếu mỗi lần retry lấy `now` mới. Nếu thời điểm được tính một lần rồi truyền như parameter cố định, việc ghi cùng expiration có thể idempotent. Test cần đóng băng clock hoặc cố định input khi kiểm tra luật này.

## 4. Idempotent command và non-idempotent command

So sánh một số thao tác:

| Thao tác | Idempotent? | Lý do |
|---|---|---|
| `set status = PAID` | Thường có | Gán cùng giá trị nhiều lần giữ cùng state |
| `ensure index exists` | Có nếu được thiết kế đúng | Nếu đã tồn tại thì không tạo thêm index |
| `DELETE resource by ID` | Có về state mục tiêu | Sau lần đầu resource đã vắng mặt; response có thể khác |
| `increment balance by 10` | Không | Mỗi lần gọi cộng thêm 10 |
| `append event` | Không nếu không deduplicate | Mỗi lần gọi thêm một event |
| `create resource with stable ID if absent` | Có nếu atomic | Retry không tạo resource thứ hai |
| `send email` | Không mặc định | Mỗi lần gọi có thể gửi thêm email |

### 4.1. Declarative ensure thay cho imperative increment

Nếu mục tiêu là counter phải bằng 5, đặc tả nên mô tả `desiredCount = 5`, để controller đọc state hiện tại rồi đặt về 5. Việc gửi lệnh `increment()` năm lần dễ bị sai khi retry hoặc chạy song song.

### 4.2. Upsert và unique constraint

`INSERT ... ON CONFLICT DO UPDATE` có thể hỗ trợ thao tác lặp an toàn nếu key và update expression được thiết kế phù hợp. Unique constraint giúp chống tạo hai bản ghi cùng định danh, nhưng không tự làm mọi update trở thành idempotent. Ví dụ `counter = counter + 1` trong nhánh update vẫn tăng mỗi lần retry.

## 5. Retry, at-least-once delivery và idempotency key

Trong distributed system, timeout không cho biết chắc thao tác chưa xảy ra. Server có thể đã commit nhưng response bị mất. Client retry có thể gửi cùng command lần nữa.

Một cách phổ biến là gắn idempotency key ổn định cho một ý định nghiệp vụ:

```text
POST /payments
Idempotency-Key: order-812-payment-attempt-1
```

Server lưu key cùng kết quả xử lý trong transaction hoặc cơ chế có tính nguyên tử. Khi nhận lại key đã xử lý, server trả lại kết quả đã lưu thay vì tạo payment mới.

### 5.1. Key phải đại diện đúng một ý định

Key không nên được tạo ngẫu nhiên lại ở mỗi lần retry. Nó cần được tạo ở boundary của business operation và giữ ổn định qua các lần gửi lại. Hai ý định khác nhau phải có key khác nhau.

### 5.2. Payload conflict

Nếu cùng key được gửi với payload khác, server nên từ chối hoặc xử lý theo hợp đồng rõ. Không được âm thầm trả kết quả của payload cũ cho một command mới.

### 5.3. Lưu idempotency record và side effect trong cùng boundary

Nếu server ghi idempotency key nhưng crash trước khi commit payment, hoặc commit payment nhưng chưa lưu kết quả key, retry có thể gây trạng thái không nhất quán. Cần transaction hoặc workflow/outbox/inbox phù hợp để ghi nhận command và effect một cách nguyên tử theo khả năng của hệ thống.

### 5.4. Retention và key expiration

Nếu xóa idempotency record quá sớm, một retry muộn có thể tạo side effect lần nữa. Thời gian lưu key cần phù hợp với retry window, thời gian xử lý message và yêu cầu audit.

## 6. Kiểm tra idempotence của API và command handler

Một test cơ bản:

1. Tạo state ban đầu (x).
2. Áp dụng command một lần, lấy state (x_1).
3. Áp dụng cùng command lần nữa, lấy state (x_2).
4. So sánh phần state được cam kết là idempotent: (x_1 = x_2).
5. Kiểm tra event, notification và audit theo contract riêng.

Không chỉ assert HTTP status. Hãy đọc lại resource hoặc kiểm tra database để xác nhận effect thực tế.

### 6.1. Test retry sau khi server đã commit nhưng response bị mất

Đây là tình huống quan trọng hơn retry khi server chưa xử lý:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as Database
    C->>S: Command + idempotency key K
    S->>DB: Commit effect and result for K
    DB-->>S: Commit OK
    Note over S,C: Response bị mất trên network
    C->>S: Retry command with same K
    S->>DB: Lookup K
    DB-->>S: Existing result
    S-->>C: Return stored result
```

Test cần chứng minh chỉ có một payment/order/event nghiệp vụ được tạo, dù request đã được xử lý hơn một lần.

### 6.2. Concurrent duplicate requests

Gửi đồng thời hai request cùng key. Chỉ một request được phép thực hiện effect; request còn lại phải chờ, nhận kết quả đã lưu hoặc nhận trạng thái đang xử lý theo hợp đồng. Test phải chạy qua database/locking thật hoặc test double có mô hình atomic tương ứng; một mock đơn luồng không phát hiện race.

## 7. Idempotence trong desired-state reconciliation

Controller khai báo thường nhận desired state, đọc observed state rồi tạo action để giảm sai khác.

Ví dụ:

```yaml
deployment:
  name: billing-api
  replicas: 3
  image: billing-api:v4
```

Reconciler có thể:

1. Đọc deployment hiện tại.
2. So sánh replica count và image với desired state.
3. Chỉ cập nhật field đang khác.
4. Đợi controller/runtime quan sát thay đổi.
5. Đọc lại và tiếp tục nếu còn drift.

Khi trạng thái đã đúng, lần reconcile sau nên trở thành no-op hoặc chỉ thực hiện kiểm tra không gây thay đổi. Đây là idempotence ở cấp trạng thái.

### 7.1. Reconcile là phép điều chỉnh, không phải script một lần

Imperative script có thể nói “tạo ba replica”. Reconciler nói “mong muốn có ba replica”. Nếu hiện tại có hai, cần tăng một; nếu có bốn, cần giảm một; nếu đã có ba, không cần thay đổi. Cùng desired state có thể được áp dụng lặp lại để xử lý drift.

### 7.2. Chỉ sửa phần thuộc quyền quản lý

Nếu controller chỉ sở hữu `replicas`, nó không nên ghi đè field `image` do controller khác quản lý. Field ownership và conflict policy là một phần của semantics; nếu không, nhiều reconciler có thể liên tục ghi đè nhau và không hội tụ.

## 8. Định nghĩa hội tụ và fixed point

Một trạng thái (x^*) là fixed point của phép điều chỉnh (R) nếu:

\[
R(x^*) = x^*
\]

Hệ thống đã đạt trạng thái ổn định: chạy reconcile thêm không làm thay đổi state mục tiêu.

Hội tụ mạnh hơn việc một lần chạy thành công. Một controller có thể chạy thành công nhưng state vẫn lệch vì API server chưa áp dụng, dependency chưa sẵn sàng hoặc một actor khác liên tục tạo drift.

### 8.1. Hội tụ về desired state

Với desired state (D) và observed state (O_n), quy trình hội tụ tạo chuỗi:

\[
O_0 \rightarrow O_1 \rightarrow O_2 \rightarrow \cdots \rightarrow D
\]

Không phải mọi bước đều tiến gần hơn theo một metric đơn giản. Có thể có trạng thái trung gian, retry, rollout hoặc chờ dependency. Điều cần xác định là điều kiện cuối và giới hạn thời gian/tiến triển.

### 8.2. Idempotence không bảo đảm convergence

Một reconciler luôn đặt `replicas = 2` có thể idempotent, nhưng nếu desired state yêu cầu 3 thì nó ổn định ở trạng thái sai. Một reconciler đặt đúng desired state nhưng mỗi lần tạo thêm audit resource trùng có thể hội tụ về workload state nhưng không idempotent trên toàn hệ thống.

### 8.3. Convergence cần điều kiện môi trường

Hội tụ thường giả định desired state ổn định, dependency cuối cùng khả dụng, quyền không bị từ chối vĩnh viễn, controller tiếp tục được chạy và các actor khác không tạo xung đột vô hạn. Test phải nêu rõ giả định và kiểm tra failure mode khi chúng không đúng.

## 9. Kiểm tra hội tụ qua nhiều vòng reconcile

Không nên chỉ gọi `reconcile()` một lần rồi assert thành công. Hãy mô phỏng nhiều vòng:

1. Khởi tạo observed state sai lệch.
2. Chạy reconcile.
3. Áp dụng các action vào fake API hoặc test environment.
4. Cập nhật observed state theo độ trễ thực tế giả lập.
5. Chạy vòng tiếp theo.
6. Xác minh cuối cùng đạt desired state trong giới hạn vòng/thời gian.
7. Chạy thêm một vòng và xác minh không phát sinh thay đổi ngoài contract.

Ví dụ test giả mã:

```java
for (int attempt = 0; attempt < 10; attempt++) {
    ReconcileResult result = controller.reconcile(desired, fakeCluster);
    fakeCluster.apply(result.actions());

    if (controller.isConverged(desired, fakeCluster.observe())) {
        break;
    }
}

assertTrue(controller.isConverged(desired, fakeCluster.observe()));
```

Đây là test model đơn giản. Với hệ thống bất đồng bộ, cần điều khiển scheduler/clock và chờ condition bằng polling có deadline, thay vì giả định action được áp dụng đồng bộ ngay lập tức.

### 9.1. Kiểm tra no-op sau hội tụ

Sau khi đạt desired state, chạy reconcile thêm nhiều lần. Xác minh không tạo resource mới, không tăng generation vô cớ, không gửi notification lặp và không liên tục cập nhật timestamp nếu các field đó không cần đổi.

### 9.2. Kiểm tra drift sau hội tụ

Thay đổi observed state ngoài ý muốn, ví dụ scale deployment xuống 1 replica. Reconciler cần phát hiện drift và đưa state về 3 theo policy. Sau khi phục hồi, các vòng tiếp theo lại phải ổn định.

## 10. Eventual consistency và điều kiện quan sát

Trong hệ thống phân tán, write thành công không có nghĩa mọi read replica hoặc controller cache thấy thay đổi ngay. Một reconciler có thể đọc stale state và lặp lại action đã gửi.

Test cần mô phỏng:

- Write được xác nhận nhưng read model cập nhật trễ.
- Event đến trước hoặc sau state update.
- Cache trả version cũ.
- API trả timeout dù server đã commit.
- Controller nhận cùng event nhiều lần.
- Hai vòng reconcile chạy chồng nhau.

### 10.1. Version, generation và resource version

Dùng version hoặc compare-and-set giúp phát hiện state đã đổi kể từ lúc đọc. Nếu update dựa trên version cũ bị từ chối, controller cần đọc lại và tính action mới thay vì ghi đè state mới hơn.

### 10.2. Không dùng sleep cố định làm bằng chứng hội tụ

Một `sleep(5 seconds)` có thể pass trên máy nhanh và fail trên môi trường chậm. Dùng condition polling với deadline, fake clock hoặc event/latch để chờ đúng điều kiện mong muốn.

## 11. Chia dữ liệu: partitioning thay đổi điều gì?

Partitioning chia một tập dữ liệu hoặc công việc thành nhiều phần để xử lý song song, phân tán hoặc quản lý riêng. Có thể chia theo:

- Hash của key.
- Khoảng giá trị (range partition).
- Thời gian (time partition/window).
- Tenant hoặc vùng địa lý.
- Kích thước batch hoặc số lượng phần tử.
- Shard do hệ thống lưu trữ xác định.

Một phép tính partition-correct cần xác định cách dữ liệu được gán vào partition, cách xử lý record ở ranh giới và cách kết hợp kết quả cục bộ.

### 11.1. Partitioning không chỉ là tối ưu hiệu năng

Nếu stateful operator giữ state theo partition key, thay đổi partition key hoặc số partition có thể làm state được định tuyến sang worker khác. Cần migration/checkpoint và quy tắc chuyển state, không chỉ đổi số worker.

### 11.2. Logical partition và physical shard

Logical partition là cách đặc tả chia miền dữ liệu. Physical shard là cách engine lưu hoặc đặt dữ liệu. Một logical partition có thể trải trên nhiều shard, và physical layout có thể thay đổi mà semantics query vẫn giữ nguyên.

## 12. Partition invariance: đổi cách chia không đổi kết quả

Với phép tính có thể phân rã, kết quả toàn cục có thể được tạo bằng cách tính partial result trên từng partition rồi merge.

Ví dụ tổng:

\[
\operatorname{sum}(A \cup B) = \operatorname{sum}(A) + \operatorname{sum}(B)
\]

Điều này dựa trên giả định A và B tạo thành một phân hoạch đúng: không mất phần tử và không đếm trùng.

Partition invariance yêu cầu kết quả không phụ thuộc cách phân chia hợp lệ, trong phạm vi semantics đã cam kết. Nó không có nghĩa mọi thuật toán đều có thể chia tùy ý.

### 12.1. Phép toán có thể kết hợp (associative)

Phép kết hợp cho phép nhóm partial result theo nhiều cách:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Sum trên số nguyên không overflow, min, max và count là ví dụ phổ biến. Nếu phép merge không associative, đổi cây reduction có thể đổi kết quả.

### 12.2. Phép toán giao hoán (commutative)

Nếu thứ tự partition hoặc thứ tự merge thay đổi, phép toán giao hoán giúp kết quả không phụ thuộc thứ tự:

\[
a \oplus b = b \oplus a
\]

Không phải mọi phép associative đều commutative. Nối chuỗi có associative nhưng không commutative; do đó cần giữ thứ tự khi merge.

### 12.3. Kết quả có thứ tự cần merge có nhận biết thứ tự

Nếu đặc tả yêu cầu sort, mỗi partition có thể tạo sorted run rồi merge theo comparator toàn cục. Nối kết quả partition theo thứ tự hoàn thành là sai. Phải giữ key, tie-breaker và ordering contract.

## 13. Chọn partition key và tính ổn định

Partition key quyết định record đi đâu. Một key tốt thường:

- Ổn định giữa các lần chạy và phiên bản.
- Có phân bố đủ đều cho workload dự kiến.
- Giữ các record cần phối hợp gần nhau khi có lợi.
- Không làm lộ thông tin nhạy cảm qua partition naming hoặc routing.
- Có semantics rõ khi key null hoặc thiếu.

### 13.1. Hash partitioning

Hash partitioning dùng hash của key để chọn partition. Test cần xác minh cùng key luôn được định tuyến nhất quán trong cùng hash version/configuration. Nếu hash algorithm hoặc số partition thay đổi, record có thể chuyển shard; hệ thống cần migration hoặc dual-read/write strategy.

### 13.2. Range partitioning

Range partitioning chia theo khoảng. Cần kiểm thử biên dưới/biên trên, inclusivity, timezone nếu key là thời gian và khoảng trống/chồng lấn giữa partition. Một record ở đúng boundary phải được gán chính xác một lần.

### 13.3. Composite key

Partition theo `(tenantId, customerId)` có thể tránh trộn tenant và giữ dữ liệu khách hàng cùng nơi. Cần xác định canonical encoding và thứ tự field; nối chuỗi tùy tiện có thể tạo collision như `("ab", "c")` và `("a", "bc")`.

## 14. Boundary, null, empty và duplicate khi chia dữ liệu

Nhiều lỗi partition xuất hiện ở những trường hợp biên:

- Tập input rỗng.
- Partition rỗng hoặc chỉ có một phần tử.
- Key null hoặc thiếu.
- Giá trị đúng tại biên range.
- Duplicate key hoặc duplicate event.
- Record đến muộn sau khi window/partition đã đóng.
- Một partition có dữ liệu nhưng partition khác mất kết nối.
- Partition ID thay đổi sau scale-out.

Test phải xác minh mỗi record được gán đúng số lần theo semantics: exactly one cho partition độc quyền, hoặc có duplicate có chủ đích nếu replication được khai báo.

### 14.1. Empty partition và identity element

Phép reduce cần identity element phù hợp. Sum có identity 0; product có identity 1; concatenation có empty sequence. Nếu operator không có identity, API phải xử lý empty input riêng thay vì tự tạo giá trị giả.

### 14.2. Duplicate input

Nếu nguồn có at-least-once delivery, cùng event có thể xuất hiện nhiều lần. Partitioning đúng không tự khử duplicate. Cần event ID, deduplication state hoặc operation idempotent tùy yêu cầu nghiệp vụ.

## 15. Partial aggregation và cách merge kết quả

Một số phép tổng hợp có thể tính cục bộ rồi kết hợp:

| Kết quả | Partial state | Cách merge |
|---|---|---|
| Count | Số lượng cục bộ | Cộng các count |
| Sum | Tổng cục bộ | Cộng các sum |
| Min/Max | Giá trị nhỏ/lớn nhất cục bộ | Lấy min/max toàn cục |
| Average | Cặp `(sum, count)` | Cộng sum và count rồi chia |
| Distinct count chính xác | Tập giá trị hoặc cấu trúc dedup | Hợp nhất và khử trùng lặp |
| Median chính xác | Thông tin thứ tự/phân bố đầy đủ hoặc thuật toán phù hợp | Không thể chỉ lấy median của các median |

### 15.1. Average không thể merge bằng cách lấy trung bình các average

Nếu partition A có 2 giá trị trung bình 10 và partition B có 100 giá trị trung bình 20, trung bình toàn cục không phải `(10 + 20) / 2`. Phải merge `(sum, count)` để tính weighted average.

### 15.2. Distinct và median cần state đặc biệt

Đếm distinct cục bộ rồi cộng có thể đếm một key nhiều lần nếu key xuất hiện ở nhiều partition. Median cục bộ không đủ để suy ra median toàn cục. Cần global shuffle, mergeable sketch với sai số được công bố hoặc thuật toán exact phù hợp.

### 15.3. Floating-point và reduction order

Phép cộng floating-point không associative chính xác. Chia partition khác hoặc đổi thứ tự merge có thể tạo sai khác ở bit thấp. Nếu contract chấp nhận tolerance, test dùng sai số tuyệt đối/tương đối phù hợp. Nếu cần kết quả exact/reproducible, dùng decimal/fixed-point hoặc reduction order xác định.

## 16. Kiểm tra partition invariance bằng nhiều cách chia

Một chiến lược mạnh là chạy cùng input qua nhiều partition layout:

1. Chạy một partition làm baseline.
2. Chia đều thành 2, 3, 7 hoặc số partition ngẫu nhiên.
3. Đảo thứ tự partition và thứ tự merge.
4. Tạo partition rỗng và partition rất lệch.
5. So sánh output theo semantics: exact equality, multiset equality hoặc tolerance.
6. Lặp với duplicate, null và boundary values.

Nếu phép tính được công bố partition-invariant, các cách chia hợp lệ phải cho kết quả tương đương. Nếu không, test cần xác minh engine từ chối cách chia không được hỗ trợ hoặc yêu cầu ordering/state key cụ thể.

### 16.1. Metamorphic relation cho partitioning

Một metamorphic test có thể lấy input X, tạo các partition khác nhau `P1(X)`, `P2(X)` rồi kiểm tra:

```text
merge(map(localAggregate, P1(X)))
    == merge(map(localAggregate, P2(X)))
```

Quan hệ này chỉ hợp lệ nếu local aggregate và merge được thiết kế cho phép phân rã đó.

### 16.2. Test coverage cho partition boundary

Với range partition, tạo dữ liệu ngay trước, đúng tại và ngay sau mỗi boundary. Với hash partition, kiểm tra nhiều key, collision và thay đổi hash version. Với time partition, kiểm tra timezone, daylight saving nếu áp dụng, timestamp thiếu và event late.

## 17. Java Stream và Spliterator: kiểm tra cách chia nguồn

Java Stream có thể chạy tuần tự hoặc song song. Parallel stream thường chia source thông qua `Spliterator.trySplit()`; cách chia phụ thuộc source và characteristics.

Một source có `SIZED`/`SUBSIZED` và khả năng split cân bằng có thể giúp parallel processing hiệu quả hơn. Một source khó chia hoặc có thứ tự phụ thuộc có thể không song song hóa tốt.

Ví dụ phép reduce:

```java
long total = values.parallelStream()
    .mapToLong(Integer::longValue)
    .sum();
```

Với miền giá trị không overflow, tổng có thể không phụ thuộc cách chia. Nhưng phép reduce tùy biến phải dùng identity và accumulator/combiner có semantics associative phù hợp.

### 17.1. Không sửa shared mutable state trong parallel pipeline

Đoạn sau không an toàn:

```java
List<Integer> output = new ArrayList<>();
values.parallelStream().forEach(output::add);
```

Nhiều worker có thể gọi `add` đồng thời trên `ArrayList`. Dùng collector phù hợp hoặc cấu trúc concurrent được thiết kế đúng. Collector cũng cần khai báo characteristics chính xác.

### 17.2. Ordered và unordered stream

Một số operation giữ encounter order; một số có thể bỏ yêu cầu order bằng `unordered()` để tăng khả năng tối ưu. Nếu output contract yêu cầu thứ tự, test phải so sánh ordered equality. Nếu chỉ yêu cầu multiset, không nên assert thứ tự tình cờ của parallel execution.

## 18. Stateful stream và repartitioning

Các operator như window, session, deduplication, join stream-stream và running aggregate giữ state theo key hoặc thời gian. Repartitioning có thể chuyển key sang worker khác.

Để stateful operator đúng khi scale hoặc restart, cần:

- Stable key serialization và partition mapping.
- Checkpoint state cùng offset/source position.
- Quy tắc restore và migration state khi số partition thay đổi.
- Watermark/event-time contract cho late event.
- Deduplication horizon và retention policy.
- Coordination khi key chuyển từ worker cũ sang worker mới.

Nếu cùng key đồng thời được xử lý trên hai worker trong lúc rebalance, có thể tạo duplicate update hoặc mất state nếu handoff không nguyên tử.

## 19. Data skew, hot key và straggler

Partition correctness và partition balance là hai vấn đề khác nhau. Một phép tính có thể đúng nhưng rất chậm vì một partition chứa phần lớn dữ liệu.

Ví dụ 90% đơn hàng thuộc một tenant. Hash partition theo tenant có thể dồn phần lớn workload vào một worker.

### 19.1. Phát hiện skew

Đo:

- Số record/byte mỗi partition.
- Thời gian xử lý mỗi partition.
- Queue depth và spill.
- CPU/memory theo worker.
- Số key phổ biến nhất.
- Thời gian chờ worker chậm nhất (*straggler*).

### 19.2. Salting và hai giai đoạn aggregation

Có thể thêm salt vào key để chia hot key thành nhiều nhóm con, tính partial result rồi merge lại theo key gốc. Cách này chỉ phù hợp với phép aggregate có thể kết hợp và cần xử lý chính xác bước merge cuối.

### 19.3. Không đánh đổi semantics để cân bằng

Không được tùy tiện tách một key có state tuần tự hoặc side effect phụ thuộc thứ tự nếu engine không có protocol merge/ordering. Cân bằng workload phải giữ đúng semantics của từng key.

## 20. Exactly-once, at-least-once và idempotence

Các thuật ngữ delivery không đồng nghĩa với idempotence.

- **At-most-once:** message có thể bị mất nhưng không được giao lại theo semantics đã chọn.
- **At-least-once:** message có thể được giao nhiều lần; consumer cần deduplicate hoặc idempotent effect.
- **Exactly-once processing/effect:** một số hệ thống cung cấp bảo đảm trong một transaction/state boundary cụ thể; phạm vi bảo đảm phải được đọc kỹ.

Exactly-once end-to-end qua nhiều hệ thống ngoài transaction chung thường cần protocol bổ sung như transactional outbox/inbox, idempotency key hoặc sink hỗ trợ commit phối hợp. Một flag cấu hình “exactly once” không tự làm email, payment gateway và database cùng commit nguyên tử.

### 20.1. Test duplicate delivery

Phát cùng event ID nhiều lần, kể cả song song và sau restart. Xác minh business effect chỉ xảy ra một lần theo contract, trong khi offset/ack/checkpoint vẫn tiến triển đúng.

### 20.2. Test crash giữa effect và acknowledgement

Mô phỏng worker commit effect rồi crash trước khi ack. Khi broker giao lại message, consumer phải nhận ra event đã được xử lý hoặc sink phải cung cấp idempotent write.

## 21. Property-based testing cho idempotence và partitioning

Property-based testing sinh nhiều input để kiểm tra invariant thay vì chỉ dùng vài ví dụ cố định.

### 21.1. Idempotence property

Với command (c) và state (s):

\[
apply(c, apply(c, s)) = apply(c, s)
\]

Generator nên tạo state đa dạng: resource đã có/chưa có, field null, version cũ/mới, duplicate event và payload biên.

### 21.2. Partition property

Sinh input X, sinh nhiều cách chia hợp lệ thành partitions, chạy local computation và merge, rồi so sánh với reference implementation trên toàn X.

### 21.3. Convergence property

Sinh desired state D và observed state O. Lặp reconcile trong model môi trường ổn định, áp dụng action và kiểm tra cuối cùng đạt fixed point trong giới hạn. Sau đó chạy thêm vòng để xác minh no-op.

### 21.4. Shrinking và tái hiện lỗi

Khi property fail, framework có thể rút input về ví dụ nhỏ nhất. Lưu seed và minimized case để biến lỗi thành regression test cố định.

## 22. Model-based và stateful testing

Reconciler hoặc message consumer có thể được kiểm thử bằng state machine model:

```mermaid
stateDiagram-v2
    [*] --> Drifted
    Drifted --> Reconciling: reconcile
    Reconciling --> PartiallyApplied: transient failure
    PartiallyApplied --> Reconciling: retry
    Reconciling --> Converged: desired state reached
    Converged --> Drifted: external mutation
    Converged --> Converged: no-op reconcile
```

Test generator tạo chuỗi hành động: update desired state, mutate observed state, timeout API, duplicate event, restart worker, replay checkpoint và reconcile. Sau mỗi hành động, kiểm tra invariant như không có resource trùng ID, không vượt quota và eventually converges khi lỗi tạm thời dừng.

### 22.1. Concurrent state machine

Chạy hai reconciler hoặc hai consumer cùng xử lý một key. Xác minh optimistic locking, lease hoặc compare-and-set ngăn ghi đè không hợp lệ. Nếu contract cho phép last-writer-wins, test cần xác minh quy tắc đó và không giả định thứ tự hoàn thành.

### 22.2. Linearizability và eventual consistency

Một API có thể yêu cầu mỗi operation có điểm tuyến tính hóa, hoặc chỉ yêu cầu eventual convergence. Test phải chọn đúng mức consistency. Không dùng assert ngay lập tức cho một hệ thống được thiết kế eventual consistent; cũng không dùng eventual polling để che lỗi vi phạm linearizability.

## 23. Failure injection và chaos testing

Các thuộc tính này chỉ thực sự được kiểm chứng khi có lỗi ở những thời điểm khó:

- Crash trước khi ghi state.
- Crash sau commit nhưng trước response/ack.
- Network timeout với kết quả commit không rõ.
- Worker mất kết nối giữa partition.
- Retry đồng thời cùng idempotency key.
- Rebalance khi stateful operator đang xử lý.
- Một partition chậm hoặc mất dữ liệu tạm thời.
- Reconciler bị restart liên tục.
- Desired state đổi giữa hai vòng reconcile.
- Cleanup/compensation thất bại.

Failure injection nên có seed, giới hạn phạm vi và cleanup test environment. Chaos test trên môi trường thật cần có blast radius rõ và cơ chế dừng.

## 24. Đo lường convergence và chất lượng partition

Một test suite có thể pass correctness nhưng hệ thống vẫn hội tụ quá chậm hoặc partition quá lệch.

Metric nên theo dõi:

- Số vòng reconcile đến fixed point.
- Thời gian từ desired state update tới convergence.
- Số lần retry và lỗi transient/permanent.
- Số action lặp lại không tạo thay đổi.
- Số duplicate event bị deduplicate.
- Độ lệch record/byte giữa partition lớn nhất và trung bình.
- Thời gian worker nhanh nhất/chậm nhất.
- Shuffle bytes, spill và state size.
- Số key hot và queue lag.
- Checkpoint/restore duration và state migration failures.

### 24.1. Đặt ngưỡng theo workload

Ngưỡng convergence time hoặc partition skew cần dựa trên SLA và phân bố dữ liệu thực tế. Một partition lớn hơn trung bình 2 lần có thể bình thường ở workload này nhưng nguy hiểm ở workload khác.

### 24.2. Correctness và performance là hai cổng khác nhau

Không được coi test hiệu năng nhanh là bằng chứng partition correctness. Ngược lại, kết quả đúng nhưng một worker bị hot key làm chậm vô hạn vẫn là lỗi vận hành. Báo cáo cần thể hiện riêng hai nhóm.

## 25. Ma trận kiểm thử theo loại hệ thống khai báo

| Hệ thống | Idempotence | Convergence | Partition correctness |
|---|---|---|---|
| SQL/data pipeline | Upsert, retry transaction, dedup event | Incremental materialization cập nhật tới state đúng | Partial aggregate, shuffle, range/hash partition |
| Java Stream | Mapper/reducer thuần, không lặp side effect | Pipeline xử lý hữu hạn hoàn tất; stateful process có checkpoint | Parallel split/merge, ordering, associative combiner |
| Logic/rule engine | Rule firing không tạo fact trùng ngoài ý muốn | Forward/backward chaining đạt closure hoặc fixed point | Chia fact/rule theo dependency, merge fact và conflict |
| Constraint solver | Lặp solve với cùng model không làm hỏng model | Solver tìm nghiệm hoặc trạng thái UNSAT/UNKNOWN theo giới hạn | Chia search space và hợp nhất nghiệm/bound đúng |
| Desired-state controller | Apply/ensure lặp không tạo resource hoặc effect trùng | Reconcile khắc phục drift và đạt desired state | Chia resource/key nhưng giữ dependency và ownership |

Mỗi loại engine có semantics riêng. Không nên áp dụng một test “gọi hai lần” cho mọi hệ thống mà không xác định state, effect, partition contract và điều kiện hội tụ.

## 26. Checklist thiết kế và kiểm thử

1. Trạng thái nào được cam kết idempotent: resource state, database state hay cả event/effect?
2. Input/context nào phải giữ cố định khi kiểm tra idempotence?
3. Retry có thể xảy ra sau commit nhưng trước response/ack không?
4. Có idempotency key ổn định và payload conflict policy không?
5. Deduplication record có cùng transaction/effect boundary và retention đủ dài không?
6. Reconciler có fixed point rõ và desired state ổn định không?
7. Điều kiện môi trường nào cần để hội tụ: dependency, quyền, scheduler và actor khác?
8. Sau khi hội tụ, reconcile thêm có trở thành no-op không?
9. Drift có được phát hiện và sửa lại theo ownership policy không?
10. Partition key có ổn định và phân bố hợp lý không?
11. Mỗi record được gán đúng số lần; boundary, null và empty partition được xử lý ra sao?
12. Local aggregate và merge có associative/commutative/identity phù hợp không?
13. Average, distinct, median, ordering và floating-point có được merge đúng không?
14. Repartitioning có cần state migration/checkpoint không?
15. Hot key và straggler có metric, mitigation và giới hạn không?
16. Duplicate delivery và crash giữa effect/ack đã được test chưa?
17. Có property-based, metamorphic và model-based tests không?
18. Có failure injection cho timeout, retry, restart và concurrent execution không?
19. Đã phân biệt exactly-once trong một boundary với end-to-end side effect chưa?
20. Correctness, convergence latency và partition balance có báo cáo riêng không?

Kiểm tra tính lũy đẳng, hội tụ và các cách chia dữ liệu giúp xác nhận một đặc tả khai báo vẫn đúng khi được áp dụng lặp, chạy lại sau lỗi hoặc phân tán qua nhiều worker. Idempotence bảo vệ state trước retry; convergence bảo đảm reconciler tiến tới fixed point thỏa desired state; partition correctness bảo đảm local computation và merge giữ semantics khi thay đổi cách chia. Cần kiểm tra riêng side effect, duplicate delivery, consistency, boundary, ordering và phép tổng hợp không associative. Kết hợp property-based testing, model-based testing, failure injection và metric vận hành sẽ phát hiện được cả lỗi logic lẫn tình trạng hệ thống không thể ổn định trong workload thực tế.
