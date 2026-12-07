# Giới hạn luồng đang xử lý giữa các tiến trình

Trong **dataflow programming**, một công việc có thể đi qua nhiều operator, queue, worker và dịch vụ chạy trên các tiến trình hoặc máy khác nhau. Khi hệ thống tăng số process để xử lý song song, mỗi process thường có giới hạn concurrency riêng. Nhưng cộng các giới hạn cục bộ lại có thể tạo ra tổng số công việc đang xử lý lớn hơn khả năng chịu tải của database, API hoặc tài nguyên dùng chung.

Ví dụ, mỗi process cho phép tối đa 50 request đang chạy. Khi triển khai 10 process, hệ thống có thể phát ra tới 500 request đồng thời. Nếu database chỉ chịu được 120 transaction đang hoạt động, việc mỗi process đều tuân thủ giới hạn cục bộ vẫn có thể làm database quá tải.

**Giới hạn luồng đang xử lý (in-flight limit)** kiểm soát số công việc đã được nhận nhưng chưa đi đến trạng thái kết thúc theo hợp đồng. Trong môi trường phân tán, giới hạn này phải được phối hợp giữa các process hoặc được chia ngân sách sao cho tổng toàn hệ thống không vượt mục tiêu.

Bài này phân biệt số công việc đang chạy với số công việc chưa hoàn tất, giải thích giới hạn cục bộ và toàn cục, quota, permit, lease, broker prefetch, acknowledgement, backpressure, retry và phục hồi khi process chết. Ví dụ Java minh họa một bộ cấp permit dùng chung; trong triển khai thật, bộ cấp này phải được thay bằng cơ chế atomic có phạm vi toàn cụm.

## 1. In-flight work là gì?

Một công việc được xem là **in-flight** khi hệ thống đã nhận trách nhiệm xử lý nó nhưng chưa xác nhận hoàn tất hoặc kết thúc theo một trạng thái terminal đã định nghĩa.

```mermaid
stateDiagram-v2
    [*] --> Offered
    Offered --> Admitted: reserve capacity
    Offered --> Rejected: no capacity
    Admitted --> Queued
    Queued --> Running
    Running --> AwaitingCommit
    AwaitingCommit --> Completed: commit and acknowledge
    Running --> RetryPending: retryable failure
    RetryPending --> Queued
    Running --> Failed: terminal failure
    Queued --> Cancelled
    Completed --> [*]
    Rejected --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Trong nhiều hệ thống, công việc vẫn được tính là in-flight khi:

- Đã được nhận và đang nằm trong queue.
- Đang chạy trên worker.
- Đang chờ kết quả từ API hoặc database.
- Đã thực hiện xử lý nhưng chưa commit output hoặc chưa ACK message.
- Đang chờ retry theo chính sách mà hệ thống vẫn giữ trách nhiệm xử lý.

Phạm vi chính xác phụ thuộc mục tiêu của giới hạn. Nếu muốn bảo vệ CPU, chỉ đếm tác vụ đang thực thi CPU có thể đủ. Nếu muốn bảo vệ database, cần đếm request đang dùng connection hoặc đang chờ kết quả database. Nếu muốn giới hạn tổng backlog được hệ thống nhận trách nhiệm, phải tính cả queued và retry-pending work.

### 1.1. Hai loại giới hạn thường bị nhầm

| Giới hạn | Đếm những gì? | Mục tiêu |
| --- | --- | --- |
| Active concurrency | Tác vụ đang thực thi hoặc đang giữ tài nguyên cụ thể | Bảo vệ CPU, connection pool, API |
| Outstanding/in-flight budget | Tất cả công việc đã nhận nhưng chưa kết thúc, gồm cả queued nếu thuộc scope | Giới hạn tổng backlog và trách nhiệm xử lý |

Ví dụ, một process có 8 worker và queue 100 phần tử:

- Active concurrency tối đa có thể là 8.
- Outstanding work tối đa có thể là 108 nếu cả queue và worker đều đã nhận việc.

Nếu chỉ đếm 8 worker, queue có thể phình lớn ngoài ý muốn. Nếu chỉ đếm 108 outstanding, một dependency vẫn có thể bị 8 request đồng thời trên mỗi process và quá tải khi có nhiều process. Nhiều hệ thống cần cả hai giới hạn.

## 2. Vì sao giới hạn cục bộ không đủ?

Giả sử mỗi process có local semaphore giới hạn 40 tác vụ. Khi chạy 6 process:

\[
L_{\text{cluster}} \leq 6 \times 40 = 240
\]

Nếu autoscaler tăng lên 12 process, tổng giới hạn tăng thành 480 mà không cần thay đổi cấu hình trong từng process.

| Số process | Local limit/process | Tổng in-flight tối đa |
| ---: | ---: | ---: |
| 1 | 40 | 40 |
| 3 | 40 | 120 |
| 6 | 40 | 240 |
| 12 | 40 | 480 |

Local semaphore vẫn hữu ích để tránh một process tự tạo quá nhiều thread hoặc request. Nhưng nó chỉ bảo đảm giới hạn trong process đó. Muốn bảo vệ một tài nguyên dùng chung, phải tính tổng tải từ mọi process, kể cả những process ở nhiều máy hoặc nhiều vùng triển khai.

### 2.1. Tài nguyên nào cần giới hạn toàn cục?

- Số transaction đồng thời đến một database.
- Số request đang chờ hoặc đang gọi một API có quota.
- Số tác vụ GPU đang sử dụng accelerator dùng chung.
- Số job đang chạy trên một cluster worker pool.
- Số file đang mở hoặc tác vụ đang giữ một loại tài nguyên giới hạn.
- Số workflow đang chiếm capacity của một dịch vụ nghiệp vụ.

Không nhất thiết mọi stage đều dùng chung một giới hạn. Một pipeline có thể cần quota riêng cho database, API enrichment và GPU inference vì mỗi dependency có năng lực khác nhau.

## 3. Định nghĩa phạm vi và đơn vị của budget

Trước khi triển khai, cần trả lời:

1. Toàn bộ cluster hay một service?
2. Một dependency cụ thể hay toàn pipeline?
3. Một tenant, một customer hay mọi tenant?
4. Một loại task hay mọi loại task?
5. Tác vụ đang chạy hay cả queued/retry-pending work?
6. Một lần attempt hay một logical job qua tất cả retry?

### 3.1. Đếm request hay đếm chi phí?

Đếm số request là cách đơn giản, nhưng các request có thể có chi phí rất khác nhau. Một request đọc cache mất 2 ms; một request tạo báo cáo lớn có thể giữ database connection trong 10 giây.

Có thể dùng **weighted permit**:

\[
\text{budget consumed}=\sum_{i=1}^{n}w_i
\]

Trong đó \(w_i\) là trọng số tài nguyên ước lượng của công việc i.

Ví dụ:

| Loại task | Trọng số permit |
| --- | ---: |
| Đọc metadata nhỏ | 1 |
| Truy vấn tổng hợp vừa | 3 |
| Xuất báo cáo lớn | 8 |

Nếu budget là 100 đơn vị, hệ thống có thể nhận nhiều task nhỏ hơn hoặc ít task nặng hơn. Trọng số cần được hiệu chỉnh bằng đo đạc; nếu ước lượng sai, weighted limit có thể không phản ánh đúng tài nguyên thực tế.

### 3.2. Giới hạn theo nhiều chiều

Một process có thể đồng thời chịu:

- Global in-flight budget cho toàn service.
- Per-dependency concurrency cho database/API.
- Per-tenant quota để bảo đảm fairness.
- Local worker limit để kiểm soát thread và memory.
- Rate limit để kiểm soát số lần gọi trong một đơn vị thời gian.

Các giới hạn này bổ sung cho nhau. Rate limit kiểm soát tốc độ theo thời gian; concurrency limit kiểm soát số việc đang tồn tại cùng lúc. Một hệ thống có thể có concurrency thấp nhưng throughput cao nếu mỗi tác vụ rất ngắn, hoặc concurrency cao nhưng throughput thấp nếu tác vụ bị block lâu.

## 4. Các cách phối hợp giới hạn giữa process

| Cách | Cơ chế | Đặc điểm |
| --- | --- | --- |
| Static quota | Chia trước budget cho từng process/partition | Đơn giản, không cần coordinator mỗi lần |
| Central admission | Một dịch vụ hoặc storage cấp permit chung | Tổng budget được kiểm soát tập trung |
| Lease-based permits | Cấp permit có thời hạn cho owner | Có thể thu hồi sau khi process chết |
| Broker credits/prefetch | Broker chỉ giao một lượng message chưa ACK nhất định | Tự nhiên với message-driven pipeline |

Không có cách nào phù hợp cho mọi kiến trúc. Static quota giảm phụ thuộc coordinator nhưng khó tận dụng capacity dư; central admission linh hoạt nhưng thêm dependency; lease giúp phục hồi nhưng phải xử lý worker cũ tiếp tục chạy sau khi lease hết hạn; broker prefetch chỉ giới hạn message trong phạm vi broker/consumer group theo cấu hình.

## 5. Static quota: chia ngân sách trước

Giả sử global budget là 120 và có 4 process. Có thể cấp mỗi process 30 permit:

\[
Q_1+Q_2+Q_3+Q_4=120
\]

Ưu điểm:

- Không cần gọi coordinator cho mỗi task.
- Mỗi process có thể admission cục bộ nhanh.
- Tổng quota không vượt global budget nếu không cấp trùng hoặc tự tăng quota.
- Hữu ích khi số worker/partition ổn định.

Đánh đổi:

- Process nhàn rỗi có thể giữ quota chưa dùng trong khi process khác đã hết quota.
- Scale out cần phân phối lại quota.
- Process restart cần khôi phục hoặc cấp lại quota an toàn.
- Worker chết nhưng quota chưa được thu hồi sẽ làm capacity bị bỏ phí.

### Ví dụ quota không đều

Nếu 3 process có năng lực khác nhau, có thể chia 60, 40 và 20 permit. Tổng vẫn bằng 120. Tuy nhiên, quota nên dựa trên năng lực thực và mức độ công bằng; không nên chia theo số process một cách máy móc.

Static quota phù hợp khi muốn một upper bound chắc chắn, chấp nhận có thể sử dụng không hết tổng capacity. Nếu tải phân bố thay đổi liên tục, lease hoặc central admission có thể tận dụng budget linh hoạt hơn.

## 6. Central admission: cấp permit từ một nguồn chung

Trong central admission, mỗi process phải xin permit từ một coordinator hoặc storage dùng chung trước khi nhận/khởi chạy công việc.

```mermaid
flowchart TD
    P1["Process A"] --> C["Global admission coordinator"]
    P2["Process B"] --> C
    P3["Process C"] --> C
    C --> B["Shared budget"]
    C -->|"grant"| P1
    C -->|"grant"| P2
    C -->|"reject / wait"| P3
```

Coordinator thực hiện thao tác atomic:

```text
tryAcquire(resource, owner):
    atomically:
        if activePermits(resource) >= globalLimit(resource):
            return DENIED
        create permit with unique id
        return GRANTED(permitId)
```

Khi công việc kết thúc:

```text
release(resource, permitId):
    atomically:
        remove permit if it is still active
```

Tính atomic rất quan trọng. Nếu hai process cùng đọc active count là 99 khi limit là 100 rồi mỗi process tự tăng lên 100, tổng có thể thành 101. Kiểm tra và cập nhật phải là một thao tác nguyên tử trong phạm vi shared coordinator.

### 6.1. Coordinator có thể trở thành bottleneck

Nếu mọi event đều phải gọi coordinator, admission service có thể trở thành điểm nghẽn. Các cách giảm tải:

- Cấp permit theo lô cho process.
- Dùng lease có thời hạn để process dùng nhiều permit cục bộ.
- Cache quota cục bộ nhưng có tổng ngân sách đã cấp không vượt global limit.
- Phân vùng budget theo dependency hoặc tenant.
- Dùng primitive atomic sẵn có trong database/cache/broker nếu phù hợp.

Batch allocation giảm số lần gọi nhưng làm quota khó tái phân phối tức thời. Thiết kế cần cân bằng latency admission, độ chính xác của global bound và khả năng chịu lỗi.

## 7. Lease-based permits và fencing token

Một permit không có thời hạn có thể bị rò rỉ nếu process chết trước khi release. Lease giải quyết vấn đề này bằng cách gắn thời điểm hết hạn:

```text
Permit:
  id: permit-81
  owner: worker-3
  expiresAt: 10:05:30
  fencingToken: 918
```

Worker phải gia hạn lease trước khi hết hạn. Nếu worker chết hoặc mất kết nối, coordinator có thể thu hồi permit sau expiry và cấp cho process khác.

### 7.1. Lease không tự dừng worker cũ

Worker có thể bị pause lâu (GC pause, network partition, máy treo) rồi tiếp tục chạy sau khi lease đã hết hạn và permit được cấp cho worker mới. Khi đó cả worker cũ và worker mới có thể cùng thực hiện công việc.

**Fencing token** là số thế hệ tăng đơn điệu mỗi lần cấp quyền. Tài nguyên đích chỉ chấp nhận thao tác có token mới nhất:

```text
Worker A receives token 918
Lease expires
Worker B receives token 919

Sink accepts token 919
Sink rejects later writes carrying token 918
```

Fencing chỉ có tác dụng nếu sink hoặc resource được bảo vệ thực sự kiểm tra token. Nếu downstream bỏ qua token, worker cũ vẫn có thể ghi side effect.

### 7.2. Lease và idempotency giải quyết hai vấn đề khác nhau

- Lease giúp thu hồi capacity bị giữ bởi process không còn hoạt động.
- Fencing ngăn owner cũ ghi sau khi quyền đã chuyển.
- Idempotency ngăn cùng một logical operation tạo side effect trùng khi retry/replay.

Một hệ thống phân tán thường cần cả ba, tùy mức bảo đảm nghiệp vụ.

## 8. Broker prefetch và acknowledgement

Với message-driven pipeline, broker có thể giới hạn số message giao cho consumer nhưng chưa được ACK. Đây là một dạng giới hạn in-flight ở tầng broker.

```text
Consumer A: prefetch = 20
  delivered but unacked <= 20

Consumer B: prefetch = 20
  delivered but unacked <= 20
```

Nếu có 5 consumer, tổng unacked có thể lên đến 100 theo cấu hình này. Đây là giới hạn theo consumer, không nhất thiết là global cap của toàn cluster.

### 8.1. ACK khi nào?

ACK quá sớm:

- Broker coi message đã hoàn tất.
- Process crash sau ACK nhưng trước khi commit kết quả có thể làm mất công việc.

ACK quá muộn:

- Message tiếp tục chiếm prefetch slot.
- Consumer không nhận được message mới dù đã xử lý xong phần lớn công việc.
- Consumer crash có thể khiến message được redeliver.

Thông thường, ACK nên gắn với thời điểm kết quả đã được commit bền vững hoặc đạt trạng thái terminal được định nghĩa. Nếu output và ACK không thể nằm trong cùng transaction, cần idempotent sink, transactional integration hoặc cơ chế deduplication.

### 8.2. Kafka và giới hạn fetch không đồng nghĩa giới hạn toàn bộ in-flight

Các cấu hình như số record tối đa mỗi lần poll hoặc kích thước fetch kiểm soát lượng dữ liệu được lấy theo batch. Chúng không tự động giới hạn số tác vụ bất đồng bộ đang chạy sau khi record đã được poll.

Nếu consumer poll 500 record rồi gửi mỗi record vào executor, nhưng executor có queue không giới hạn, số công việc in-flight có thể tăng vượt dự định. Cần kết hợp:

- Giới hạn số record chưa hoàn tất.
- Pause/resume partition khi đạt ngưỡng.
- Chỉ commit offset sau khi các record tương ứng đã hoàn tất theo semantics.
- Quản lý thứ tự commit khi xử lý song song.

## 9. Backpressure giữa các process

Backpressure truyền tín hiệu từ nơi tiêu thụ chậm về upstream để giảm lượng công việc được gửi tiếp. Trong hệ phân tán, tín hiệu có thể là:

- Broker ngừng giao thêm message khi consumer đạt prefetch.
- Process không request thêm credit từ upstream.
- Admission coordinator từ chối hoặc yêu cầu chờ.
- Worker pool gửi trạng thái busy để gateway giảm tốc.
- Producer pause partition hoặc giảm batch size.

```mermaid
flowchart LR
    S["Producer"] --> P["Process A"]
    P --> Q["Bounded in-flight budget"]
    Q --> C["Process B / consumer"]
    C -. "capacity / credits" .-> Q
    Q -. "pause / backpressure" .-> S
```

Backpressure chỉ hoạt động xuyên pipeline nếu các ranh giới truyền được tín hiệu hoặc có cơ chế giới hạn tương đương. Nếu một process nhận dữ liệu rồi đưa vào unbounded queue, áp lực có thể bị giữ lại tại đó và không truyền về nguồn.

### 9.1. Credit-based flow control

Một cách triển khai là cấp credit cho upstream:

1. Consumer có capacity 20.
2. Consumer cấp 20 credit cho producer.
3. Mỗi message được gửi tiêu thụ một credit.
4. Khi xử lý và commit xong, consumer trả lại credit.
5. Producer chỉ gửi khi còn credit.

Credit giới hạn số message chưa hoàn tất. Nếu credit được cấp theo lô cho nhiều producer, tổng số credit đã phát phải được tính trong global budget để không vượt giới hạn.

### 9.2. Flow control ở tầng mạng và tầng ứng dụng

TCP flow control bảo vệ buffer nhận ở tầng kết nối; nó không hiểu một message đã được database commit hay một workflow đã hoàn tất. Application-level flow control cần gắn với trạng thái nghiệp vụ như admission, completion, ACK và retry.

Không nên coi TCP window là thay thế cho giới hạn in-flight của pipeline. Một socket có thể nhận dữ liệu nhanh vào buffer trong khi application phía sau không đủ khả năng xử lý.

## 10. Retry và thời điểm trả permit

Khi một tác vụ thất bại tạm thời, cần quyết định permit đại diện cho:

- Một **attempt** cụ thể.
- Một **logical job** qua tất cả retry.
- Một slot đang sử dụng dependency cụ thể.

Các semantics này dẫn đến thời điểm release khác nhau:

| Mô hình | Khi thất bại tạm thời | Khi release permit |
| --- | --- | --- |
| Permit cho active attempt | Kết thúc attempt rồi đưa retry vào queue có giới hạn | Khi attempt nhả tài nguyên |
| Permit cho logical in-flight job | Giữ slot khi job chờ retry | Khi job thành công hoặc terminal failure |
| Permit cho dependency | Nhả slot sau khi request dependency kết thúc | Sau mỗi lần gọi dependency |

Nếu release global outstanding permit ngay khi task thất bại rồi đẩy retry vào một queue không giới hạn, hệ thống có thể vượt ngân sách công việc chưa kết thúc. Nếu giữ permit trong suốt thời gian backoff, retry-pending work vẫn chiếm budget nhưng giảm khả năng nhận job mới.

Một thiết kế rõ ràng có thể dùng hai loại budget:

- Outstanding budget: giới hạn logical job đã nhận, kể cả retry-pending.
- Active attempt budget: giới hạn số lần thực thi đồng thời hoặc số request đang gọi dependency.

Retry cần exponential backoff, jitter, retry budget và idempotency key. Khi dependency quá tải, circuit breaker có thể ngăn việc tạo thêm attempt vô ích.

## 11. Process crash, permit leak và phục hồi

Nếu process chết khi đang giữ permit, coordinator cần biết permit có còn hiệu lực hay không.

### Không có lease

Permit có thể bị giữ vĩnh viễn nếu không có cleanup đáng tin cậy. Heartbeat có thể giúp phát hiện process chết, nhưng cần xử lý network partition và false positive.

### Có lease

Permit hết hạn sau một khoảng nếu owner không gia hạn. Coordinator có thể cấp lại capacity. Tuy nhiên, cần fencing để worker cũ không tiếp tục ghi sau khi mất quyền.

### Recovery của message

Nếu message chưa ACK, broker có thể redeliver sau consumer crash. Consumer mới phải:

- Kiểm tra idempotency key hoặc version.
- Khôi phục state/checkpoint đúng.
- Chỉ ACK sau khi output được commit.
- Không giả định message chỉ được giao một lần.

### Release idempotent

Release cùng một permit nhiều lần phải an toàn. Coordinator cần xác minh permit ID và owner/token, không giảm active count mù quáng mỗi lần nhận release. Nếu không, duplicate release có thể làm số permit khả dụng tăng sai và global limit bị vượt.

## 12. Fairness và quota theo tenant

Một global queue hoặc permit pool chung có thể bị một tenant chiếm hết. Khi đó tenant khác không nhận được capacity dù họ có SLA riêng.

| Cơ chế | Mục đích |
| --- | --- |
| Per-tenant quota | Giới hạn số permit mỗi tenant |
| Reserved capacity | Giữ một phần budget cho traffic quan trọng |
| Weighted fair scheduling | Chia capacity theo trọng số |
| Priority queue | Ưu tiên task quan trọng |
| Aging | Tăng ưu tiên của task chờ lâu để tránh starvation |
| Per-dependency budget | Ngăn một loại task chiếm hết capacity của dependency |

Ví dụ global budget 100:

```text
Tenant A: max 50
Tenant B: max 30
Tenant C: max 20
Global:   max 100
```

Nếu tenant A chỉ dùng 10 permit, phần 40 còn lại có được tenant khác dùng không? Cần chọn:

- **Hard quota:** quota là trần cố định; capacity dư có thể bị bỏ trống.
- **Soft quota:** tenant có thể mượn capacity dư, nhưng phải nhường khi tenant khác cần quota bảo đảm.

Soft quota sử dụng capacity tốt hơn nhưng cần preemption hoặc admission policy rõ ràng.

## 13. Autoscaling và global limit

Autoscaling tăng số process khi queue hoặc latency tăng. Nhưng nếu mỗi process tự có local limit cố định, tổng concurrency sẽ tăng theo số process. Điều đó có thể làm downstream bị quá tải hơn.

```text
4 processes x 25 local permits = 100
8 processes x 25 local permits = 200
16 processes x 25 local permits = 400
```

Nếu database chỉ chịu được 120 concurrent operations, scale out không được phép làm global database budget tăng lên 400.

Một cách thiết kế:

- Giữ global dependency budget cố định theo capacity downstream.
- Chia quota hoặc lease cho các process hiện tại.
- Khi scale out, cấp quota từ phần ngân sách còn lại hoặc tái phân phối quota.
- Khi scale in, thu hồi quota của process sắp dừng theo quy trình graceful shutdown.
- Chỉ tăng global budget khi có bằng chứng dependency có năng lực tăng tương ứng.

Autoscaling worker và scaling capacity của dependency là hai việc khác nhau.

## 14. Ví dụ Java: bộ cấp permit dùng chung giữa nhiều process

Ví dụ Java 17 dưới đây mô phỏng ba process dùng chung một coordinator. Coordinator giữ một global limit và cấp permit nguyên tử. Process chỉ được nhận công việc khi có permit; khi hoàn tất, permit được release.

Trong ví dụ, các process là các object trong cùng JVM để có thể chạy độc lập không cần dịch vụ ngoài. **Đây là mô hình minh họa semantics, không phải distributed coordinator thật.** Trong triển khai nhiều máy, lớp GlobalPermitCoordinator cần được thay bằng storage/service dùng chung có thao tác atomic và khả năng phục hồi.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

public class GlobalInFlightLimitDemo {
    record Permit(long id, String owner) {}

    static final class GlobalPermitCoordinator {
        private final int limit;
        private final AtomicLong nextId = new AtomicLong(1);
        private final Map<Long, Permit> active = new LinkedHashMap<>();

        GlobalPermitCoordinator(int limit) {
            if (limit <= 0) {
                throw new IllegalArgumentException(
                        "limit must be positive");
            }
            this.limit = limit;
        }

        synchronized Permit tryAcquire(String owner) {
            if (active.size() >= limit) {
                return null;
            }
            Permit permit = new Permit(nextId.getAndIncrement(), owner);
            active.put(permit.id(), permit);
            return permit;
        }

        synchronized boolean release(Permit permit) {
            Permit current = active.get(permit.id());
            if (current == null || !current.equals(permit)) {
                return false; // Unknown or already released.
            }
            active.remove(permit.id());
            return true;
        }

        synchronized int inFlight() {
            return active.size();
        }

        int limit() {
            return limit;
        }
    }

    static final class ProcessWorker {
        private final String processId;
        private final GlobalPermitCoordinator coordinator;

        ProcessWorker(
                String processId,
                GlobalPermitCoordinator coordinator) {
            this.processId = processId;
            this.coordinator = coordinator;
        }

        Permit admit(String taskId) {
            Permit permit = coordinator.tryAcquire(processId);
            if (permit == null) {
                System.out.println(processId + " rejected " + taskId
                        + " (global limit reached)");
                return null;
            }
            System.out.println(processId + " admitted " + taskId
                    + " permit=" + permit.id()
                    + " inFlight=" + coordinator.inFlight());
            return permit;
        }

        void complete(String taskId, Permit permit) {
            boolean released = coordinator.release(permit);
            System.out.println(processId + " completed " + taskId
                    + " released=" + released
                    + " inFlight=" + coordinator.inFlight());
        }
    }

    public static void main(String[] args) {
        GlobalPermitCoordinator coordinator =
                new GlobalPermitCoordinator(3);

        ProcessWorker processA =
                new ProcessWorker("process-A", coordinator);
        ProcessWorker processB =
                new ProcessWorker("process-B", coordinator);
        ProcessWorker processC =
                new ProcessWorker("process-C", coordinator);

        Permit a1 = processA.admit("task-1");
        Permit b1 = processB.admit("task-2");
        Permit c1 = processC.admit("task-3");

        processA.admit("task-4"); // Rejected: global budget is full.

        processB.complete("task-2", b1);
        Permit a2 = processA.admit("task-4"); // Capacity is available.

        processA.complete("task-1", a1);
        processC.complete("task-3", c1);
        processA.complete("task-4", a2);

        System.out.println("finalInFlight=" + coordinator.inFlight()
                + "/" + coordinator.limit());
    }
}
```

Lưu thành GlobalInFlightLimitDemo.java, biên dịch và chạy trên JDK 17+:

```text
javac GlobalInFlightLimitDemo.java
java GlobalInFlightLimitDemo
```

Kết quả:

```text
process-A admitted task-1 permit=1 inFlight=1
process-B admitted task-2 permit=2 inFlight=2
process-C admitted task-3 permit=3 inFlight=3
process-A rejected task-4 (global limit reached)
process-B completed task-2 released=true inFlight=2
process-A admitted task-4 permit=4 inFlight=3
process-A completed task-1 released=true inFlight=2
process-C completed task-3 released=true inFlight=1
process-A completed task-4 released=true inFlight=0
finalInFlight=0/3
```

### Phân tích ví dụ

- Ba ProcessWorker dùng cùng một coordinator nên tổng permit được kiểm soát chung.
- Phương thức tryAcquire kiểm tra capacity và thêm permit trong cùng một synchronized operation.
- Process không được nhận task-4 khi đã có ba permit đang hoạt động.
- Khi task-2 hoàn tất và release, process khác có thể nhận task mới.
- Phương thức release kiểm tra permit ID và owner record; release lặp không làm giảm count lần thứ hai.

Trong triển khai phân tán thật, synchronized chỉ đồng bộ các thread trong một JVM. Có thể thay bằng một thao tác atomic trong Redis Lua script, transaction/conditional update của database, coordinator chuyên dụng hoặc primitive tương đương. Cần bổ sung lease/expiry, fencing token, authentication của owner, durability và xử lý network timeout.

## 15. Mẫu protocol cho coordinator phân tán

Một API coordinator có thể cung cấp:

```text
Acquire(resource, owner, weight, leaseDuration)
  -> GRANTED(permitId, fencingToken, expiresAt)
  -> DENIED(retryAfter)

Renew(permitId, owner, fencingToken, leaseDuration)
  -> RENEWED(newExpiresAt)
  -> LOST

Release(permitId, owner, fencingToken)
  -> RELEASED
  -> ALREADY_RELEASED
  -> NOT_OWNER
```

Các quy tắc cần có:

1. Kiểm tra capacity và cấp permit phải atomic.
2. Permit ID duy nhất và gắn với resource/owner.
3. Release idempotent.
4. Lease expiry được xác định bằng clock của coordinator hoặc storage có thẩm quyền, tránh phụ thuộc clock từng worker.
5. Renew chỉ thành công nếu permit vẫn thuộc owner và fencing token còn hợp lệ.
6. Worker không được bắt đầu side effect nếu acquire chưa được xác nhận.
7. Khi timeout không rõ acquire đã thành công hay chưa, worker cần tra cứu bằng request ID/idempotency key thay vì tạo reservation mới vô điều kiện.

### Timeout khi acquire

Một request acquire có thể timeout vì response bị mất dù coordinator đã cấp permit. Nếu worker retry acquire như một request mới, có thể chiếm hai slot cho cùng một logical task. Cần một acquisition request ID ổn định để coordinator trả lại cùng kết quả khi nhận retry, hoặc cho phép query permit theo owner/request ID.

### Coordinator unavailable

Khi không liên hệ được coordinator, hệ thống phải chọn fail-open hay fail-closed:

- **Fail-closed:** không nhận thêm công việc nếu không chứng minh được còn capacity. Bảo vệ downstream tốt hơn nhưng giảm availability.
- **Fail-open:** tiếp tục nhận theo quota cục bộ. Tăng availability nhưng global limit không còn được bảo đảm.

Với dependency nhạy cảm như database có giới hạn connection, fail-closed thường an toàn hơn. Với tác vụ có thể trì hoãn trong durable queue, có thể nhận vào storage có giới hạn rồi chờ permit trước khi thực thi.

## 16. Graceful shutdown và chuyển giao permit

Khi process chuẩn bị dừng:

1. Ngừng nhận công việc mới.
2. Dừng xin permit mới hoặc trả lại quota chưa dùng.
3. Cho công việc đang chạy hoàn tất trong thời gian grace period.
4. Commit output và ACK message nếu hoàn tất.
5. Release permit đã dùng.
6. Nếu hết grace period, cancel theo policy và để lease/recovery xử lý phần chưa hoàn tất.

Không nên release permit của task vẫn đang thực thi chỉ vì process bắt đầu shutdown; điều đó có thể làm process khác nhận thêm việc trong khi task cũ vẫn giữ resource. Nếu force terminate, lease expiry và fencing phải ngăn worker cũ tiếp tục commit sau khi permit đã được cấp lại.

## 17. Quan sát giới hạn in-flight

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| global_in_flight | Tổng permit đang được giữ |
| global_limit | Ngân sách toàn cục |
| permits_available | Capacity còn có thể cấp |
| admission_granted_total | Số lần cấp permit |
| admission_denied_total | Số lần từ chối |
| permit_hold_duration | Thời gian giữ permit |
| lease_expired_total | Số permit hết hạn |
| lease_renew_failed_total | Số lần renew thất bại |
| duplicate_release_total | Số release lặp/không còn permit |
| in_flight_by_process | Phân bố permit giữa process |
| in_flight_by_tenant | Phân bố theo tenant |
| queue_wait_time | Thời gian chờ trước khi có permit |
| retry_pending | Số logical job đang chờ retry |
| downstream_active_requests | Số request thực tế đang dùng dependency |

Không nên chỉ quan sát global count. Cần so sánh nó với active request thực tế ở downstream, permit hold duration và số lease hết hạn. Nếu global count thấp nhưng database vẫn quá tải, có thể một số đường gọi không đi qua admission coordinator.

### Cảnh báo nên có

- Permit utilization gần 100% trong thời gian dài.
- Admission denied tăng đột biến.
- Permit giữ lâu bất thường.
- Lease hết hạn tăng hoặc renew thất bại.
- Một process/tenant chiếm phần lớn budget.
- Global in-flight thấp hơn nhiều so với downstream active requests.
- Retry-pending tăng trong khi active throughput giảm.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng local semaphore | Tổng cluster tăng theo số process | Shared budget hoặc static quotas có tổng được kiểm soát |
| Nhầm poll batch size với in-flight limit | Async task vẫn tích lũy sau poll | Theo dõi outstanding task đến khi commit/ACK |
| Release permit ngay khi enqueue | Queue không bị giới hạn bởi permit | Giữ outstanding permit đến terminal state |
| Không release khi lỗi | Permit leak, capacity giảm dần | finally, idempotent release và lease expiry |
| Release hai lần làm giảm counter | Capacity tăng sai và vượt global limit | Release theo permit ID/owner atomic |
| Lease hết hạn nhưng worker cũ vẫn ghi | Hai worker cùng side effect | Fencing token và idempotency |
| Retry queue không bounded | Logical backlog vượt ngân sách | Đếm retry-pending hoặc giới hạn retry queue riêng |
| ACK trước commit | Có thể mất công việc khi crash | ACK sau durable commit hoặc dùng transaction phù hợp |
| Autoscale làm tăng tổng local quota | Downstream quá tải khi scale out | Global dependency budget độc lập số process |
| Coordinator timeout rồi acquire lại mù quáng | Một task có thể giữ nhiều permit | Idempotent acquire request ID |
| Không có fairness | Một tenant chiếm hết permit | Per-tenant quota và weighted scheduling |
| Coi TCP flow control là đủ | Application backlog vẫn có thể phình | Application-level credits/admission |

## 19. Bài tập áp dụng

### Bài 1 — Tính giới hạn cluster

Một service có 8 process, mỗi process dùng local semaphore 25 permit. Tổng in-flight tối đa theo cấu hình đó là bao nhiêu?

**Gợi ý:** \(8\times25=200\). Nếu downstream chỉ chịu 100, cần giảm quota hoặc dùng global budget 100.

### Bài 2 — Chọn loại budget

Một task nằm trong retry queue 30 giây rồi mới chạy lại. Nếu yêu cầu giới hạn tổng logical job đã nhận, task có nên còn chiếm permit không?

**Gợi ý:** Có, nếu permit đại diện outstanding logical job. Nếu permit chỉ bảo vệ active attempt, cần một outstanding budget riêng để retry queue không tăng vô hạn.

### Bài 3 — Lease hết hạn

Worker A giữ lease nhưng bị pause. Lease hết hạn và worker B nhận permit mới. Worker A thức dậy và tiếp tục ghi database. Cần cơ chế gì?

**Gợi ý:** Fencing token được database/sink kiểm tra, cùng idempotency cho side effect. Chỉ có lease không tự dừng worker cũ.

### Bài 4 — Broker prefetch

Có 10 consumer, mỗi consumer prefetch 20 message. Giới hạn unacked tối đa theo cấu hình gần đúng là bao nhiêu?

**Gợi ý:** \(10\times20=200\), nếu mỗi consumer thực sự có quota riêng như mô hình giả định. Đây không tự động là giới hạn cho các tác vụ async đã được tách khỏi message delivery.

### Bài 5 — Coordinator unavailable

Coordinator cấp permit không truy cập được, nhưng process vẫn nhận task theo local quota. Có thể khẳng định global limit còn được giữ không?

**Gợi ý:** Không, trừ khi quota local đã được cấp trước và tổng các quota còn hiệu lực được bảo đảm không vượt global budget. Nếu không, fail-open làm mất global bound.

### Bài 6 — ACK và commit

Consumer ACK message rồi mới ghi kết quả xuống database. Nếu process crash giữa hai bước, điều gì xảy ra?

**Gợi ý:** Broker có thể không redeliver vì message đã ACK, trong khi kết quả chưa commit; công việc có thể mất. Nên commit trước ACK hoặc dùng transaction/idempotent protocol phù hợp.

## 20. Checklist thiết kế global in-flight limit

Trước khi triển khai, hãy xác định:

1. In-flight bắt đầu ở admission, enqueue hay lúc bắt đầu execution?
2. Kết thúc ở success, durable commit, ACK hay terminal failure?
3. Budget đếm logical job, attempt hay weighted resource unit?
4. Có cần giới hạn riêng cho outstanding work và active concurrency không?
5. Phạm vi là toàn cluster, dependency, tenant hay partition?
6. Dùng static quota, central coordinator, lease hay broker credits?
7. Acquire/release có atomic và idempotent không?
8. Timeout khi acquire được giải quyết bằng request ID thế nào?
9. Lease expiry, fencing và worker cũ được xử lý ra sao?
10. Retry-pending có chiếm budget không?
11. ACK có xảy ra sau durable commit không?
12. Autoscaling có làm tổng quota vượt capacity downstream không?
13. Coordinator unavailable thì fail-open hay fail-closed?
14. Metric nào phát hiện permit leak, unfairness và mismatch với downstream?

## 21. Tổng kết

**Giới hạn luồng đang xử lý giữa các tiến trình** kiểm soát số công việc đã được hệ thống nhận trách nhiệm nhưng chưa kết thúc. Local semaphore chỉ giới hạn trong một process; muốn bảo vệ tài nguyên dùng chung cần global budget, static quota có tổng được kiểm soát, central admission, lease hoặc broker credit.

Hãy phân biệt outstanding work với active concurrency, xác định rõ thời điểm acquire/release, và phối hợp permit với queue, retry, commit và ACK. Trong môi trường phân tán, atomic reservation, idempotent release, lease expiry, fencing token và idempotency giúp hệ thống phục hồi khi process chết hoặc mạng bị gián đoạn.

Một giới hạn in-flight hiệu quả phải giữ tổng tải trong capacity đã định, phản hồi quá tải rõ ràng, phân phối cơ hội công bằng và không để retry, autoscaling hoặc process failure vô tình làm vượt ngân sách toàn hệ thống.
