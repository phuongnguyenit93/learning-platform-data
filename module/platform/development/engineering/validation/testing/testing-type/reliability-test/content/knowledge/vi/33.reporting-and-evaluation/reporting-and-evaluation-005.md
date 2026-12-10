# Phân biệt phục hồi hoàn toàn với còn backlog hoặc dữ liệu cần xử lý

Sau một sự cố, dashboard có thể chuyển xanh và request mới bắt đầu thành công trở lại, nhưng công việc chưa chắc đã hoàn tất. Hàng đợi có thể vẫn còn message cũ, batch có thể chưa chạy bù, một số giao dịch có kết quả chưa xác định, dữ liệu giữa các replica có thể chưa hội tụ và các bản ghi lỗi có thể đang chờ đối soát. Nếu tuyên bố hệ thống đã phục hồi hoàn toàn chỉ dựa trên việc endpoint trả lời, báo cáo có thể che giấu rủi ro còn tồn tại.

Trong kiểm thử độ tin cậy, cần phân biệt **dịch vụ đã phục hồi khả năng phục vụ**, **hệ thống đã ổn định sau sự cố** và **dữ liệu cùng công việc tồn đọng đã được xử lý đầy đủ**. Ba mốc này có thể xảy ra ở các thời điểm khác nhau. Bài học này hướng dẫn cách xác định tiêu chí cho từng mốc, đo backlog và dữ liệu chưa xử lý, đối soát các giao dịch dang dở, đánh giá RTO/RPO và trình bày kết luận mà bằng chứng thực sự hỗ trợ.

## 1. Ba trạng thái phục hồi cần phân biệt

### 1.1. Dịch vụ đã phục hồi khả năng phục vụ

Dịch vụ đạt trạng thái phục vụ trở lại khi các thao tác thiết yếu có thể được thực hiện và các SLI quan trọng trở về ngưỡng đã định. Ví dụ:

- Request mới được xử lý thành công với tỷ lệ đạt mục tiêu.
- Latency p95/p99 nằm trong giới hạn.
- Các dependency thiết yếu có thể truy cập.
- Health check và readiness đạt yêu cầu.
- Dữ liệu đọc/ghi tuân thủ các bất biến cần thiết cho luồng đang phục vụ.

Đây thường là mốc dùng để đánh giá RTO, nếu định nghĩa RTO của tổ chức là thời gian để khôi phục dịch vụ đến mức phục vụ đã cam kết. Cần ghi rõ tiêu chí cụ thể và cửa sổ xác nhận ổn định. Một lần probe thành công hoặc một request đơn lẻ không đủ chứng minh dịch vụ đã phục hồi.

### 1.2. Hệ thống đã ổn định sau sự cố

Sau khi request mới hoạt động trở lại, hệ thống có thể vẫn ở trạng thái phục hồi chưa ổn định:

- Queue depth còn cao hoặc backlog tiếp tục tăng.
- Retry đang tạo thêm tải.
- Replica đang bắt kịp dữ liệu.
- Cache còn lạnh hoặc cần warm-up.
- Consumer, worker và batch chưa đạt tốc độ xử lý bình thường.
- Tài nguyên vẫn ở mức căng thẳng, circuit breaker còn mở hoặc connection pool chưa ổn định.
- Cảnh báo và telemetry chưa phản ánh đúng topology sau failover.

Hệ thống chỉ nên được xem là ổn định khi các chỉ số vận hành quan trọng đã trở lại vùng kiểm soát và không xuất hiện xu hướng suy giảm tiếp diễn. Mốc này thường muộn hơn thời điểm request mới bắt đầu thành công.

### 1.3. Dữ liệu và công việc tồn đọng đã được xử lý

Phục hồi hoàn toàn về mặt nghiệp vụ còn đòi hỏi xác minh:

- Message và job còn tồn trong queue đã được xử lý, chuyển vào dead-letter queue theo chính sách hoặc được xác định rõ là không cần xử lý.
- Giao dịch đã xác nhận không bị mất.
- Giao dịch có kết quả chưa xác định đã được tra cứu, replay hoặc đối soát.
- Dữ liệu giữa các replica đã hội tụ theo hợp đồng nhất quán.
- Không có bản ghi thiếu, trùng, sai thứ tự hoặc vi phạm ràng buộc.
- Checkpoint, offset và trạng thái job phản ánh đúng công việc đã hoàn tất.
- Các trường hợp cần sửa dữ liệu đã có kết quả và bằng chứng phê duyệt.

Mốc này có thể đến sau service recovery và system stabilization. Một số hệ thống có thể phục vụ request mới trong khi vẫn xử lý backlog cũ, nhưng chỉ được coi là phục hồi hoàn toàn khi backlog và dữ liệu còn tồn đã đạt tiêu chí được xác định trước.

### 1.4. Bảng trạng thái và bằng chứng

| Trạng thái | Điều kiện chính | Bằng chứng tiêu biểu |
|---|---|---|
| Phục vụ trở lại | Luồng thiết yếu hoạt động và SLI đạt ngưỡng | Probe nghiệp vụ, request success rate, p95/p99, dependency health |
| Ổn định vận hành | Tài nguyên, queue, retry và replication ở vùng kiểm soát | Queue trend, worker throughput, resource utilization, replication lag |
| Hoàn tất công việc tồn | Backlog đã xử lý hoặc có disposition hợp lệ; dữ liệu đã đối soát | Queue inventory, job ledger, transaction reconciliation, checkpoint |
| Phục hồi hoàn toàn | Tất cả tiêu chí phục vụ, ổn định và dữ liệu đều đạt | Bộ bằng chứng tổng hợp có timestamp, owner và tiêu chí chấp nhận |

Không phải hệ thống nào cũng cần đợi mọi queue bằng zero. Một queue có thể chứa công việc mới đang đến liên tục hoặc message được trì hoãn theo lịch. Điều cần chứng minh là backlog do sự cố đã được xử lý theo SLA, không còn phần tồn không xác định và tốc độ xử lý không thấp hơn tốc độ đến trong điều kiện vận hành bình thường.

## 2. Vì sao endpoint xanh chưa chứng minh phục hồi hoàn toàn?

Health check thường kiểm tra một phần nhỏ của hệ thống. Một endpoint có thể trả HTTP 200 trong khi:

- Consumer không đọc được message cũ.
- Job scheduler chưa chạy bù các lịch bị bỏ lỡ.
- Một phần dữ liệu đã commit ở database nhưng event tương ứng chưa được phát.
- Message đã được gửi nhưng consumer chưa ghi nhận kết quả.
- Replica đọc vẫn phục vụ dữ liệu cũ.
- Các giao dịch timeout ở client có thể đã commit nhưng chưa được đối soát.
- Dead-letter queue chứa công việc nghiệp vụ chưa xử lý.
- Một số tenant hoặc route vẫn bị lỗi dù probe tổng thể thành công.

Một phép kiểm tra end-to-end nên bao phủ các đường đi nghiệp vụ quan trọng. Ví dụ, với dịch vụ đơn hàng, không chỉ kiểm tra trang chủ hoặc API đọc danh sách; cần kiểm tra tạo đơn, xác nhận thanh toán, cập nhật tồn kho và phát sự kiện theo đúng hợp đồng.

Health check cũng cần phân biệt liveness và readiness. Liveness cho biết tiến trình còn hoạt động; readiness cho biết nó có thể nhận traffic. Cả hai vẫn có thể chưa phản ánh tình trạng backlog hoặc dữ liệu cần xử lý. Vì vậy, cần các kiểm tra riêng cho worker, queue, replica và trạng thái đối soát.

## 3. Xác định backlog và phân biệt các loại công việc tồn

### 3.1. Backlog là gì?

Backlog là công việc đã được tạo hoặc nhận nhưng chưa hoàn tất theo định nghĩa nghiệp vụ. Nó có thể nằm ở nhiều nơi:

- Message broker hoặc queue.
- Hàng đợi nội bộ trong ứng dụng.
- Bảng job trong database.
- Batch file chờ xử lý.
- Outbox chưa publish.
- Inbox hoặc bảng deduplication chưa hoàn tất.
- Dead-letter queue.
- Danh sách retry hoặc scheduled retry.
- Checkpoint stream chưa bắt kịp.
- Bản ghi reconciliation hoặc repair đang chờ.

Không nên chỉ dùng một con số queue depth để mô tả toàn bộ backlog. Một message có thể đã rời broker nhưng vẫn đang được xử lý trong worker; một job có thể nằm trong bảng database; một event có thể đã publish nhưng consumer chưa hoàn tất. Cần lập inventory theo từng nguồn công việc.

### 3.2. Phân loại công việc tồn

| Loại | Ví dụ | Cách xác minh |
|---|---|---|
| Chưa được nhận | Message còn trong queue | Queue depth, oldest message age, partition offset |
| Đã nhận, đang xử lý | Worker đang thực hiện job | In-flight count, lease, heartbeat, job state |
| Đã xử lý nhưng chưa xác nhận | Consumer ghi dữ liệu nhưng chưa ack | Transaction ledger, message redelivery, idempotency record |
| Đã thất bại và chờ retry | Job retry theo lịch | Retry count, next attempt, last error |
| Không thể xử lý tự động | Message trong DLQ | DLQ inventory, reason, owner và disposition |
| Đã hoàn tất kỹ thuật, chưa hoàn tất nghiệp vụ | Event đã phát nhưng đối soát chưa xong | Business transaction status và reconciliation |
| Bị bỏ qua có chủ đích | Công việc hết hạn hoặc không còn hợp lệ | Policy, audit record và bằng chứng phê duyệt |

Mỗi mục tồn phải có trạng thái và cách xử lý rõ. Không được coi message trong DLQ là đã hoàn tất chỉ vì consumer chính không còn thấy nó trong queue. Cũng không được xóa backlog để làm dashboard xanh nếu chưa xác định tác động nghiệp vụ và có bằng chứng xử lý hợp lệ.

### 3.3. Đo kích thước, tuổi và tốc độ backlog

Các số đo hữu ích:

- **Queue depth:** số công việc đang chờ.
- **Oldest message age:** tuổi của công việc cũ nhất chưa hoàn tất.
- **Arrival rate:** tốc độ công việc mới đến.
- **Completion rate:** tốc độ công việc được hoàn tất.
- **Retry rate:** tốc độ công việc được đưa lại vào xử lý.
- **In-flight count:** số công việc đang xử lý.
- **DLQ count:** số công việc đã chuyển sang hàng đợi lỗi.
- **Backlog growth:** mức thay đổi backlog trong một khoảng thời gian.
- **Drain rate:** tốc độ giảm backlog sau khi trừ lượng công việc mới đến.

Nếu backlog là B, tốc độ đến là lambda và tốc độ hoàn tất là mu, trong một khoảng thời gian ngắn có thể ước lượng:

\[
\Delta B \approx (\lambda - \mu)\Delta t
\]

Nếu mu lớn hơn lambda, backlog có xu hướng giảm. Nếu mu nhỏ hơn hoặc bằng lambda, backlog không thể được xử lý hết trong khi tải tiếp tục như vậy.

Với điều kiện tốc độ đến và hoàn tất tương đối ổn định, thời gian drain gần đúng khi không có công việc mới là:

\[
T_{\text{drain}} \approx \frac{B}{\mu}
\]

Khi vẫn có công việc mới đến và mu lớn hơn lambda:

\[
T_{\text{drain}} \approx \frac{B}{\mu-\lambda}
\]

Đây là ước lượng đơn giản. Nó không tính đến kích thước công việc khác nhau, retry, partition skew, giới hạn dependency hoặc biến động tải. Phải đo drain rate thực tế và cập nhật dự báo khi điều kiện thay đổi.

Ví dụ, backlog có 120.000 message, consumer hoàn tất 900 message/giây và có 300 message/giây mới đến. Tốc độ giảm ròng là 600 message/giây; thời gian drain ước lượng khoảng 200 giây nếu các tốc độ giữ ổn định. Nếu consumer chỉ hoàn tất 250 message/giây, backlog vẫn tăng 50 message/giây dù dịch vụ đã nhận request mới bình thường.

### 3.4. Backlog có thể chứa công việc hết hạn hoặc không còn hợp lệ

Không phải mọi message cũ đều cần replay. Một thông báo giá tạm thời có thể hết hạn; một job tạo báo cáo có thể đã được thay thế; một sự kiện thanh toán hoặc cập nhật tồn kho có thể vẫn bắt buộc phải xử lý.

Đối với mỗi loại công việc, định nghĩa:

- TTL hoặc deadline.
- Có được phép bỏ qua sau khi hết hạn không?
- Có thể gộp nhiều công việc thành một không?
- Có cần thứ tự xử lý không?
- Có thể replay an toàn không?
- Có cần phê duyệt thủ công không?
- Nguồn dữ liệu nào xác nhận trạng thái cuối cùng?

Chính sách hết hạn phải dựa trên nghiệp vụ. Xóa message cũ theo tuổi mà không kiểm tra loại công việc có thể làm mất giao dịch cần hoàn tất.

## 4. Xác minh dữ liệu sau phục hồi

### 4.1. Đối soát từ nguồn có thẩm quyền

Đối soát là quá trình so sánh các nguồn dữ liệu hoặc trạng thái để xác định bản ghi nào thiếu, trùng, sai hoặc chưa rõ kết quả. Không nên dùng log ứng dụng làm nguồn sự thật duy nhất. Log có thể bị mất, trùng hoặc đến trễ.

Chọn nguồn có thẩm quyền theo từng nghiệp vụ:

- Database chính hoặc ledger cho trạng thái giao dịch.
- Broker offset hoặc event log cho vị trí sự kiện đã xử lý.
- Hệ thống thanh toán bên ngoài cho kết quả charge/refund.
- Inventory ledger cho số lượng tồn kho.
- Job ledger hoặc checkpoint cho tiến độ batch.
- Outbox/inbox cho trạng thái phát và nhận event.

Đối chiếu bằng business key, transaction ID, event ID, idempotency key, version và timestamp. Không chỉ so tổng số bản ghi; hai tập dữ liệu có cùng số lượng vẫn có thể chứa bản ghi khác nhau.

### 4.2. Phân loại kết quả giao dịch

Sau sự cố, giao dịch thường thuộc một trong các nhóm:

1. **Đã xác nhận hoàn tất:** có bằng chứng commit và kết quả nghiệp vụ cuối.
2. **Chưa bắt đầu:** không có tác dụng nghiệp vụ, có thể xử lý lại nếu còn hợp lệ.
3. **Đang xử lý hoặc chưa rõ kết quả:** cần truy vấn nguồn có thẩm quyền trước khi retry.
4. **Đã commit nhưng thiếu bước tiếp theo:** ví dụ database đã ghi nhưng outbox chưa publish.
5. **Đã thực hiện tác dụng phụ nhưng thiếu acknowledgment:** ví dụ cổng thanh toán đã charge nhưng ứng dụng chưa nhận phản hồi.
6. **Thất bại vĩnh viễn hoặc không còn hợp lệ:** cần disposition theo chính sách và lưu audit.

Nhóm “chưa rõ kết quả” đặc biệt quan trọng. Nếu tự động retry một giao dịch đã commit nhưng response bị mất, hệ thống có thể tạo tác dụng phụ lần hai. Nếu bỏ qua một giao dịch chưa commit, nghiệp vụ có thể bị thiếu. Cần truy vấn trạng thái hoặc dùng idempotency key trước khi quyết định.

### 4.3. Kiểm tra bất biến nghiệp vụ

Tập hợp các bất biến cần kiểm tra sau restore, failover hoặc replay:

- Một payment operation không bị charge hai lần.
- Tổng debit và credit trong một giao dịch cân bằng.
- Đơn hàng PAID có bằng chứng thanh toán tương ứng.
- Tồn kho không âm nếu nghiệp vụ không cho phép.
- Mỗi business key có số thực thể đúng theo quy tắc.
- Event không bị bỏ sót hoặc áp dụng lặp.
- Quan hệ khóa ngoại và tham chiếu không bị đứt.
- Version hoặc sequence không bị lùi.
- Checkpoint không vượt quá phần dữ liệu đã xử lý bền vững.
- Các replica hội tụ theo giới hạn nhất quán đã định.

Một kiểm tra tổng số có thể phát hiện thiếu hụt lớn nhưng không phát hiện bản ghi trùng và bản ghi thiếu bù trừ nhau. Nên dùng danh sách ID hoặc checksum theo partition/range, sau đó drill down vào các nhóm sai lệch.

### 4.4. Xử lý sai lệch và repair

Khi phát hiện sai lệch, phân loại:

- Có thể replay tự động an toàn.
- Có thể tái tạo từ nguồn dữ liệu có thẩm quyền.
- Cần sửa thủ công với phê duyệt.
- Cần hoàn tác hoặc bù trừ nghiệp vụ.
- Không thể xác định và cần điều tra thêm.

Mỗi repair cần có kế hoạch trước khi chạy: tập bản ghi mục tiêu, điều kiện chọn, thao tác dự kiến, idempotency, cách rollback hoặc bù trừ, người phê duyệt và phép đối soát sau khi thực hiện.

Không chạy script sửa dữ liệu diện rộng chỉ để giảm số lượng backlog. Trước tiên hãy thử trên bản sao hoặc tập dữ liệu giới hạn, lưu snapshot cần thiết, kiểm tra tác động và xác nhận kết quả.

## 5. Phân biệt RTO, RPO và thời gian xử lý backlog

### 5.1. RTO không nhất thiết bằng thời gian drain backlog

RTO là mục tiêu về thời gian khôi phục dịch vụ sau gián đoạn. Điểm kết thúc cần được định nghĩa theo khả năng phục vụ thực tế, chẳng hạn luồng nghiệp vụ thiết yếu hoạt động và SLI trở lại ngưỡng.

Nếu dịch vụ có thể phục vụ request mới an toàn trong khi worker xử lý backlog cũ, RTO có thể đạt trước khi backlog bằng zero. Tuy nhiên, backlog vẫn cần một mục tiêu riêng như thời gian drain tối đa, oldest message age hoặc SLA xử lý giao dịch. Nếu backlog chặn giao dịch thiết yếu hoặc làm dữ liệu chưa nhất quán, dịch vụ chưa thể được coi là phục hồi theo tiêu chí đó.

Vì vậy, báo cáo nên nêu riêng:

- Thời điểm dịch vụ đạt tiêu chí phục vụ.
- Thời điểm hệ thống ổn định vận hành.
- Thời điểm backlog sự cố được xử lý hoặc có disposition hợp lệ.
- Thời điểm đối soát dữ liệu hoàn tất.

### 5.2. RPO không phải số message còn trong queue

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng thời gian dữ liệu. Queue depth không cho biết dữ liệu đã mất bao nhiêu. Một queue có 10.000 message có thể chỉ là backlog chưa xử lý; một queue rỗng cũng không chứng minh không có message bị mất.

Để xác minh RPO:

1. Xác định các giao dịch đã được xác nhận trước sự cố.
2. Ghi nhận timestamp hoặc sequence của giao dịch cuối cùng được xác nhận.
3. Sau recovery, truy vấn nguồn dữ liệu có thẩm quyền.
4. Đối chiếu giao dịch đã xác nhận với dữ liệu còn tồn tại.
5. Xác định khoảng thời gian hoặc sequence bị mất.
6. Phân biệt giao dịch chưa xác nhận với giao dịch đã xác nhận nhưng bị mất.

Nếu không có bằng chứng xác định giao dịch đã được xác nhận, hãy ghi là trạng thái chưa xác định thay vì tự động tính là mất hoặc thành công.

### 5.3. Mục tiêu bổ sung cho backlog

Ngoài RTO/RPO, có thể đặt các tiêu chí:

- Backlog do sự cố được drain trong thời gian tối đa.
- Oldest message age không vượt SLA.
- DLQ không còn mục chưa có owner hoặc disposition.
- Tỷ lệ retry giảm về mức bình thường.
- Replica lag trở về ngưỡng.
- Job bị bỏ lỡ được chạy bù hoặc xác định không còn cần thiết.
- Tất cả giao dịch thuộc phạm vi sự cố có trạng thái cuối được đối soát.

Các mục tiêu này không thay thế RTO/RPO. Chúng mô tả phần hoàn tất công việc và dữ liệu sau khi dịch vụ đã phục vụ trở lại.

## 6. Xác định tiêu chí “hoàn tất” cho từng loại thành phần

| Thành phần | Phục vụ trở lại | Ổn định | Hoàn tất sau sự cố |
|---|---|---|---|
| API | Request mới đạt SLI | Latency, error rate và dependency ổn định | Request không xác định đã được tra cứu; giao dịch được đối soát |
| Message broker | Producer/consumer kết nối lại | Throughput và replication bình thường | Backlog sự cố được xử lý; DLQ có disposition |
| Database | Read/write đạt tiêu chí | Replication, connection và tài nguyên ổn định | Transaction, sequence và bất biến dữ liệu được đối soát |
| Batch scheduler | Job mới chạy được | Lịch chạy và thời lượng trở về bình thường | Job bị bỏ lỡ được chạy bù hoặc loại bỏ hợp lệ |
| Object storage | Đọc/ghi object mới hoạt động | Replication và request rate ổn định | Object thiếu/trùng được xác minh; manifest/checksum đạt |
| Search/index | Query hoạt động | Indexing lag giảm | Index bắt kịp nguồn dữ liệu và kết quả truy vấn được kiểm tra |
| Payment integration | Request mới kết nối được | Timeout/retry ở mức kiểm soát | Giao dịch không rõ kết quả được đối chiếu với nhà cung cấp |
| Cache | Cache phục vụ request | Hit rate và warm-up ổn định | Cache được làm mới theo nguồn có thẩm quyền; không còn stale state nguy hiểm |

Không áp dụng cùng một tiêu chí “queue bằng zero” cho mọi thành phần. Với event stream liên tục, luôn có thể có message mới. Tiêu chí nên tập trung vào lag, tuổi message, tốc độ drain và việc không còn tồn đọng thuộc đợt sự cố.

## 7. Thiết kế kiểm thử phục hồi và xử lý backlog

### Bước 1: Ghi nhận trạng thái trước sự cố

Tạo dữ liệu thử có định danh rõ. Ghi queue depth, offsets, checkpoint, job state, số giao dịch, replication lag và các bất biến nghiệp vụ. Nếu không có baseline, rất khó xác định phần nào là backlog mới do sự cố.

### Bước 2: Tạo sự cố có thể tái lập

Chọn một fault phù hợp: dừng worker, làm mất kết nối broker, failover database, restart vùng hoặc làm chậm dependency. Ghi thời điểm bắt đầu và loại fault. Trong thời gian sự cố, tạo workload có request đã xác nhận, request timeout và message đang xử lý để kiểm tra các trạng thái khác nhau.

### Bước 3: Phục hồi khả năng phục vụ

Khôi phục dependency, chuyển traffic hoặc khởi động thành phần theo runbook. Đo thời điểm service đạt tiêu chí SLI đã định. Không dừng ghi nhận ở thời điểm process online; chạy các probe nghiệp vụ và kiểm tra dữ liệu thiết yếu.

### Bước 4: Lập inventory backlog

Thu thập backlog ở tất cả nguồn: broker, job table, retry store, outbox, inbox, DLQ, batch scheduler và các tác vụ thủ công. Ghi số lượng, tuổi, loại công việc, trạng thái, owner và deadline.

### Bước 5: Xác định cách xử lý từng nhóm

Phân loại replay, retry, resume, reconcile, repair, expire hoặc discard theo chính sách. Xác định nhóm nào có thể xử lý tự động, nhóm nào cần phê duyệt và nhóm nào phải truy vấn nguồn bên ngoài.

### Bước 6: Xử lý có kiểm soát

Tăng consumer hoặc worker theo capacity của dependency. Dùng rate limit, concurrency cap và retry backoff để tránh làm quá tải hệ thống vừa phục hồi. Theo dõi tốc độ đến và hoàn tất; nếu backlog tăng trở lại, dừng tăng tốc và tìm nguyên nhân.

### Bước 7: Đối soát sau xử lý

Kiểm tra business key, transaction ID, event ID, checkpoint, số bản ghi và các bất biến. Xác minh không mất, không trùng và không sai thứ tự ngoài quy tắc đã chấp nhận. Các mục không thể tự động giải quyết phải có disposition, owner và thời hạn.

### Bước 8: Xác nhận phục hồi hoàn toàn

Chỉ xác nhận hoàn tất khi:

- SLI phục vụ đạt tiêu chí trong cửa sổ ổn định.
- Hệ thống không còn xu hướng tài nguyên hoặc queue suy giảm.
- Backlog thuộc sự cố đã được xử lý hoặc có disposition hợp lệ.
- DLQ và retry store đã được kiểm tra.
- Dữ liệu và giao dịch đã được đối soát.
- Các sai lệch còn lại được định lượng, có owner và được chấp nhận theo quy trình.
- Bằng chứng và timestamp đủ để người khác kiểm tra lại.

## 8. Ví dụ: dịch vụ đơn hàng sau khi database failover

Một dịch vụ đơn hàng gặp sự cố database. Sau failover, API bắt đầu trả thành công trở lại. Tuy nhiên, trong thời gian gián đoạn:

- 8.000 message OrderCreated còn trong broker.
- 600 message đã được consumer nhận nhưng chưa ack.
- 120 giao dịch thanh toán timeout ở phía ứng dụng.
- 35 job đối soát theo lịch bị bỏ lỡ.
- Replica read-only còn lag so với primary mới.

Nếu chỉ nhìn API success rate, nhóm vận hành có thể kết luận dịch vụ đã phục hồi. Nhưng vẫn còn nhiều công việc cần xử lý.

Một kế hoạch đánh giá có thể chia mốc:

| Mốc | Điều kiện | Bằng chứng |
|---|---|---|
| T1: Service recovery | API tạo/đọc đơn hàng đạt SLI; database primary sẵn sàng | Probe nghiệp vụ, p99, error rate |
| T2: Operational stabilization | Replica lag và resource pressure trở về ngưỡng; retry không tăng | Replication lag, CPU, queue trend, retry rate |
| T3: Backlog completion | Message và job thuộc sự cố được xử lý hoặc có disposition | Broker inventory, job ledger, DLQ |
| T4: Data reconciliation | 120 thanh toán timeout được đối chiếu; đơn hàng và payment record nhất quán | Payment provider reference, transaction ledger, business key |

Giả sử API đạt tiêu chí phục vụ sau 90 giây. Replica bắt kịp sau 7 phút. Backlog message được drain sau 14 phút. Các giao dịch thanh toán chưa rõ kết quả cần đối chiếu và hoàn tất sau 35 phút. Báo cáo nên ghi RTO theo định nghĩa service recovery là 90 giây, thời gian ổn định là 7 phút, thời gian drain backlog là 14 phút và thời điểm hoàn tất reconciliation là 35 phút.

Nếu một trong 120 giao dịch đã được charge nhưng đơn hàng không được cập nhật, phải xử lý theo quy trình reconciliation hoặc bù trừ. Không được gửi lại charge chỉ vì ứng dụng không thấy response ban đầu. Nếu giao dịch được xác định chưa charge, có thể retry theo idempotency key hoặc quy trình đã định.

Kết luận “phục hồi hoàn toàn sau 35 phút” chỉ hợp lệ nếu các nhóm dữ liệu đã được đối soát và mọi mục còn lại có disposition được chấp nhận. Nếu còn 2 message trong DLQ chưa rõ tác động, trạng thái phải được báo là còn việc cần xử lý, dù số lượng nhỏ.

## 9. Cách báo cáo trạng thái và mức độ hoàn tất

Một báo cáo nên tách rõ các mốc, tránh dùng một nhãn “recovered” cho mọi giai đoạn.

### 9.1. Các nhãn trạng thái gợi ý

| Nhãn | Ý nghĩa |
|---|---|
| SERVICE_RESTORED | Luồng phục vụ thiết yếu đã đạt tiêu chí |
| OPERATIONALLY_STABLE | Tài nguyên, queue, retry và dependency đã ổn định |
| BACKLOG_RECONCILED | Backlog thuộc sự cố đã được xử lý hoặc có disposition hợp lệ |
| DATA_RECONCILED | Giao dịch và dữ liệu thuộc phạm vi đã được đối soát |
| FULLY_RECOVERED | Tất cả tiêu chí phục vụ, ổn định và dữ liệu đều đạt |
| RECOVERY_INCOMPLETE | Còn backlog, sai lệch hoặc trạng thái chưa xác định vượt tiêu chí chấp nhận |

Các nhãn trên là cách tổ chức báo cáo; tên trạng thái thực tế cần phù hợp với hệ thống và quy trình vận hành. Không đánh dấu FULLY_RECOVERED nếu còn công việc quan trọng chưa có owner hoặc dữ liệu chưa rõ kết quả.

### 9.2. Ghi thời gian theo từng giai đoạn

Ghi tối thiểu:

- Thời điểm sự cố bắt đầu.
- Thời điểm phát hiện và bắt đầu khôi phục.
- Thời điểm dịch vụ đạt SLI phục vụ.
- Thời điểm hệ thống đạt trạng thái ổn định.
- Thời điểm backlog sự cố được drain hoặc phân loại xong.
- Thời điểm đối soát dữ liệu hoàn tất.
- Thời điểm đóng các repair action còn lại.

Định nghĩa rõ đồng hồ dùng UTC hay múi giờ nghiệp vụ, cách xử lý clock skew và nguồn timestamp. Nếu một bước diễn ra song song, ghi thời điểm bắt đầu/kết thúc thực tế thay vì cộng thời lượng các bước như thể chúng tuần tự.

### 9.3. Nêu phần chưa hoàn tất

Nếu chưa thể xác nhận phục hồi hoàn toàn, báo cáo phải ghi:

- Số lượng và loại công việc còn tồn.
- Tuổi của mục cũ nhất và deadline.
- Dữ liệu hoặc giao dịch chưa xác định.
- Rủi ro nếu tiếp tục phục vụ trong trạng thái hiện tại.
- Owner chịu trách nhiệm và bước tiếp theo.
- Điều kiện để chuyển sang trạng thái hoàn tất.

Không che giấu sai lệch bằng cách chỉ báo cáo số backlog tổng. Một message thanh toán chưa xác định có thể quan trọng hơn hàng nghìn thông báo không thiết yếu.

## 10. Các lỗi đánh giá thường gặp

- **Đồng nhất endpoint xanh với phục hồi hoàn toàn:** health check không kiểm tra mọi queue, job và bất biến dữ liệu.
- **Chỉ nhìn queue depth:** bỏ qua in-flight, retry store, outbox, DLQ và job table.
- **Cho rằng queue zero là đủ:** công việc có thể đã bị drop, hết hạn sai hoặc chuyển sang nơi khác.
- **Replay mọi message:** có thể tạo tác dụng phụ trùng hoặc xử lý công việc hết hạn.
- **Retry giao dịch chưa rõ kết quả:** có thể charge, tạo đơn hoặc phát event hai lần.
- **Bỏ qua DLQ:** công việc bị chuyển sang queue lỗi nhưng chưa có quyết định nghiệp vụ.
- **Không kiểm tra checkpoint:** consumer có thể báo đã xử lý nhưng checkpoint vượt dữ liệu bền vững hoặc bị lùi.
- **Chỉ so tổng số bản ghi:** bản ghi thiếu và trùng có thể bù trừ về số lượng.
- **Dùng RTO để mô tả toàn bộ công việc còn lại:** làm mờ khác biệt giữa service recovery và backlog completion.
- **Không có deadline cho backlog:** hệ thống có thể duy trì backlog vô thời hạn mà không bị cảnh báo.
- **Mở worker tối đa ngay sau sự cố:** làm dependency vừa phục hồi quá tải lần nữa.
- **Đóng incident trước khi reconciliation xong:** khiến giao dịch chưa rõ kết quả không có người theo dõi.

## 11. Checklist cho báo cáo phục hồi

| Nhóm | Câu hỏi xác minh |
|---|---|
| Service recovery | Luồng nghiệp vụ thiết yếu đã đạt SLI/SLO và giữ ổn định trong cửa sổ xác nhận chưa? |
| System stability | CPU, memory, connection, dependency, retry và replication đã về vùng kiểm soát chưa? |
| Backlog inventory | Đã kiểm tra broker, job table, retry store, outbox, inbox, DLQ và in-flight chưa? |
| Backlog age | Oldest message age và deadline của công việc tồn có nằm trong SLA không? |
| Drain capacity | Completion rate có lớn hơn arrival rate đủ lâu để backlog giảm không? |
| Transaction status | Giao dịch đã xác nhận, chưa bắt đầu và chưa rõ kết quả đã được phân loại chưa? |
| Data integrity | Có đối soát ID, version, quan hệ, checksum và bất biến nghiệp vụ không? |
| Replay/repair | Mỗi nhóm công việc có chính sách retry, replay, repair, expire hoặc disposition rõ không? |
| RTO/RPO | Mốc phục vụ và dữ liệu đã được đo riêng theo định nghĩa chưa? |
| DLQ | Mọi mục quan trọng có owner, nguyên nhân và quyết định xử lý chưa? |
| Evidence | Timestamp, nguồn dữ liệu, query, số lượng trước/sau và người xác nhận đã được lưu chưa? |
| Closure | Còn sai lệch hoặc công việc chưa có disposition nào trước khi đóng incident không? |

## 12. Mẫu kết luận

**Sự cố và phạm vi:** [dịch vụ, vùng, thời điểm, dependency và loại dữ liệu bị ảnh hưởng].

**Service recovery:** [thời điểm đạt tiêu chí, SLI/SLO và cửa sổ xác nhận].

**Operational stabilization:** [thời điểm queue, retry, tài nguyên và replication trở về vùng kiểm soát].

**Backlog:** [nguồn, số lượng, tuổi lớn nhất, arrival/completion rate, số đã xử lý, DLQ và disposition].

**Data reconciliation:** [số giao dịch đã xác nhận, chưa rõ kết quả, mất/trùng/sai và kết quả repair].

**RTO/RPO:** [định nghĩa mốc, kết quả thực tế và mục tiêu].

**Trạng thái cuối:** [SERVICE_RESTORED, OPERATIONALLY_STABLE, BACKLOG_RECONCILED, DATA_RECONCILED hoặc FULLY_RECOVERED].

**Việc còn lại:** [owner, deadline, rủi ro và điều kiện hoàn tất].

**Bằng chứng:** [dashboard, query, transaction ID, queue inventory, audit và timestamp].

Một kết luận có thể nói “dịch vụ đã phục hồi và đang xử lý backlog” nếu request mới đã đạt tiêu chí nhưng công việc tồn chưa hoàn tất. Chỉ dùng “phục hồi hoàn toàn” khi các tiêu chí dữ liệu và backlog đã được xác minh hoặc mọi mục còn lại đã có disposition được chấp nhận theo chính sách.

## 13. Ghi nhớ

Phục hồi dịch vụ, ổn định vận hành và hoàn tất backlog/dữ liệu là các mốc khác nhau. RTO thường đo thời gian đưa dịch vụ trở lại mức phục vụ đã định; backlog drain và reconciliation cần mục tiêu cùng bằng chứng riêng. Queue depth bằng zero không tự chứng minh không mất dữ liệu, và endpoint xanh không chứng minh mọi giao dịch đã hoàn tất.

Để kết luận chính xác, cần lập inventory ở mọi nơi công việc có thể tồn, đo tuổi và tốc độ xử lý, phân loại giao dịch đã xác nhận hoặc chưa rõ kết quả, đối soát từ nguồn có thẩm quyền và kiểm tra các bất biến nghiệp vụ. Báo cáo phải nêu riêng thời điểm service recovery, system stabilization, backlog completion và data reconciliation. Khi các mốc này có tiêu chí, owner và bằng chứng rõ ràng, đội vận hành mới biết dịch vụ đang phục vụ trở lại hay đã thực sự phục hồi hoàn toàn.
