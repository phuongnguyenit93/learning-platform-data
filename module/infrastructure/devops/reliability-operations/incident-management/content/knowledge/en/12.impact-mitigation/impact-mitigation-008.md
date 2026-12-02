# Tạm dừng tác vụ nền hoặc nguồn tải không thiết yếu

Khi dịch vụ gặp sự cố, nhiều request quan trọng có thể bị chậm không phải do chính mã xử lý request đó mà vì **tác vụ nền (*background jobs*) và các nguồn tải thứ yếu đang tranh cùng tài nguyên**. Một job tạo báo cáo chạy truy vấn lớn có thể chiếm connection của database; worker lập chỉ mục có thể gây quá tải I/O; pipeline phân tích có thể làm cạn quota của API chung với đường thanh toán. Trong những trường hợp đó, **tạm dừng có kiểm soát phần việc chưa cấp thiết** có thể giải phóng năng lực và giữ cho luồng nghiệp vụ chính tiếp tục hoạt động.

Bài học thuộc chương **Giảm thiểu tác động** của module `DEVOPS_INCIDENT_MANAGEMENT`, gắn với quá trình phát hiện và phân cấp sự cố, điều phối *Incident Command*, điều tra, áp dụng biện pháp giảm thiểu, xác nhận khôi phục và truyền thông khẩn cấp. Các quyết định tạm dừng cũng phải được ghi vào nhật ký sự cố, bàn giao ca trực và sau đó được phân tích qua postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Điểm cốt lõi:** Tạm dừng tác vụ không đồng nghĩa hủy hay xóa công việc, và tác vụ chạy nền không đồng nghĩa với tác vụ *không thiết yếu*. Quyết định đúng phải bảo vệ tính toàn vẹn dữ liệu, nghĩa vụ nghiệp vụ và khả năng xử lý phần công việc còn tồn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện nguồn tải nền góp phần khuếch đại sự cố, đồng thời phân biệt tác vụ có thể hoãn với tác vụ bắt buộc phải tiếp tục.
2. Chọn đúng điểm tạm dừng: lịch kích hoạt, nguồn phát, nhận việc, consumer, worker concurrency hoặc một tenant/loại job.
3. Đánh giá rủi ro của việc dừng tác vụ đang chạy: checkpoint, ACK, lease, retry, thời hạn lưu giữ, backlog và dữ liệu đã ghi.
4. Xây dựng quyết định tạm dừng có giới hạn thời gian, người chịu trách nhiệm, tiêu chí dừng và kế hoạch khôi phục.
5. Xác minh tác động lên luồng chính và xử lý backlog an toàn trước khi tuyên bố dịch vụ được khôi phục.

## 1. Tác vụ nền tạo áp lực lên dịch vụ như thế nào?

*Background workload* là công việc không nhất thiết được thực hiện trong vòng đời đồng bộ của một request người dùng: scheduled jobs, queue consumers, batch processing, indexing, ETL, report generation, video transcoding, email delivery, data synchronization và nhiều loại worker khác.

Tách khỏi đường HTTP **không có nghĩa tách khỏi tài nguyên**. Tác vụ nền vẫn có thể dùng cùng:

- CPU, memory, network bandwidth và disk I/O.
- Connection pool, transaction lock, read replica hoặc writer database.
- Cache, search cluster, object storage và quota API nhà cung cấp ngoài.
- Queue broker, thread pool, giới hạn kết nối và tài nguyên autoscaling.
- Khóa phân tán, semaphore, scheduler và những bảng dữ liệu được người dùng truy cập trực tiếp.

### Ví dụ đường lan truyền

```mermaid
flowchart LR
    A["Scheduler chạy báo cáo lớn"] --> B["Report workers"]
    B --> C[("Database / connection pool chung")]
    D["Người dùng đặt hàng"] --> E["Checkout API"]
    E --> C
    C --> F["Connection bão hòa, lock chờ lâu"]
    F --> G["Checkout timeout / retry"]
    G --> E
    H["Tạm dừng báo cáo có kiểm soát"] -. "Giảm yêu cầu mới" .-> B
```

Trong tình huống trên, giải phóng tài nguyên dành cho checkout có thể nhanh hơn việc vội vàng thay đổi database. Tuy nhiên, **phải xác minh bằng metric, trace hoặc phân tích truy vấn** rằng report workers thật sự góp phần chiếm tài nguyên. Hai biểu đồ tăng đồng thời chưa đủ chứng minh quan hệ nhân quả.

### Nhìn quá tải bằng ba đường số liệu

| Nhóm | Câu hỏi cần hỏi | Ví dụ bằng chứng |
|---|---|---|
| **Nguồn công việc** | Công việc đến từ đâu, khi nào, tăng bao nhiêu? | Job được schedule, enqueue rate, report exports, batch window, retry rate |
| **Điểm nghẽn** | Chúng tranh tài nguyên gì với luồng chính? | DB connections, lock wait, disk I/O, CPU, queue saturation, quota bên thứ ba |
| **Tác động nghiệp vụ** | Người dùng thực sự bị ảnh hưởng thế nào? | Tỉ lệ checkout thành công, p95/p99, thời gian cập nhật dữ liệu, trạng thái thanh toán |

Không chọn biện pháp chỉ vì số lượng job đang chạy cao. Một job nhẹ có thể vô hại, trong khi vài truy vấn phức tạp có thể làm nghẽn database. Mục tiêu là **giảm áp lực ở đúng điểm nghẽn và bảo vệ kết quả người dùng**, không đơn thuần làm đồ thị số lượng worker giảm về 0.

## 2. Phân loại: tác vụ nào được phép tạm dừng?

Sự khác biệt quan trọng nhất là **độ khẩn cấp và tác dụng nghiệp vụ**, không phải công việc chạy đồng bộ hay bất đồng bộ.

| Loại công việc | Ví dụ | Có thể tạm dừng? | Điều phải xác minh |
|---|---|---|---|
| **Không thiết yếu, có thể tái tạo** | Làm mới gợi ý, tổng hợp dashboard thử nghiệm, tạo thumbnail phụ | Thường có thể, nếu đã thiết kế chế độ OFF | Dữ liệu nguồn còn, không tạo gánh nặng mới hoặc mất chức năng trọng yếu |
| **Có thể hoãn nhưng có hạn** | Xuất báo cáo khách hàng, tính điểm thưởng sau mua, email hóa đơn theo lịch | Chỉ trong giới hạn đã được nghiệp vụ chấp thuận | Deadline, TTL, hợp đồng dịch vụ, quyền lợi người dùng, khả năng đối soát |
| **Luồng chính xử lý bất đồng bộ** | Hoàn tất thanh toán, khóa tồn kho, đồng bộ trạng thái đơn hàng | **Không tự coi là tùy chọn** | Cam kết đã nhận yêu cầu, tính đúng đắn, idempotency và trạng thái chưa rõ |
| **An toàn, bảo mật, tuân thủ** | Thu hồi quyền truy cập, xử lý cảnh báo gian lận, ghi sự kiện kiểm toán bắt buộc | Thường không được dừng tùy tiện | Nghĩa vụ bảo mật/pháp lý, cơ chế thay thế được phê duyệt |
| **Phục hồi và duy trì dữ liệu** | Replication, CDC, backup, retention/cleanup có hạn thời gian, bầu leader | Chỉ theo runbook chuyên biệt | RPO/RTO, tính toàn vẹn, tăng log/đĩa, độ trễ nhân bản, điều kiện khôi phục |

Ví dụ, công việc gửi **email marketing** có thể chờ; công việc gửi thông báo bảo mật, mã xác thực hoặc hóa đơn theo nghĩa vụ thì không tự động được xem là loại bỏ được. Job **đồng bộ tồn kho** có thể chạy nền nhưng lại quyết định người dùng có đặt hàng đúng hay không.

### Ma trận quyết định theo hai trục

Đánh giá từng loại job theo:

1. **Thiệt hại nếu tạm dừng:** mất chức năng gì, quyền lợi nào bị trì hoãn, có vượt thời hạn không, có vi phạm yêu cầu an toàn/dữ liệu không?
2. **Lợi ích kỳ vọng ở điểm nghẽn:** giảm được bao nhiêu connection, CPU, I/O hoặc quota *đang cản luồng chính*?

| | **Lợi ích giảm tải rõ, đáng kể** | **Lợi ích giảm tải thấp hoặc chưa rõ** |
|---|---|---|
| **Thiệt hại khi hoãn thấp** | Ưu tiên xem xét dừng có kiểm soát; đo trước/sau | Không vội thay đổi; xác minh nguồn tải hoặc chọn biện pháp khác |
| **Thiệt hại khi hoãn cao** | Chỉ tạm dừng khi có phương án an toàn/được phê duyệt, hoặc cần ngăn hậu quả lớn hơn | Không dừng theo cảm tính; điều tra và escalations tới owner nghiệp vụ/dữ liệu |

Ma trận là **công cụ hỗ trợ suy luận**, không thay quy trình SEV hoặc quyền phê duyệt của tổ chức. Một tác vụ nền có thể trở thành ưu tiên cao vì backlog đã gần vượt hạn giao hàng, dù lúc bắt đầu sự cố nó chỉ là “thứ yếu”.

## 3. “Tạm dừng” ở đâu? Sáu điểm điều khiển khác nhau

Trong một pipeline, có nhiều điểm có thể ngừng hoặc giảm luồng công việc. Chọn sai điểm có thể làm queue tăng vô hạn hoặc làm gián đoạn tác vụ đang ghi dữ liệu.

```mermaid
flowchart LR
    T["Timer / Scheduler"] --> P["Producer / API nhận việc"]
    P --> Q[("Queue / durable storage")]
    Q --> C["Consumer / Dispatcher"]
    C --> W["Worker / Job execution"]
    W --> DB[("Database / downstream")]
    T -. "A: Ngừng lịch mới" .-> T
    P -. "B: Ngừng nhận / giảm nguồn phát" .-> P
    C -. "C: Pause intake" .-> C
    W -. "D: Drain / concurrency limit" .-> W
```

### 3.1. Ngừng lịch kích hoạt mới (*suspend scheduling*)

**Tác dụng:** không tạo thêm phiên chạy định kỳ. Hữu ích khi báo cáo nặng, job bảo trì hoặc batch có thể hoãn.

**Không tự bảo đảm:** những job đã được tạo hoặc đang chạy sẽ dừng. Ví dụ, trong các hệ thống orchestration như Kubernetes CronJob, thao tác suspend lịch thường tác động tới **lượt tạo Job tương lai**, không tự xóa mọi Job đã tồn tại. Khi mở lịch lại, cần xác minh chính sách về những mốc chạy bị bỏ lỡ, concurrency và lịch bắt đầu tiếp theo để tránh tạo một đợt tải dồn.

### 3.2. Dừng hoặc giới hạn **producer**

**Tác dụng:** ngăn thêm công việc vào queue. Nếu producer là API công khai, cần phản hồi đúng hợp đồng (ví dụ trả lỗi tạm thời hoặc giới hạn tốc độ) thay vì thông báo “đã nhận” khi công việc chưa được lưu.

**Rủi ro:** producer ngoài quyền kiểm soát có thể liên tục retry; chặn producer đang tạo bản ghi nghiệp vụ bắt buộc có thể gây mất yêu cầu nếu không có phương án bền vững.

### 3.3. Tạm ngừng **consumer/dispatcher**

**Tác dụng:** giảm tải xử lý ở downstream khi consumer tranh connection hoặc CPU. Message có thể vẫn được giữ trong broker.

**Rủi ro:** queue tiếp tục tăng nếu producer không giảm tốc. Cần kiểm tra retention, queue byte limit, tuổi message lâu nhất và khả năng broker chịu tải. Pause của một consumer instance chưa chắc áp dụng cho toàn bộ consumer group; cơ chế partition assignment, lease hoặc rebalance phụ thuộc nền tảng.

### 3.4. Giảm **worker concurrency**

**Tác dụng:** giảm số tác vụ đồng thời, có thể giữ một dòng xử lý nhỏ đủ để hạn chế backlog mà không làm nghẽn database. Thường phù hợp hơn tắt hoàn toàn khi công việc có deadline.

**Rủi ro:** số worker ít nhưng mỗi job quá nặng vẫn có thể làm nghẽn downstream; nếu tăng đồng thời trên nhiều pod, tổng số connection có thể vẫn vượt ngưỡng. Cần tính giới hạn **toàn cụm**, không chỉ trên một tiến trình.

### 3.5. Dừng an toàn tác vụ đang chạy (*graceful drain*)

**Tác dụng:** ngừng nhận tác vụ mới, cho tác vụ hiện có đạt checkpoint/commit hoặc kết thúc theo một thời hạn hợp lý, rồi mới dừng worker.

**Rủi ro:** tác vụ có thể giữ lock quá lâu, không hỗ trợ cancellation/checkpoint hoặc đã gọi bên thứ ba. Khi cần chặn ghi sai dữ liệu ngay, không thể chờ mọi tác vụ chạy hết; cần phương án fencing hoặc từ chối ghi đã thiết kế.

### 3.6. Hủy/terminate bắt buộc

Chỉ cân nhắc khi nguy cơ của việc tiếp tục chạy lớn hơn nguy cơ gián đoạn, và đã đánh giá tác dụng phụ. **Kill process, scale to zero hoặc xóa pod không đồng nghĩa “pause an toàn”.** Job đang ghi có thể bị cắt giữa chừng; queue có thể giao lại message dẫn đến chạy trùng; một phần dữ liệu đã được commit trước khi tiến trình bị kết thúc.

| Hành động | Ngăn tạo việc mới? | Ngăn xử lý việc mới? | Dừng việc đang chạy? | Bằng chứng cần có |
|---|---|---|---|---|
| Suspend scheduler | Thường có, đối với lịch đã chọn | Không nhất thiết | Không | Lịch đã dừng và số job mới không tăng |
| Pause producer | Có, tại nguồn được điều khiển | Không | Không | Enqueue rate từ nguồn giảm |
| Pause consumer | Không | Có, theo phạm vi pause | Tùy triển khai; thường không tự bảo đảm | Dequeue và downstream QPS giảm, trạng thái in-flight rõ |
| Giới hạn concurrency | Không | Có giới hạn | Không tự hủy | Số job active và connection giảm |
| Drain worker | Không | Có ở worker đó | Kết thúc/hoàn checkpoint có kiểm soát | In-flight về mức chấp nhận, ACK/commit đúng |
| Force terminate | Không | Có tại process bị dừng | Có thể cắt ngang | Kế hoạch phục hồi trạng thái/đối soát/replay |

**Không chọn lệnh thao tác trước khi xác định semantics của hệ thống đang dùng.** Một “pause” trong bộ lập lịch có thể rất khác “pause” của consumer API hoặc “scale down” trên orchestration.

## 4. Giữ công việc và dữ liệu an toàn trong thời gian dừng

Đây là phần dễ bị bỏ sót nhất. Dừng báo cáo có thể tương đối đơn giản, nhưng dừng worker vừa xử lý thanh toán vừa ghi queue có thể gây sai lệch rất khó sửa.

### 4.1. Phân biệt các trạng thái công việc

Một job có thể ở các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Scheduled
    Scheduled --> Queued: Lịch kích hoạt / tiếp nhận
    Queued --> Running: Consumer nhận công việc
    Running --> Completed: Side effect và trạng thái được xác nhận
    Running --> Queued: Chưa ACK / retry an toàn
    Running --> Paused: Checkpoint được lưu
    Paused --> Queued: Tiếp tục với checkpoint
    Running --> Unknown: Mất kết nối sau thao tác có tác dụng phụ
    Unknown --> Reconciled: Tra cứu / đối soát
    Reconciled --> Completed: Đã xác nhận thành công
    Reconciled --> Queued: Thật sự chưa thực hiện, retry an toàn
```

Đây là **sơ đồ khái niệm**. Không phải hệ thống queue nào cũng hỗ trợ trạng thái `Paused` hoặc lưu checkpoint. Có nơi chỉ tồn tại các trạng thái “đã giao, chưa ACK, đã ACK”, và trạng thái `Unknown` phải được ứng dụng tự theo dõi.

### 4.2. ACK và xử lý ít nhất một lần (*at-least-once*)

Nhiều hệ thống queue có thể giao lại message khi worker ngừng trước ACK hoặc hết lease/visibility timeout. Nếu worker đã ghi dữ liệu nhưng **chưa ACK**, việc chạy lại có thể ghi thêm lần nữa. Vì thế:

- Xác định **điểm commit tác dụng nghiệp vụ** và **điểm ACK**; tránh ACK trước khi bảo đảm công việc được thực hiện/lưu bền vững.
- Dùng *idempotency key*, unique constraint hoặc cơ chế deduplication có ý nghĩa nghiệp vụ để tránh tác dụng phụ trùng.
- Phân biệt lỗi tạm thời với kết quả **không xác định**; client timeout không chứng minh thao tác thanh toán hoặc ghi bên ngoài thất bại.
- Đối soát với hệ thống đích trước khi replay các công việc có tác dụng phụ như thu tiền, tạo hóa đơn hoặc gửi email bắt buộc.
- Hiểu rõ giao dịch giữa database và queue; không khẳng định có “exactly once” end-to-end chỉ dựa trên tùy chọn của một broker.

### 4.3. Lease, lock, heartbeat và checkpoint

Một job dài có thể giữ lock/lease với thời gian sống và gia hạn heartbeat. Khi tạm dừng worker, lease có thể hết hạn và một worker khác nhận cùng công việc. Nếu job trước vẫn đang ghi bên ngoài, có nguy cơ hai bên cùng tác động.

Trước khi dừng nên biết:

1. Job hiện tại có đạt checkpoint nhất quán không?
2. Có thể ngừng **nhận việc mới** nhưng cho job đang chạy hoàn tất không?
3. Nếu phải chấm dứt, hệ thống có cơ chế *fencing token*, lease ownership hoặc bảo vệ idempotency không?
4. Worker mới có kiểm tra trạng thái cuối trước khi thử lại không?
5. Làm thế nào biết các task “in-flight” đã dừng hoặc an toàn để tiếp tục?

Đừng dùng `SIGKILL`, lệnh xóa pod hoặc thao tác tương đương chỉ vì chúng làm số process giảm nhanh. Với khẩn cấp có nguy cơ ghi sai dữ liệu, có thể cần chặn ở nguồn ghi hoặc cơ chế fencing an toàn thay vì chờ drain vô thời hạn.

### 4.4. Retention, TTL, backlog và cam kết xử lý

Tạm dừng consumer nhưng để producer tiếp tục gửi sẽ làm backlog tăng. Đặc biệt cần theo dõi **tuổi message lâu nhất**, không chỉ số lượng message. Một queue có 100.000 message rất nhỏ có thể xử lý nhanh; 100 message chứa tác vụ nhiều giờ lại có nguy cơ quá hạn.

Giả sử:

- Producer ghi \(\lambda = 400\) job/giây.
- Trong thời gian tạm dừng, consumer xử lý \(\mu = 0\) job/giây.
- Tạm dừng 10 phút.

Backlog tăng xấp xỉ:

\[
\Delta B = (\lambda-\mu)t = 400\times600 = 240.000\ \text{job}.
\]

Nếu khi mở lại, tổng tốc độ xử lý an toàn là 700 job/giây nhưng producer tiếp tục tạo 400 job/giây, phần công suất ròng dành để tiêu backlog chỉ là 300 job/giây. **Thời gian dọn hết backlog lý thuyết** (với tải và tốc độ không đổi) là:

\[
T_{\mathrm{drain}}\approx\frac{240.000}{700-400}=800\ \text{giây}.
\]

Đây là ví dụ tính toán, **không phải dự báo vận hành**: còn retry, lỗi, giới hạn của downstream, chi phí job khác nhau, quota và điều kiện thay đổi theo thời gian. Công thức chỉ có ý nghĩa khi **tốc độ xử lý bền vững lớn hơn tốc độ đến**. Nếu \(\mu\leq\lambda\), backlog không thể tự tiêu trong điều kiện đó.

**Rủi ro giới hạn lưu giữ:** nếu message có TTL hoặc queue retention ngắn hơn tổng thời gian chờ và xử lý, một phần công việc có thể hết hạn trước khi được thực hiện. Cần biết giới hạn thời gian, dung lượng, DLQ, chính sách xử lý poison message và nghĩa vụ nghiệp vụ. Không xóa queue để báo backlog giảm.

### 4.5. Độ mới dữ liệu, đồng bộ và tác vụ bắt buộc

Một số tác vụ nhìn như “batch” thực chất duy trì tính đúng đắn hoặc khả năng phục hồi:

- Chậm *CDC/replication* có thể làm bản sao không đủ dữ liệu khi failover.
- Dừng cleanup quá lâu có thể làm đầy ổ đĩa, quá hạn retention hoặc giữ lock.
- Dừng cập nhật trạng thái đơn có thể làm khách hàng thấy dữ liệu cũ hoặc đặt lại giao dịch.
- Dừng xử lý gian lận/thu hồi quyền có thể tạo rủi ro bảo mật trực tiếp.

Với các luồng này, cần chuyên gia sở hữu hệ thống và tiêu chí an toàn rõ ràng; có thể chọn **giảm nhịp hoặc giới hạn tài nguyên** thay vì dừng hoàn toàn, hoặc dành quota riêng để chúng không ảnh hưởng checkout.

## 5. Chọn chiến lược giảm tải: dừng hoàn toàn hay giới hạn?

| Cách xử lý | Lợi ích | Phù hợp khi | Điều phải giám sát |
|---|---|---|---|
| **Dừng lịch mới** | Ngăn burst định kỳ tiếp theo | Scheduler tạo batch lớn, không gấp | Lịch bị bỏ lỡ, job đang chạy, số phiên tích tụ |
| **Giảm concurrency** | Giữ tiến độ tối thiểu và tránh bão hòa downstream | Job có deadline/retention, worker có quota | Active jobs, DB connections, latency, backlog age |
| **Pause consumer** | Cắt tải xử lý tức thời | Hàng đợi bền vững, còn headroom/retention | Enqueue rate, queue size/age, lease/rebalance |
| **Pause producer** | Ngăn backlog tăng tại nguồn | Producer kiểm soát được và có cơ chế phản hồi đúng | Nhu cầu bị từ chối, retry, nghĩa vụ nhận việc |
| **Cô lập tenant/loại job** | Giảm blast radius với phần khỏe | Xác định rõ noisy tenant hoặc job lỗi | Công bằng, quota, dòng việc ưu tiên còn hoạt động |
| **Load shedding tại biên** | Bảo vệ điểm nghẽn khi không đủ năng lực | Không thể nhận thêm việc mà vẫn giữ SLO/tính đúng đắn | Tỉ lệ từ chối và tác động người dùng |
| **Force stop khẩn cấp** | Ngăn thao tác nguy hiểm đang chạy | Tiếp tục chạy gây tổn hại lớn hơn rủi ro dừng | Trạng thái không xác định, giao dịch dở, hồi phục |

**Đường xử lý ít rủi ro thường là giảm phát sinh công việc mới trước**, rồi drain hoặc giới hạn những công việc đang chạy. Nhưng đây không phải quy tắc cứng: nếu worker đang ghi sai dữ liệu, cần ưu tiên cô lập ngay khả năng ghi và xử lý hậu quả.

### Mã giả cho worker hỗ trợ dừng có kiểm soát

Đoạn mã sau chỉ minh họa *nguyên tắc thiết kế*. Nó không mô tả SDK queue cụ thể và cần bổ sung quản lý timeout, cancellation, idempotency và transaction trước khi dùng thực tế:

```python
async def worker_loop(queue, control, processor):
    while not control.shutdown_requested():
        if control.pause_new_work():
            await control.wait_until_resumed_or_shutdown()
            continue

        job = await queue.reserve_next()  # Có lease/visibility tùy broker.
        if job is None:
            continue

        try:
            # Xử lý phải hỗ trợ idempotency và ghi nhận kết quả bền vững.
            await processor.run_idempotently(job)
            await queue.ack(job)  # Chỉ ACK theo đúng hợp đồng của hệ thống.
        except RetryableError:
            await queue.release_with_backoff(job)
        except UnknownExternalOutcome:
            # Không retry tác dụng phụ khi chưa đối soát trạng thái.
            await processor.mark_for_reconciliation(job)

    # Đường shutdown thực tế phải chờ/drain công việc in-flight có giới hạn.
```

Mã giả này đặt kiểm tra pause **trước khi nhận job mới**. Cách xử lý lỗi và thứ tự ghi trạng thái–ACK tùy hệ thống; vẫn có cửa sổ giữa lúc tác dụng phụ thành công và ACK không tới được broker. Do đó, không coi mã ví dụ là bảo đảm exactly-once. Cần xem xét tình huống worker bị kill ở từng điểm và kiểm thử retry/idempotency.

## 6. Quy trình ra quyết định trong Incident Command

```mermaid
flowchart TD
    A["Phát hiện tác động lên luồng nghiệp vụ chính"] --> B["Đo nguồn tải nền và điểm nghẽn chung"]
    B --> C["Phân loại job: thiết yếu / có thể hoãn"]
    C --> D["Chọn vị trí pause, giảm concurrency hoặc backpressure"]
    D --> E{"Tính đúng đắn, deadline và giữ công việc có an toàn?"}
    E -->|Chưa rõ| F["Tham vấn owner nghiệp vụ/dữ liệu, chọn biện pháp khác"]
    F --> D
    E -->|Có| G["IC chốt owner, phạm vi, thời hạn và ngưỡng dừng"]
    G --> H["Ngừng nhận mới, drain/giảm xử lý theo kế hoạch"]
    H --> I["Xác minh tải giảm và luồng chính cải thiện"]
    I --> J{"Backlog/dữ liệu và luồng chính trong giới hạn?"}
    J -->|Không| K["Dừng/điều chỉnh, xử lý rủi ro hoặc escalations"]
    K --> D
    J -->|Có| L["Theo dõi, thông báo, chuẩn bị mở lại theo giai đoạn"]
    L --> M["Đối soát, xử lý backlog, cải tiến runbook/postmortem"]
```

### Bước 1 — Xác định tác động và mức nghiêm trọng

Incident Commander (IC) ghi nhận chức năng nào đang lỗi, số nhóm người dùng bị ảnh hưởng, dữ liệu có đang sai không và tốc độ lan rộng. Dùng thang SEV/Priority theo quy định của tổ chức; không dùng một ngưỡng CPU hoặc RPS chung để tự gán cấp độ.

*Technical lead* kiểm tra **request thành công của luồng chính, p95/p99, DB connection, lock wait, queue age, worker concurrency, retry rate, downstream quota**, phân tách theo API, tenant, vùng và loại tác vụ khi hợp lý.

### Bước 2 — Xác định tác vụ gây tranh chấp và phần có thể hoãn

Đưa ra giả thuyết cụ thể như: “Report workers vừa tăng concurrency, giữ nhiều connection và làm checkout timeout; giảm số job báo cáo mới dự kiến giải phóng pool.” Kiểm tra tính phù hợp bằng trace, lịch triển khai/job, metric database và cấu trúc dependency.

Với mỗi loại việc định dừng, kiểm tra **owner nghiệp vụ, cam kết thời hạn, tác dụng dữ liệu và khả năng tái xử lý**. Nếu chưa biết nó có bắt buộc không, không tự coi “worker nền” là được phép tắt. Mời người phụ trách dữ liệu, bảo mật hoặc tài chính khi liên quan.

### Bước 3 — Chốt điểm pause, phạm vi, thời gian và ngưỡng

Các quyết định tối thiểu gồm:

- **Phạm vi:** tên job, queue, consumer group, scheduler, tenant, môi trường và vùng.
- **Hành vi mong muốn:** dừng tạo mới, tạm ngừng lấy job hay giảm concurrency xuống mức an toàn nào.
- **Trạng thái trước:** rule scheduler, số worker, quota, phiên bản deploy, queue retention, backlog, in-flight và số connection.
- **Ngưỡng an toàn:** backlog age/size, deadline, DLQ, DB connections, tỷ lệ lỗi giao dịch, độ trễ, thời gian tối đa chấp nhận trạng thái pause.
- **Phương án thất bại:** khi tác vụ vẫn chạy, queue gần đầy, lỗi chính không giảm hoặc xuất hiện sai dữ liệu thì xử lý gì.
- **Điểm kiểm tra lại:** mốc thời gian do IC đặt, owner và người nhận bàn giao khi đổi ca.

Không nên ghi “dừng đến khi hết sự cố” mà không có mốc review. Một chế độ giảm tải mất owner có thể tồn tại nhiều ngày, khiến báo cáo/hóa đơn quá hạn hoặc bản sao dữ liệu tụt xa.

### Bước 4 — Thực thi có điều phối và audit

*Technical lead/on-call* triển khai theo công cụ vận hành đã được phê duyệt. Ví dụ:

1. Ngăn job mới được schedule hoặc giảm nguồn producer nếu an toàn.
2. Giảm intake của consumer, giới hạn concurrency và để job đang chạy hoàn tất/checkpoint theo runbook.
3. Nếu cần dừng mạnh, làm rõ nguy cơ in-flight, lease, retry và quyền ghi trước khi terminate.
4. Ghi mốc thay đổi, người thực hiện, cấu hình cũ/mới, lý do và bằng chứng kỳ vọng.

Tránh nhiều người cùng dừng scheduler, scale worker và chỉnh queue policy ở nhiều chỗ không có nhật ký thống nhất. **Đổi cấu hình thành công không có nghĩa nguồn tải thực sự đã dừng**: cron job cũ có thể vẫn chạy, consumer khác vẫn nhận cùng queue, sidecar/worker ở vùng khác vẫn phát request.

### Bước 5 — Xác minh ba lớp bằng chứng

| Lớp | Điều cần xác minh | Ví dụ |
|---|---|---|
| **Điều khiển** | Chính sách pause/limit đã được lưu và nhận bởi thành phần liên quan? | Scheduler không phát job mới, cấu hình concurrency đã được áp dụng |
| **Tải thực tế** | Số tác vụ in-flight, dequeue QPS, DB query/connections và retry có giảm? | Report DB QPS giảm, connection pool không còn bão hòa |
| **Kết quả nghiệp vụ** | Checkout/luồng chính phục hồi, dữ liệu vẫn đúng, backlog chưa mất hoặc vượt hạn? | Tỉ lệ đơn hợp lệ tăng, age queue nằm trong giới hạn, không có giao dịch trùng |

Nếu job count giảm nhưng database còn quá tải do retry của API hoặc transaction lock khác, biện pháp chưa đạt mục tiêu. Nếu luồng chính xanh nhưng hàng nghìn tác vụ bắt buộc sắp hết hạn, **chưa thể kết luận trạng thái ổn định đủ an toàn**.

### Bước 6 — Truyền thông, duy trì và khôi phục

*Communications lead* nói rõ việc gì tạm chậm hoặc không khả dụng, luồng chính có đang được phục hồi hay chưa, và mốc cập nhật tiếp. Đội trực duy trì theo dõi backlog/retention cho tới khi có thể mở lại, giao owner ở mỗi lần bàn giao.

Khi điểm nghẽn được xử lý, khôi phục **theo mức** để tránh một đợt tải dồn. Đối soát công việc tồn và trạng thái chưa rõ trước khi xác nhận hoàn tất. Điều tra nguyên nhân, cải thiện quota/bulkhead, cảnh báo, lịch batch và runbook sau sự cố.

## 7. Tình huống xuyên suốt: tạm dừng job báo cáo bảo vệ checkout

**Bối cảnh giả định:** Nền tảng thương mại điện tử có API checkout, Report Export Service và một database dùng chung. Trong giờ bán hàng cao điểm, một chiến dịch báo cáo theo lịch làm tăng query dài. Checkout bắt đầu timeout, người dùng không hoàn tất thanh toán. Đội trực xác nhận report jobs có thể chậm tối đa theo một cửa sổ đã được nghiệp vụ chấp thuận, và nguồn dữ liệu xuất báo cáo còn nguyên.

Các số liệu dưới đây chỉ để thực hành đánh giá; **không phải ngưỡng chuẩn hay SLO mặc định**.

| Thời điểm | Bằng chứng | Hành động / nhận định |
|---|---|---|
| 14:02 | Checkout 5xx tăng từ dưới 0,5% lên 11%; p95 đạt 5,5 giây | IC mở sự cố và xác định luồng checkout là ưu tiên |
| 14:05 | DB connection gần giới hạn; report workers tăng từ 10 lên 80 job đồng thời | Xây dựng giả thuyết tranh chấp tài nguyên |
| 14:07 | Truy vết cho thấy truy vấn report chiếm nhiều connection, checkout chờ connection | Bằng chứng đủ để thử giảm tải báo cáo |
| 14:09 | Ngừng tạo batch báo cáo mới; giảm concurrency consumer về ngân sách đã thử nghiệm | Ngăn tải mới, vẫn xử lý có giới hạn để không làm backlog tăng quá nhanh |
| 14:13 | Report query QPS và DB connection giảm; checkout 5xx xuống khoảng 2% | Đã có hiệu quả kỹ thuật, tiếp tục kiểm tra người dùng |
| 14:18 | Checkout 5xx gần mức nền; tỉ lệ đơn hợp lệ phục hồi; report queue tăng | Kết luận luồng chính **đang phục hồi**, báo cáo đang suy giảm |
| 14:25 | Báo cáo tồn vẫn trong giới hạn lưu giữ và deadline; không có báo cáo bị mất | Cho phép tiếp tục pause có kiểm soát và đặt mốc đánh giá |
| Sau ổn định | Sửa truy vấn nặng/tách quota; tăng consumer từ từ, đối soát job | Khôi phục tính năng và giải quyết nguyên nhân lâu dài |

### Vì sao không xóa các report job?

Khách hàng đã yêu cầu báo cáo và nhận mã theo dõi. Xóa queue khiến hệ thống không thực hiện cam kết, trong khi biểu đồ backlog có thể trông đẹp hơn. Phương án đúng là **giữ bản ghi công việc**, nêu trạng thái “đang chờ”, theo dõi deadline, giảm concurrency theo năng lực database và xử lý lại khi an toàn.

### Nếu việc tạm dừng không giúp checkout?

Khi report QPS đã giảm nhưng checkout vẫn chậm, IC cần đánh giá lại giả thuyết: còn lock của transaction khác, cache miss, retry storm hay vấn đề network? Không tiếp tục dừng thêm các tác vụ quan trọng chỉ vì biện pháp đầu tiên không có tác dụng. Phương án có thể chuyển sang cô lập dependency, giới hạn request ở checkout hoặc rollback bản triển khai lỗi tùy bằng chứng.

## 8. Tình huống đặc biệt: tạm dừng consumer xử lý thanh toán

Một sự cố Payment Gateway gây timeout. Consumer nhận job “thu tiền” đang retry; mỗi lần retry có nguy cơ tạo lệnh thanh toán trùng. Đề xuất tắt toàn bộ consumer để bảo vệ nhà cung cấp.

Đây **không** phải job không thiết yếu. Dừng consumer có thể đúng nếu cần ngăn lỗi lặp và giao dịch trùng, nhưng cần một kế hoạch chuyên biệt:

1. Cô lập nguồn phát retry và tạm chặn công việc mới ở điểm an toàn.
2. Đánh dấu các giao dịch đã gửi tới gateway nhưng chưa có phản hồi là **trạng thái chưa rõ**, không coi là thất bại.
3. Tra cứu trạng thái qua ID/idempotency key và đối soát với nhà cung cấp trước khi chạy lại.
4. Bảo toàn queue và nghĩa vụ phản hồi người dùng; không ACK giả hoặc xóa job.
5. Chỉ khôi phục consumer khi có cơ chế tránh tác dụng phụ trùng, giới hạn concurrency và theo dõi giao dịch đúng.

Nếu tổ chức không có đường bảo đảm an toàn, lựa chọn tạm từ chối giao dịch mới với thông điệp trung thực có thể tốt hơn việc tiếp tục tạo thanh toán sai. Quyết định cần IC phối hợp người hiểu thanh toán và dữ liệu, không dựa vào nhãn “worker nền”.

## 9. Tình huống đặc biệt: tạm dừng đồng bộ và tác vụ bảo trì

Các hệ thống dữ liệu thường có job chạy nền như CDC, replication, compaction, cleanup và backup. Việc tạm dừng có thể giảm I/O trong ngắn hạn nhưng tạo **rủi ro tăng theo thời gian**:

| Công việc | Lợi ích ngắn hạn nếu giảm nhịp | Nguy cơ nếu dừng không kiểm soát |
|---|---|---|
| **CDC / dữ liệu phân tích** | Giảm ghi vào search/warehouse | Replication lag tăng, log tồn kéo dài, dữ liệu khách hàng lỗi thời |
| **Replica đồng bộ/failover** | Có thể giảm tải network hoặc storage | RPO tăng, failover mất dữ liệu, bản sao không còn an toàn để promote |
| **Backup/snapshot** | Giảm I/O giờ cao điểm | Mất khả năng phục hồi nếu vượt cửa sổ bảo vệ, thiếu điểm khôi phục |
| **Compaction/cleanup** | Giảm I/O hoặc CPU tạm thời | Log/đĩa đầy, lock tăng, retention hoặc yêu cầu tuân thủ bị vi phạm |
| **Reindex/search refresh** | Giảm tải search/database | Kết quả tìm kiếm cũ, chi phí catch-up cao, backlog khó tiêu |

Do đó, **không đặt tất cả tác vụ “maintenance” vào một danh sách stop**. Chủ sở hữu phải xác nhận giới hạn thời gian, cơ chế khôi phục và tác động lên RPO/RTO, lưu trữ và luật/quy định nếu có. Đôi khi **giảm concurrency, chuyển lịch hoặc giới hạn I/O** an toàn hơn tắt hoàn toàn.

## 10. Mẫu runbook tạm dừng tải nền

Mẫu YAML dưới đây là **nhật ký quyết định minh họa**, không phải cấu hình tự thực thi hay lệnh dành cho một orchestrator cụ thể. Mỗi giá trị production phải dựa trên kiểm chứng của hệ thống thực.

```yaml
incident_id: "INC-EXAMPLE-608"
service: "checkout-and-reporting"
phase: "impact_mitigation"
incident_commander: "IC ca trực"
technical_owner: "On-call backend"
business_owner: "Owner xuất báo cáo"
communications_owner: "Communications lead"
impact:
  user_journey: "Checkout, thanh toán hợp lệ"
  observed: "Checkout p95/5xx tăng; DB connections gần trần"
  data_integrity: "Đang kiểm tra trạng thái giao dịch chưa rõ"
hypothesis: "Report worker tranh connection/IO của database chung"
workload_to_pause:
  job_type: "report-export"
  source: "Report scheduler -> durable queue -> report worker"
  scope: "Production; nhóm job xuất báo cáo chưa gấp"
  excluded_workloads:
    - "Giao dịch checkout và xử lý trạng thái thanh toán"
    - "Tác vụ bảo mật, backup/replication bắt buộc"
  action:
    - "Ngừng tạo batch report mới trong scheduler"
    - "Giảm consumer concurrency tới quota đã được kiểm thử"
  in_flight: "Dừng nhận mới, cho job đang chạy commit/checkpoint an toàn"
before_state: "Ghi rule lịch, quota, số in-flight và revision"
storage_safety:
  queue_is_durable: true
  retention: "Kiểm tra giá trị thực tế của broker"
  backlog_age: "Theo dõi tuổi message lâu nhất"
  ack_and_retry: "Theo giao thức của consumer; chống tác dụng phụ trùng"
  checkpoints: "Xác minh trước khi dừng job đang chạy"
expected_effect:
  - "Report query QPS và DB connection giảm"
  - "Checkout success rate/p95 hồi phục"
verification:
  - "Số job mới, số job active, số connection/report queries"
  - "Checkout p95/5xx và tỷ lệ giao dịch hoàn tất đúng"
  - "Queue depth/age, TTL, DLQ và số job missing/duplicate"
  - "Trạng thái job in-flight và các giao dịch chưa rõ"
stop_conditions:
  - "Checkout không cải thiện trong cửa sổ theo dõi"
  - "Backlog có nguy cơ vượt retention hoặc deadline nghiệp vụ"
  - "Phát hiện mất/trùng dữ liệu hoặc job bắt buộc bị chặn"
failure_response: "Dừng điều chỉnh, tái đánh giá nguồn tải và phương án an toàn"
remaining_impact: "Báo cáo có thể nhận chậm và hoàn thành muộn"
review_at: "Mốc do IC xác định, cập nhật tại bàn giao ca"
restore:
  prerequisites:
    - "Luồng checkout ổn định và DB có headroom"
    - "Công việc tồn, giới hạn thời gian và retry đã được đánh giá"
  approach: "Mở lịch và tăng concurrency từng mức, đo tải/độ trễ"
  completion: "Đối soát job đã nhận, job hoàn tất và việc còn chậm"
follow_up:
  - "Tách quota/pool giữa report và checkout"
  - "Bổ sung cảnh báo queue age, consumer lag, DB pool"
  - "Thử diễn tập pause/resume, cập nhật runbook và postmortem"
```

Trong runbook thực tế nên có **đường dẫn thao tác được phê duyệt, quyền vận hành, nơi xem job in-flight/queue, policy ACK/lease, chủ sở hữu và mốc hết hạn của biện pháp tình thế**. Không đưa token, mật khẩu hoặc dữ liệu cá nhân vào runbook.

## 11. Xác minh việc tạm dừng thành công

Đánh giá theo **ba kết quả đồng thời**: tải lên điểm nghẽn thực sự giảm, luồng nghiệp vụ chính hồi phục và công việc bị hoãn vẫn được bảo toàn trong giới hạn chấp nhận.

| Kết quả | Chỉ số/bằng chứng | Dấu hiệu thất bại |
|---|---|---|
| **Pause có hiệu lực** | Lịch không phát job mới; dequeue rate và worker active giảm đúng mức | Rule đã đổi nhưng job cũ hoặc worker vùng khác vẫn chạy |
| **Điểm nghẽn giảm áp** | DB connection/lock wait, I/O, downstream QPS, retry giảm | Worker giảm nhưng DB vẫn chạm trần |
| **Luồng chính hồi phục** | Tỷ lệ checkout thành công, độ trễ, lỗi và kết quả giao dịch đúng | HTTP 200 tăng nhưng giao dịch chưa hoàn tất |
| **Công việc tồn an toàn** | Enqueue/dequeue, backlog age/depth, DLQ, retention, deadline | Message hết TTL, queue bị xóa, job bị ACK sớm |
| **Dữ liệu đúng** | Không thiếu/trùng side effect, trạng thái in-flight rõ | Retry tạo tác dụng phụ trùng, mất event |
| **Khả năng phục hồi** | Có kế hoạch xử lý backlog, sức chứa và người chịu trách nhiệm | Biện pháp pause bị quên, backlog lớn hơn năng lực xử lý |

### Phân biệt “giảm tải” và “mất việc”

Nếu queue trống vì message hết hạn hoặc bị chuyển DLQ hàng loạt, không thể coi đã xử lý thành công. Nếu worker không còn chạy nhưng database vẫn đầy vì transaction cũ giữ lock, tải **chưa** được giải phóng như kỳ vọng. Đo toàn bộ chuỗi: producer → queue → consumer → downstream → kết quả nghiệp vụ.

Đối với công việc theo chu kỳ, cần quan sát qua khoảng thời gian đủ dài để biết *job scheduler có thực sự dừng hay chỉ chưa đến lượt chạy tiếp theo*. Một đợt batch theo giờ có thể không lộ vấn đề sau vài phút.

## 12. Khôi phục: mở lại ít một và xử lý nợ công việc

Khi điểm nghẽn được kiểm soát, việc mở lại có thể gây **đợt tải thứ hai** nếu nhiều producer, consumer và job bị lỡ cùng khởi động. Cách làm an toàn là tính cả **lưu lượng mới** và **công việc tồn** trong ngân sách năng lực.

### Các bước khôi phục

1. **Xác minh nguyên nhân đã được giảm/khắc phục.** Database có headroom, retry storm được chặn, truy vấn nặng đã tối ưu hoặc có giới hạn tài nguyên riêng.
2. **Kiểm kê backlog.** Số job, tuổi lâu nhất, deadline, poison message, message đang chờ ACK, lease hết hạn, nguồn producer còn phát hay không.
3. **Ưu tiên công việc cần xử lý trước.** Đặt hạn nghiệp vụ và tính đúng đắn lên trước những job có thể tái tạo; chỉ thay đổi thứ tự nếu hợp đồng cho phép.
4. **Tăng tốc từ từ.** Mở consumer concurrency từng bước, kiểm tra DB connections, lock wait, p95 checkout và tốc độ dọn backlog.
5. **Mở lại scheduler có kiểm soát.** Hiểu chính sách “missed runs”: có chạy bù nhiều kỳ hay bỏ qua, có cần ngăn job trùng và *thundering herd* không.
6. **Đối soát kết quả.** Job đã được nhận phải có trạng thái hợp lệ; kiểm tra missing/duplicate side effects và quyền lợi khách hàng.
7. **Giao tiếp và đóng vòng lặp.** Cập nhật người dùng bị trễ, ghi thời điểm phục hồi, gỡ workaround, tạo action item postmortem và cải thiện diễn tập.

### Không có “nút resume an toàn” cho mọi nền tảng

Khi mở scheduler, một số công cụ có thể tạo lượt chạy bị bỏ lỡ; một số khác chỉ bắt đầu từ lịch kế tiếp. Consumer khi trở lại có thể xử lý lại message chưa ACK, và worker cache lạnh có thể gây burst tới database. **Phải biết semantics của nền tảng thật và kiểm thử trong điều kiện tương tự**. Không dùng một lệnh chung cho mọi queue hoặc scheduler mà không đọc runbook tương ứng.

### Ngưỡng dừng khi khôi phục

Nếu checkout lại chậm, database gần bão hòa, queue retry tăng, hoặc xuất hiện ghi trùng, **ngừng tăng concurrency** và quay về giới hạn đã xác minh an toàn. Tái đánh giá tác vụ ưu tiên và khả năng xử lý trong deadline. Không cố xử lý hết backlog bằng mọi giá nếu hậu quả là luồng chính lại ngừng hoạt động.

## 13. Truyền thông và bàn giao ca trực

Tạm dừng công việc nền có thể không làm API chính lỗi, nhưng vẫn tác động đến khách hàng hoặc bộ phận nội bộ: báo cáo tới muộn, điểm thưởng chậm, dữ liệu tìm kiếm chưa cập nhật. Trạng thái sự cố phải phản ánh **phần suy giảm còn tồn**.

Ví dụ cập nhật nội bộ:

> “Checkout đang bị chậm do database bị tranh chấp tài nguyên. Đội ứng trực đã tạm dừng lịch tạo báo cáo mới và giảm concurrency của report worker theo kế hoạch đã kiểm chứng. Tải database và tỷ lệ giao dịch thành công đang được theo dõi; việc xuất báo cáo có thể hoàn tất chậm. Chưa xác nhận khôi phục đầy đủ. Cập nhật tiếp theo theo mốc Incident Commander đã thống nhất.”

Khi đã có bằng chứng:

> “Luồng checkout đã trở lại ngưỡng chấp nhận trong cửa sổ quan sát hiện tại. Xuất báo cáo vẫn đang được xử lý giới hạn để bảo vệ database. Đội đang theo dõi tuổi backlog và sẽ mở lại từng bước khi hệ thống có đủ năng lực.”

Khi đổi ca, bàn giao tối thiểu: **tác vụ/rule đang bị dừng, lý do, giá trị cũ/mới, owner, thời gian bắt đầu, backlog hiện tại và tuổi lâu nhất, deadline nghiệp vụ, điều kiện mở lại, đường kiểm chứng và các tác vụ chưa rõ trạng thái**. Một biện pháp tình thế thiếu owner có thể trở thành sự cố chậm dữ liệu kéo dài.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Hệ quả | Cách xử lý phù hợp |
|---|---|---|
| “Chạy nền nghĩa là không thiết yếu.” | Có thể dừng thanh toán, bảo mật, replication hoặc tác vụ theo cam kết | Phân loại dựa trên nghiệp vụ, dữ liệu và deadline |
| “Pause scheduler là dừng hết job.” | Job đã tạo hoặc đang chạy vẫn tiêu tài nguyên | Kiểm tra từng lớp scheduler, queue, consumer, in-flight |
| “Scale worker về 0 không mất dữ liệu.” | Job bị cắt, lease/ACK không rõ, side effect trùng | Dừng intake, drain/checkpoint khi an toàn, đối soát |
| “Queue càng nhiều càng an toàn vì có buffer.” | Hết TTL, quota storage hoặc không thể xử lý trước hạn | Giám sát tuổi backlog, retention và năng lực drain |
| “CPU giảm nghĩa là checkout hồi phục.” | DB lock hoặc retry vẫn làm người dùng thất bại | Đo outcome nghiệp vụ, p95, lỗi và dữ liệu |
| “Tắt consumer sẽ ngăn queue tăng.” | Producer có thể vẫn gửi liên tục | Dùng backpressure/giới hạn producer và quota queue |
| “Bật lại mọi worker càng nhanh càng tốt.” | Burst làm DB và phụ thuộc quá tải lần nữa | Tăng concurrency theo bậc, giám sát và có ngưỡng dừng |
| “Có thể ACK/xóa job lỗi để backlog về 0.” | Mất yêu cầu hợp lệ, vi phạm nghĩa vụ hoặc không đối soát được | Giữ message, phân loại, DLQ có quy trình replay, đối soát |
| “Tắt được rồi không cần truyền thông.” | Báo cáo/điểm thưởng/nhập dữ liệu có thể bị chậm mà khách hàng không biết | Công bố phần suy giảm, mốc review và owner |

## 15. Bài tập ứng dụng

**Tình huống A — Dừng lịch hay dừng worker?** Một cron job xuất báo cáo tạo 20 job mới mỗi 5 phút. Đội trực đã tắt lịch nhưng CPU database vẫn cao trong 30 phút và queue vẫn được tiêu thụ.

*Gợi ý:* Tắt lịch chỉ chặn job mới. Cần kiểm tra các job đã tồn tại, consumer đang chạy, in-flight và các luồng producer khác. Nếu báo cáo có thể hoãn, cân nhắc giảm concurrency hoặc drain worker, đồng thời theo dõi tuổi queue và deadline.

**Tình huống B — Xử lý email đã gửi nhưng chưa ACK.** Một worker gửi email xác nhận rồi bị timeout trước khi ACK message. Sau khi worker khởi động lại, message được giao lần nữa.

*Gợi ý:* Timeout/thiếu ACK không chứng minh email chưa gửi. Cần cơ chế tra cứu hoặc idempotency/deduplication phù hợp với nhà cung cấp và hợp đồng ứng dụng. Không replay mù quáng nếu email trùng có hậu quả nghiệp vụ.

**Tình huống C — Tạm dừng CDC trong giờ cao điểm.** CDC dùng nhiều I/O trên database. Đội đề nghị dừng 6 giờ để cứu checkout, trong khi hệ thống DR dùng bản sao để failover và log chỉ có dung lượng giới hạn.

*Gợi ý:* Không xem CDC là tác vụ không thiết yếu. Cần kiểm tra retention log, replication lag, RPO, vai trò DR và giới hạn tác động; phối hợp owner dữ liệu. Có thể chọn giảm nhịp/giới hạn tài nguyên hoặc phương án khác, không dừng tùy tiện.

**Tình huống D — Mở lại 100% sau khi CPU giảm.** Consumer báo cáo bị dừng 25 phút, tích 300.000 job. Checkout vừa ổn định. Một thành viên định mở mọi consumer cùng lúc để kịp deadline.

*Gợi ý:* Ước tính backlog và công suất xử lý ròng, xác minh hạn thực tế, tăng concurrency theo mức đã kiểm thử, theo dõi DB pool, lock wait, checkout và queue age. Có thể ưu tiên job sắp quá hạn theo hợp đồng. Dừng tăng nếu luồng chính xấu đi.

**Tình huống E — Có thể tắt job điểm thưởng?** Job cập nhật điểm thưởng tranh connection với đặt hàng. Sự kiện mua hàng đã lưu trong queue bền vững nhưng một số khách hàng sẽ dùng điểm ngay trong đơn tiếp theo.

*Gợi ý:* Cần phối hợp owner nghiệp vụ để làm rõ quyền lợi và tính đúng đắn của số dư điểm. Hoãn xử lý có thể khiến người dùng mất quyền sử dụng hợp lệ; cân nhắc ưu tiên job theo deadline, tách quota hoặc tạm hiển thị trạng thái đang cập nhật thay vì đơn giản tắt hết.

## 16. Checklist dùng trong ca trực

**Trước khi tạm dừng**

- [ ] Xác minh luồng nghiệp vụ chính đang lỗi và nguồn tải nền thực sự góp phần gây nghẽn.
- [ ] Phân loại job theo tính khẩn cấp, dữ liệu, nghĩa vụ, SLA/deadline và khả năng tái xử lý.
- [ ] Chọn đúng điểm: scheduler, producer, consumer, concurrency hay drain/stop đang chạy.
- [ ] Kiểm tra queue durability, retention/TTL, backlog age, ACK/lease/checkpoint, idempotency và giao dịch chưa rõ.
- [ ] Ghi giá trị cũ, owner, phạm vi, thời hạn, tín hiệu thành công và điều kiện dừng.

**Sau khi tạm dừng**

- [ ] Xác minh job mới, in-flight, QPS và connection thực tế giảm theo giả thuyết.
- [ ] Đo tỉ lệ giao dịch chính hoàn tất đúng, độ trễ, lỗi và tài nguyên downstream.
- [ ] Theo dõi queue depth/age, deadline, DLQ, tác vụ mất/trùng và dữ liệu lỗi thời.
- [ ] Công bố chức năng đang bị chậm, mốc đánh giá và chủ sở hữu tình thế.
- [ ] Khi ổn định, xử lý backlog theo từng mức, đối soát công việc và mở lại lịch đúng semantics.
- [ ] Gỡ biện pháp tạm, cập nhật runbook và postmortem không đổ lỗi; diễn tập pause/resume.

## Ghi nhớ

**Tạm dừng tải nền không thiết yếu là biện pháp phân bổ lại năng lực xử lý, không phải xóa bỏ trách nhiệm với công việc đã nhận.** Muốn ứng cứu an toàn, phải xác định tác vụ nào thực sự có thể hoãn, dừng ở đúng điểm, nắm trạng thái in-flight và bảo đảm queue cùng dữ liệu không bị mất hoặc nhân đôi. Thành công không đo bằng số worker bị tắt mà bằng **luồng chính phục hồi, tài nguyên hạ nguồn ổn định và backlog còn khả năng xử lý trong thời hạn**.

Trong Incident Command, mọi quyết định pause cần có lý do, người chịu trách nhiệm, điều kiện dừng và thời gian đánh giá lại. Khi nguồn lỗi đã được khống chế, mở lại có giới hạn, đối soát các nghĩa vụ còn tồn và chuyển bài học về scheduler, concurrency, retry, dữ liệu và runbook thành cải tiến lâu dài qua postmortem và diễn tập.
