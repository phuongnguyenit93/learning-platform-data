# Xác minh phục hồi sau khi phụ thuộc hoạt động trở lại

Một dependency báo trạng thái healthy trở lại chưa có nghĩa dịch vụ phụ thuộc đã phục hồi hoàn toàn. Database có thể đã nhận kết nối nhưng replica chưa đồng bộ; broker có thể nhận message mới nhưng consumer vẫn bị kẹt ở offset cũ; API provider có thể trả HTTP 200 nhưng vẫn giới hạn tốc độ; DNS đã cập nhật nhưng một số process còn giữ cache cũ. Nếu mở toàn bộ traffic ngay khi thấy một tín hiệu xanh, hệ thống có thể gặp đợt lỗi thứ hai do retry đồng loạt, backlog quá lớn, connection pool cũ hoặc dữ liệu chưa nhất quán.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, xác minh phục hồi sau khi dependency hoạt động trở lại là một phần của việc chứng minh dịch vụ có thể chịu lỗi và quay về trạng thái vận hành an toàn. Module tập trung vào quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy nhóm cần có bằng chứng cho thấy dependency đã thực sự đáp ứng hợp đồng, ứng dụng đã kết nối lại đúng cách, công việc tồn đọng được xử lý có kiểm soát và hành vi người dùng đã ổn định. Operational Readiness Review (ORR) cần xác nhận các bước kiểm tra, người ra quyết định và điều kiện kết thúc phục hồi đã được chuẩn bị trước production.

Phục hồi là một quy trình có các giai đoạn và tiêu chí rõ ràng. Nhóm cần phân biệt **dependency đã reachable**, **dependency đã sẵn sàng phục vụ**, **ứng dụng đã kết nối và xử lý đúng**, **backlog đã trở về mức kiểm soát** và **dịch vụ đã đạt lại mục tiêu chất lượng**. Những trạng thái này có thể xảy ra ở các thời điểm khác nhau.

## 1. Phân biệt dependency trở lại và dịch vụ đã phục hồi

### 1.1. Các mức phục hồi

Một dependency thường đi qua nhiều trạng thái sau sự cố:

| Trạng thái | Ý nghĩa | Bằng chứng điển hình |
|---|---|---|
| Unavailable | Không thể truy cập hoặc không đáp ứng chức năng cần thiết | Timeout, connection refused, health check fail |
| Reachable | Có thể thiết lập kết nối đến endpoint | DNS resolve, TCP connect hoặc TLS handshake thành công |
| Protocol-ready | Giao thức và xác thực hoạt động | API health response, DB login, broker metadata/auth thành công |
| Functionally-ready | Thao tác đại diện hoàn tất đúng hợp đồng | Read/write test, publish/consume test, truy vấn đúng dữ liệu |
| Stable under load | Dependency xử lý được tải tăng dần trong giới hạn | Latency, error rate, saturation và quota ổn định |
| Application-recovered | Các workload đã kết nối lại và hoàn tất công việc cần thiết | Pool healthy, consumer active, workflow tiến triển |
| Service-recovered | Hành vi người dùng đạt lại tiêu chí chất lượng | SLI/SLO phục hồi, backlog và lỗi tồn đọng được kiểm soát |

Không nên chuyển thẳng từ `Unavailable` sang `Service-recovered` chỉ dựa trên một ping hoặc health endpoint. Health endpoint có thể chỉ xác nhận process của dependency đang chạy, trong khi thao tác nghiệp vụ vẫn lỗi do database recovery, quota, permission hoặc dữ liệu chưa sẵn sàng.

### 1.2. Các chiều cần xác minh

Phục hồi cần được kiểm tra trên nhiều chiều:

- **Kết nối:** DNS, route, TCP/UDP, TLS, proxy, private endpoint và connection pool.
- **Danh tính và quyền:** credential, token, certificate, IAM/ACL và authorization policy.
- **Chức năng:** thao tác đọc/ghi, publish/consume, API contract và kết quả nghiệp vụ.
- **Dữ liệu:** tính nhất quán, replication, durability, thứ tự sự kiện và đối soát.
- **Năng lực:** throughput, latency, quota, connection limit, CPU, memory và I/O.
- **Tiến độ công việc:** queue lag, oldest message age, retry, DLQ và workflow đang mắc kẹt.
- **Trải nghiệm người dùng:** success rate, latency, freshness và completion deadline.
- **Khả năng vận hành:** dashboard, alert, runbook, on-call và escalation hoạt động.

### 1.3. Phục hồi phải có phạm vi

Xác định dependency nào gặp sự cố, service nào bị ảnh hưởng, region/zone/tenant nào liên quan và hành vi nghiệp vụ nào bị gián đoạn. Một provider có thể phục hồi ở một region nhưng vẫn lỗi ở region khác; một database primary có thể hoạt động trong khi replica đọc chưa theo kịp. Phạm vi kiểm tra cần bao phủ đúng các đường đi đã bị ảnh hưởng và những dependency phụ thuộc tiếp theo.

Không giả định mọi thành phần đều cần được kiểm tra lại như nhau. Ưu tiên luồng quan trọng, dữ liệu có nguy cơ sai lệch và công việc đã bị trì hoãn. Ghi rõ những phần không nằm trong phạm vi và lý do.

## 2. Thiết lập trạng thái và quyền quyết định phục hồi

### 2.1. Trạng thái phục hồi tham khảo

Một state model đơn giản giúp người trực biết hệ thống đang ở giai đoạn nào và hành động nào được phép.

```mermaid
stateDiagram-v2
    [*] --> DEGRADED
    DEGRADED --> DEPENDENCY_RETURNING: dependency báo phục hồi
    DEPENDENCY_RETURNING --> VALIDATING: kiểm tra kết nối và hợp đồng
    VALIDATING --> CONTROLLED_RESUME: các kiểm tra bắt buộc đạt
    VALIDATING --> DEGRADED: kiểm tra thất bại
    CONTROLLED_RESUME --> DRAINING: mở traffic/công việc theo từng bước
    DRAINING --> STABILIZING: backlog và retry được kiểm soát
    DRAINING --> DEGRADED: lỗi hoặc saturation tái diễn
    STABILIZING --> RECOVERED: đạt tiêu chí ổn định
    STABILIZING --> DEGRADED: SLI xấu đi hoặc dependency lỗi lại
    RECOVERED --> [*]
```

Tên trạng thái có thể khác theo tổ chức. Điều quan trọng là mỗi transition có điều kiện, người xác nhận và hành động được phép. Không để automation tự mở toàn bộ traffic chỉ vì một dependency health check chuyển sang healthy nếu chưa có kiểm tra chức năng và capacity.

### 2.2. Vai trò trong quá trình phục hồi

| Vai trò | Trách nhiệm |
|---|---|
| Incident Commander | Điều phối sự cố, xác nhận mức độ, phân công và quyết định chuyển giai đoạn theo thẩm quyền |
| Dependency Owner | Xác nhận nguyên nhân, trạng thái, giới hạn và khả năng phục vụ của dependency |
| Service Owner | Xác nhận hành vi dịch vụ, rủi ro nghiệp vụ và tiêu chí phục hồi |
| SRE/Operations | Theo dõi telemetry, điều tiết traffic, queue, retry và kiểm tra ổn định |
| Data Owner/DBA | Xác minh tính nhất quán, replication, backup/restore và reconciliation |
| Security/Identity Owner | Xác nhận credential, certificate, token, policy và quyền truy cập |
| Communications Lead | Cập nhật trạng thái cho nhóm liên quan và người dùng theo quy trình |
| Release/Change Manager | Ghi nhận thay đổi khẩn cấp, rollback và quyết định đóng thay đổi |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng quyền quyết định cần được chỉ rõ. Dependency Owner có thể xác nhận hệ thống của họ đã hoạt động; Service Owner vẫn cần xác minh dịch vụ sử dụng dependency đó đã phục hồi.

### 2.3. Xác định điều kiện chuyển giai đoạn

Trước khi sự cố xảy ra, hãy định nghĩa:

- Ai được phép bắt đầu controlled resume.
- Các kiểm tra bắt buộc trước khi mở traffic.
- Tỷ lệ hoặc mức concurrency ban đầu được phép.
- Tín hiệu nào buộc phải dừng hoặc quay lại trạng thái degraded.
- Ai được phép chạy replay, retry, reconciliation hoặc thao tác dữ liệu.
- Thời gian quan sát tối thiểu và số chu kỳ công việc cần theo dõi.
- Điều kiện để đóng incident và chuyển sang vận hành thường lệ.

Nếu không có người có thẩm quyền xác nhận, giữ trạng thái phục hồi ở mức kiểm soát hiện tại và escalation theo incident process. Không coi im lặng là phê duyệt.

## 3. Chuẩn bị trước khi dependency hoạt động trở lại

Phục hồi hiệu quả bắt đầu từ lúc dependency còn đang lỗi. Trong giai đoạn degraded, nhóm cần bảo toàn thông tin và ngăn hệ thống tạo thêm công việc không thể xử lý.

Các bước chuẩn bị:

1. Xác định dependency, endpoint, region và các service bị ảnh hưởng.
2. Ghi thời điểm lỗi bắt đầu, thời điểm cuối cùng có kết quả tốt và phạm vi request/job bị ảnh hưởng.
3. Kiểm tra retry policy, circuit breaker, queue, DLQ và các thao tác đã có kết quả không chắc chắn.
4. Giới hạn hoặc tạm dừng workload không thiết yếu nếu chúng làm tăng backlog hoặc gây thêm tải.
5. Bảo toàn event, request ID, transaction ID, offset, checkpoint và log cần cho đối soát.
6. Xác định dữ liệu nào có thể bị thiếu, trùng, đến muộn hoặc sai thứ tự.
7. Chuẩn bị synthetic test hoặc thao tác kiểm tra an toàn, không tạo side effect thật.
8. Kiểm tra năng lực dự phòng của dependency và ứng dụng trước khi khôi phục traffic.
9. Chuẩn bị dashboard, alert, runbook và người trực trong giai đoạn controlled resume.
10. Thống nhất tiêu chí dừng nếu dependency lỗi trở lại hoặc backlog không giảm.

Nếu có thể, tạm ngừng retry tự động hoặc giảm retry rate trong lúc dependency chưa sẵn sàng. Khi dependency trở lại, không để hàng loạt client cùng retry tức thời. Giữ nguyên dữ liệu cần xử lý và sử dụng cơ chế replay có kiểm soát sau khi xác minh.

## 4. Kiểm tra dependency đã thực sự sẵn sàng

### 4.1. Kiểm tra từ lớp mạng đến chức năng

Thực hiện kiểm tra theo thứ tự từ cơ bản đến nghiệp vụ:

| Lớp | Kiểm tra | Câu hỏi cần trả lời |
|---|---|---|
| DNS/service discovery | Resolve hostname và endpoint | Tên có trỏ đến endpoint/region đúng không? |
| Routing/network | Route, firewall, private endpoint, VPN | Có đường đi ổn định từ đúng workload không? |
| Transport | TCP/UDP connect và socket behavior | Có thể thiết lập kết nối không? |
| TLS | Handshake, certificate, hostname và trust chain | Mã hóa và xác thực peer có hợp lệ không? |
| Authentication | Token, certificate, credential hoặc workload identity | Caller có được xác thực không? |
| Authorization | Role, scope, ACL hoặc policy | Caller có đúng quyền cho thao tác cần thiết không? |
| Protocol | Health/readiness, API version, DB protocol, broker metadata | Giao thức và phiên bản có tương thích không? |
| Function | Read/write/publish/consume test an toàn | Thao tác đại diện có hoàn tất đúng không? |
| Capacity | Latency, error, quota, connection và saturation | Dependency có chịu được tải tăng không? |

Kiểm tra từ đúng network namespace, identity và đường đi của workload production hoặc môi trường tương đương. Một laptop của operator truy cập được endpoint không chứng minh pod/service có cùng DNS, route, certificate hoặc quyền.

### 4.2. Phân biệt liveness, readiness và synthetic test

- **Liveness** trả lời process có còn hoạt động và có cần restart hay không. Không nên làm liveness phụ thuộc trực tiếp vào một dependency bên ngoài nếu outage của dependency sẽ khiến toàn bộ pod restart liên tục.
- **Readiness** trả lời instance có thể nhận traffic mới hay không. Nếu dependency là bắt buộc cho mọi request, readiness có thể phản ánh khả năng phục vụ; nếu dependency chỉ ảnh hưởng một chức năng phụ, cân nhắc degraded capability thay vì loại instance khỏi toàn bộ traffic.
- **Synthetic test** thực hiện một hành vi đại diện từ vị trí gần người dùng hoặc từ workload để kiểm tra đường đi end-to-end. Cần dùng tài khoản và dữ liệu thử an toàn, có cleanup hoặc idempotency.

Một endpoint `/health` trả 200 không đủ để xác nhận database query, message publish hay giao dịch nghiệp vụ hoạt động. Health check nên có mức sâu phù hợp và không tạo tải đáng kể lên dependency khi bị gọi thường xuyên.

### 4.3. Kiểm tra ổn định qua nhiều lần

Một lần request thành công có thể chỉ là may mắn hoặc được xử lý bởi một replica khỏe. Lặp lại kiểm tra trong một khoảng thời gian phù hợp, qua nhiều replica/zone và theo nhiều thao tác đại diện. Quan sát error rate, latency, connection reset, quota response và các dấu hiệu saturation.

Không dùng test quá nặng để chứng minh dependency khỏe trong lúc nó vừa phục hồi. Bắt đầu bằng probe nhỏ, sau đó tăng tải có kiểm soát. Dependency Owner cần cung cấp giới hạn hiện tại nếu hệ thống vẫn đang ở chế độ phục hồi.

## 5. Xác minh kết nối lại ở phía ứng dụng

Ngay cả khi dependency đã sẵn sàng, ứng dụng có thể tiếp tục lỗi do connection hoặc state cũ.

Các vấn đề cần kiểm tra:

- Connection pool chứa socket đã bị peer đóng trong thời gian outage.
- DNS cache hoặc connection pool vẫn giữ IP cũ sau failover.
- TLS session hoặc certificate đã hết hạn/được xoay vòng trong lúc sự cố.
- Token, credential hoặc secret lease đã bị thu hồi hoặc hết hạn.
- Circuit breaker vẫn ở trạng thái open hoặc half-open chưa hoàn tất.
- Client library đang ở trạng thái reconnect/backoff.
- Consumer bị pause, mất partition assignment hoặc không tiếp tục poll.
- Thread/executor hoặc semaphore vẫn giữ task cũ và không giải phóng slot.
- Readiness state của instance chưa cập nhật sau khi dependency phục hồi.

### 5.1. Connection pool và reconnect

Kiểm tra active/idle/pending connection, connection creation failure, acquire timeout và connection validation. Pool có thể cần loại bỏ connection stale hoặc tái tạo theo chính sách thư viện. Tránh restart toàn bộ replica đồng thời nếu việc đó tạo connection storm đến dependency.

Nếu cần restart hoặc refresh client, thực hiện theo từng nhóm nhỏ, theo dõi số connection mới và latency handshake. Xác nhận mọi replica đều kết nối đúng endpoint sau failover. Với database, kiểm tra connection đến primary/replica đúng vai trò; không chỉ xác nhận login thành công.

### 5.2. Circuit breaker và half-open

Circuit breaker thường chuyển từ `OPEN` sang `HALF_OPEN` sau thời gian chờ. Ở half-open, chỉ một số request thăm dò được phép đi qua để kiểm tra dependency. Nếu thành công theo điều kiện cấu hình, breaker đóng lại; nếu thất bại, breaker mở lại.

Khi xác minh:

- Kiểm tra breaker state trên tất cả instance hoặc route liên quan.
- Xác nhận probe không tạo side effect ngoài ý muốn.
- Đặt giới hạn số request half-open để tránh tạo burst.
- Kiểm tra cửa sổ đánh giá và ngưỡng thành công/thất bại.
- Xác nhận retry ở client không nhân lên số probe.
- Theo dõi xem breaker có đóng rồi mở lại liên tục (flapping) không.

Không ép breaker đóng bằng thao tác thủ công khi chưa biết dependency có ổn định hay không. Nếu cần reset state, ghi change record và quan sát ngay sau đó.

## 6. Khôi phục retry một cách có kiểm soát

Retry có thể giúp hoàn tất thao tác bị gián đoạn, nhưng cũng là nguồn tạo tải lớn nhất ngay sau outage. Nhiều instance cùng retry với cùng thời điểm có thể tạo retry storm và làm dependency vừa phục hồi lại quá tải.

### 6.1. Phân loại thao tác trước khi retry

| Loại thao tác | Hành động phù hợp |
|---|---|
| Read-only và an toàn lặp lại | Có thể retry theo deadline, backoff và jitter |
| Write có idempotency key | Retry bằng cùng key và kiểm tra kết quả đã tồn tại |
| Write không idempotent | Tra cứu trạng thái hoặc đối soát trước khi thử lại |
| Kết quả không chắc chắn | Đánh dấu pending/unknown, xác minh trạng thái thực tế |
| Lỗi nghiệp vụ vĩnh viễn | Không retry tự động; đưa vào xử lý phù hợp |
| Message/job đã hết hạn | Bỏ qua hoặc xử lý theo policy nghiệp vụ đã phê duyệt |

Ví dụ, client timeout khi gọi payment provider không chứng minh giao dịch chưa được tạo. Retry bằng key mới có thể tạo khoản thanh toán trùng. Cần dùng cùng idempotency key hoặc truy vấn provider trước khi thực hiện lại.

### 6.2. Retry budget, backoff và jitter

Chính sách retry cần có số lần thử tối đa, deadline tổng, khoảng chờ tăng dần và jitter. Có thể giới hạn retry theo tỷ lệ so với traffic bình thường hoặc theo số request đồng thời. Khi dependency đang phục hồi, giảm retry rate ban đầu và tăng dần khi tín hiệu ổn định.

Không bật lại mọi retry queue cùng lúc. Phân nhóm theo độ ưu tiên, tuổi công việc và tác động nghiệp vụ. Công việc quan trọng hoặc sắp hết deadline có thể được xử lý trước theo policy; công việc hết giá trị cần được loại bỏ có kiểm soát để tránh tiêu tốn capacity.

### 6.3. Kiểm tra retry amplification

Nếu client, gateway, service và SDK dependency đều retry, một yêu cầu nghiệp vụ có thể tạo nhiều lần gọi. Ghi rõ số lần thử ở mỗi tầng và tổng retry amplification. Khi mở lại traffic, theo dõi:

- Retry rate theo dependency và operation.
- Số attempt trên mỗi business transaction.
- Tỷ lệ retry thành công so với retry thất bại.
- Tỷ lệ request mới so với request replay.
- Dependency quota/rate limit response.
- Circuit breaker state và connection error.

Nếu retry tăng nhưng throughput hoàn tất không tăng, dừng mở rộng retry và tìm nguyên nhân. Không để retry che giấu lỗi vĩnh viễn hoặc làm tăng backlog.

## 7. Quản lý backlog và drain queue

Sau outage, queue, outbox, scheduler và workflow store có thể chứa nhiều công việc chưa hoàn tất. Dependency có thể xử lý request mới nhưng chưa đủ năng lực vừa phục vụ traffic mới vừa drain backlog.

### 7.1. Ước lượng thời gian drain

Gọi:

- (B): số công việc tồn đọng cần xử lý.
- μ: tốc độ xử lý tối đa ổn định của consumer/dependency (công việc/giây).
- λ: tốc độ công việc mới tiếp tục đến (công việc/giây).

Nếu μ lớn hơn λ và các tốc độ tương đối ổn định, thời gian drain gần đúng là:

\[
T_{drain}\approx\frac{B}{\mu-\lambda}
\]

Ví dụ, có 120.000 message tồn đọng, consumer xử lý ổn định 500 message/giây và traffic mới thêm 200 message/giây. Năng lực ròng để giảm backlog là 300 message/giây, do đó thời gian drain ước tính khoảng 400 giây. Đây là ước lượng lý tưởng; thực tế còn phụ thuộc kích thước message, lỗi, partition, batch, downstream quota và độ biến động tải.

Nếu μ nhỏ hơn hoặc bằng λ, backlog không thể giảm bền vững. Cần tăng capacity an toàn, giảm traffic mới, tạm dừng workload không thiết yếu hoặc điều chỉnh lịch xử lý. Tăng consumer concurrency không hữu ích nếu bottleneck nằm ở database hoặc provider.

### 7.2. Thứ tự và ưu tiên xử lý

Trước khi drain, xác định:

- Message/job nào còn hợp lệ và chưa vượt deadline.
- Message nào có thể bị xử lý trùng hoặc sai thứ tự.
- Partition/tenant nào có backlog lớn bất thường.
- Công việc nào ảnh hưởng trực tiếp đến người dùng hoặc dữ liệu quan trọng.
- DLQ nào cần phân tích riêng thay vì replay toàn bộ.
- Công việc nào cần reconciliation trước khi replay.

Không replay toàn bộ DLQ hoặc queue cũ mà không phân loại. Poison message có thể làm consumer thất bại lặp; event cũ có thể ghi đè trạng thái mới; job đã hoàn tất ở hệ thống ngoài có thể tạo side effect trùng.

### 7.3. Drain theo từng mức tải

Một trình tự tham khảo:

1. Xác nhận dependency có capacity dành cho cả traffic mới và backlog.
2. Bắt đầu với một nhóm consumer hoặc partition nhỏ.
3. Theo dõi processing rate, error, retry, DB pool và dependency latency.
4. Tăng concurrency từng bước khi các tín hiệu nằm trong ngưỡng.
5. Giữ lại giới hạn cho traffic trực tuyến quan trọng.
6. Dừng tăng nếu latency, error hoặc saturation tăng nhanh.
7. Khi backlog giảm, xác nhận oldest message age và workflow age trở về mục tiêu.
8. Xử lý DLQ/reconciliation theo quy trình riêng.

### 7.4. Phân biệt backlog count và tuổi backlog

Queue depth cho biết số lượng, nhưng không cho biết công việc cũ nhất đã chờ bao lâu. Một queue có ít message nhưng chứa một message quan trọng đã chờ nhiều giờ có thể gây tác động lớn. Theo dõi cả oldest message age, processing lag, deadline miss và completion rate.

## 8. Xác minh dữ liệu và trạng thái nghiệp vụ

Một trong những bước quan trọng nhất sau dependency outage là xác định những thao tác đã xảy ra ở phía bên kia dù caller không nhận được response. Không thể chỉ dựa vào log lỗi ở phía caller để kết luận thao tác chưa được thực hiện.

### 8.1. Các loại sai lệch có thể xuất hiện

- Giao dịch đã commit ở dependency nhưng trạng thái local vẫn pending.
- Event đã publish nhưng producer không ghi nhận được kết quả.
- Consumer đã cập nhật dữ liệu nhưng chưa ACK, khiến message được giao lại.
- Replica đọc chưa đồng bộ với primary.
- Request bị gửi nhiều lần sau retry.
- Workflow hoàn thành một số bước nhưng chưa chạy compensation.
- Scheduler bỏ lỡ một kỳ hoặc chạy trùng sau khi phục hồi.
- Cache giữ dữ liệu cũ sau khi source of truth đã cập nhật.

### 8.2. Reconciliation

Reconciliation so sánh trạng thái giữa các nguồn có thẩm quyền để tìm và sửa sai lệch. Một quy trình đối soát cần xác định:

- Source of truth cho từng thuộc tính nghiệp vụ.
- Khóa đối chiếu ổn định như transaction ID, event ID hoặc business key.
- Cửa sổ thời gian cần rà soát.
- Quy tắc phân loại missing, duplicate, delayed, mismatched và unknown.
- Hành động sửa tự động nào an toàn và hành động nào cần phê duyệt.
- Cách lưu kết quả, người chịu trách nhiệm và audit trail.

Không tự động ghi đè dữ liệu có thẩm quyền chỉ vì hai hệ thống khác nhau. Xác định nguồn đúng và thời điểm commit trước khi sửa. Với giao dịch tài chính, quyền lợi khách hàng hoặc dữ liệu không thể đảo ngược, cần quy trình review/approval thích hợp.

### 8.3. Idempotency và deduplication

Khi replay message hoặc retry request, dùng cùng business ID/event ID/idempotency key để tránh lặp side effect. Consumer nên ghi dấu event đã xử lý cùng transaction với thay đổi dữ liệu cục bộ khi mô hình lưu trữ cho phép. Retention của deduplication record phải dài hơn cửa sổ replay có thể xảy ra.

Nếu không thể bảo đảm idempotency, cần tra cứu trạng thái trước khi thực hiện lại hoặc đưa vào manual review. Đánh dấu rõ các thao tác có kết quả không chắc chắn; không tự động chuyển tất cả sang failed rồi chạy lại.

### 8.4. Replication và consistency

Với database hoặc data platform có replica, xác minh replication lag, replay position, checksum hoặc đối soát dữ liệu theo mức rủi ro. Nếu ứng dụng đọc từ replica, kiểm tra read-after-write behavior và freshness SLI. Không mở toàn bộ read traffic về replica chưa bắt kịp nếu người dùng cần dữ liệu mới nhất.

Với cache, xác định invalidation/refresh sau failover. Một cache có thể giữ giá trị trước outage hoặc chứa kết quả partial. Xóa cache toàn bộ có thể tạo cache stampede; hãy refresh theo phạm vi, dùng TTL và giới hạn concurrency.

## 9. Xác minh theo loại dependency

### 9.1. Database

Khi database hoạt động trở lại, kiểm tra:

- Primary/leader đúng vai trò và endpoint discovery trỏ đến node phù hợp.
- Authentication, authorization và TLS hoạt động.
- Read/write test an toàn hoàn tất trên schema/version mong đợi.
- Replication lag, recovery state và transaction log đã ở trạng thái chấp nhận được.
- Connection pool tái tạo connection stale và không tạo reconnect storm.
- Lock, active session, CPU, I/O và connection usage còn headroom.
- Backup/restore hoặc point-in-time recovery có kết quả được xác minh nếu đã thực hiện.
- Các giao dịch có kết quả không chắc chắn đã được đối soát.

Không chỉ kiểm tra `SELECT 1`. Cần kiểm tra thao tác đại diện phù hợp, nhưng tránh ghi dữ liệu nghiệp vụ thật trong probe. Nếu cần write test, dùng schema/table hoặc record thử có cleanup và quyền giới hạn.

### 9.2. Message broker và event streaming

Kiểm tra broker metadata, leader/partition availability, authentication, producer publish, consumer subscription và ACK. Sau đó xác minh offset/checkpoint, consumer group membership, lag, oldest message age và DLQ.

Consumer có thể cần khởi động lại hoặc tái cân bằng partition; không tăng concurrency vượt số partition hoặc giới hạn downstream. Replay event cũ cần bảo đảm ordering, idempotency và compatibility schema. Theo dõi publish rate và consume rate để biết backlog đang giảm thật hay chỉ thay đổi giữa partition.

### 9.3. HTTP/API provider

Kiểm tra DNS, TLS, token/credential, endpoint version, quota và response semantics. Một provider có thể trả 200 cho health endpoint nhưng API nghiệp vụ vẫn bị rate limit hoặc một số region chưa phục hồi.

Xác minh idempotency key, request status query và retry-after behavior. Với thao tác có kết quả không chắc chắn, truy vấn trạng thái trước khi gửi lại. Tăng request rate từng bước và theo dõi 429, 5xx, p95/p99 latency cùng quota headers nếu provider cung cấp.

### 9.4. DNS, network và certificate

Kiểm tra resolver từ đúng workload, TTL/cache, endpoint mới sau failover, route và allowlist. Xác minh TLS handshake, hostname, trust chain, certificate validity và mTLS identity. Một số process có thể giữ DNS cache hoặc connection đến IP cũ; có thể cần refresh client/connection theo cách kiểm soát.

Nếu certificate hoặc secret đã được rotation trong lúc outage, xác nhận toàn bộ replica đã nạp phiên bản mới. Không chỉ kiểm tra secret manager có version mới; process phải thực sự dùng credential đó.

### 9.5. Identity provider và secret manager

Kiểm tra token issuance/validation, JWKS/key refresh, clock skew, client credential, workload identity và permission. Nếu signing key đã thay đổi, xác nhận cache key set cập nhật và các token hợp lệ trong overlap window vẫn được xử lý theo policy.

Với secret manager, kiểm tra API availability, authorization, lease renewal và secret version. Không fallback sang credential đã thu hồi. Nếu dùng cache secret, xác định TTL, thời điểm hết hạn và điều kiện fail closed.

### 9.6. Object storage và file service

Kiểm tra bucket/container endpoint, permission, upload/download, checksum, multipart completion và lifecycle policy. Xác minh object được ghi bền vững và đọc lại đúng nội dung. Với upload bị timeout, tra cứu object/version trước khi upload lại để tránh bản sao trùng hoặc ghi đè.

## 10. Khôi phục traffic và concurrency theo từng bước

Sau khi dependency vượt qua các kiểm tra bắt buộc, mở lại traffic theo mức tăng có kiểm soát. Tốc độ tăng cần dựa trên capacity test, mức tải hiện tại, backlog và giới hạn dependency.

Một rollout minh họa có thể là 1%, 5%, 20%, 50% rồi 100% traffic. Các tỷ lệ này không phải quy tắc cố định; chọn bước nhỏ hơn nếu thao tác có rủi ro cao hoặc dependency vừa phục hồi yếu. Mỗi bước cần thời gian quan sát đủ để thấy lỗi và saturation.

Ở mỗi bước, xác minh:

- Request success rate và latency theo operation.
- Dependency error, timeout, rate limit và circuit breaker state.
- Connection pool wait, active/pending connection và reconnect rate.
- Thread/executor queue, rejected task và CPU/memory.
- Queue depth, oldest message age và completion rate.
- Data consistency, duplicate và reconciliation result.
- SLI/SLO của hành vi người dùng quan trọng.

Nếu bất kỳ chỉ số nào vượt ngưỡng dừng, dừng tăng traffic và chuyển về mức trước đó hoặc trạng thái degraded. Không tiếp tục rollout chỉ vì tổng error rate vẫn thấp nếu một chức năng quan trọng đang lỗi tập trung.

### 10.1. Giữ capacity cho traffic mới và backlog

Phân bổ năng lực dependency giữa traffic trực tuyến, retry và backlog. Ví dụ, nếu database có thể xử lý 1.000 query/giây ổn định, không nên dành toàn bộ năng lực cho consumer drain backlog khiến API người dùng timeout. Thiết lập quota hoặc concurrency riêng và điều chỉnh theo SLO.

### 10.2. Tránh reconnect và cache stampede

Sau outage, hàng nghìn instance có thể cùng mở lại connection, refresh token, tải JWKS hoặc làm mới cache. Dùng jitter, staggered reconnect, connection initialization limit, cache refresh lock/single-flight và rate limit. Theo dõi connection creation rate và upstream request burst.

## 11. Xác định dịch vụ đã ổn định

Không đóng sự cố ngay sau một lần test thành công. Cần một cửa sổ ổn định đủ dài để bao phủ các chu kỳ đại diện của workload.

### 11.1. Tiêu chí ổn định

Tùy dịch vụ, có thể yêu cầu:

- Success rate và latency trở lại ngưỡng mục tiêu trong cửa sổ đã thống nhất.
- Dependency error/timeout và circuit breaker không còn flapping.
- Pool connection, thread và resource utilization có headroom.
- Queue backlog giảm theo tốc độ dự kiến; oldest message age nằm trong giới hạn.
- Retry rate trở về mức bình thường và DLQ không tăng bất thường.
- Workflow pending/unknown đã được phân loại hoặc có owner xử lý.
- Dữ liệu quan trọng đã qua reconciliation hoặc có kế hoạch còn mở được phê duyệt.
- Không còn replica dùng endpoint, credential hoặc config revision cũ.
- Dashboard và alert hoạt động; on-call xác nhận có thể tiếp nhận sự cố mới.

### 11.2. Chọn cửa sổ quan sát

Cửa sổ ổn định nên bao phủ ít nhất một chu kỳ của công việc quan trọng. Với API liên tục, có thể dùng một khoảng thời gian đủ mẫu và đại diện peak/normal traffic. Với job chạy hàng giờ hoặc hàng ngày, cần quan sát đến khi job chạy thành công theo lịch. Với replication hoặc backup, cần chờ chỉ số lag/restore hoàn tất theo mục tiêu.

Nếu traffic thấp, dùng synthetic test hoặc controlled workload để bổ sung bằng chứng, nhưng phân biệt rõ dữ liệu synthetic với traffic thật. Không kết luận SLO đạt chỉ từ vài request thử nghiệm.

### 11.3. Phân biệt phục hồi kỹ thuật và phục hồi nghiệp vụ

Một API có thể trả response thành công nhưng các giao dịch tồn đọng chưa được đối soát; một broker có thể không còn backlog nhưng DLQ chứa message quan trọng; một job có thể chạy lại nhưng tạo kết quả trùng. Service Owner và Business Owner cần xác nhận các kết quả nghiệp vụ có thể được chấp nhận, không chỉ hạ tầng đã xanh.

## 12. Metrics và dashboard cho quá trình phục hồi

Dashboard phục hồi nên tập trung vào tín hiệu cho biết từng giai đoạn có tiến triển hay không.

| Nhóm | Metric gợi ý | Câu hỏi |
|---|---|---|
| Dependency health | Success/error rate, latency, health/readiness, quota response | Dependency có đáp ứng hợp đồng không? |
| Connectivity | DNS failure, connect/TLS error, connection creation, reconnect rate | Workload có kết nối ổn định không? |
| Circuit breaker | Open/half-open/closed state, probe success/failure | Traffic có đang được mở lại đúng cách? |
| Retry | Retry attempts, retry success, attempts per transaction | Retry có tạo tải khuếch đại không? |
| Queue | Depth, oldest age, enqueue/dequeue rate, lag | Backlog có giảm và công việc có còn đúng hạn? |
| Consumer/worker | Active workers, processing rate, error, timeout, DLQ | Công việc có được xử lý hoàn tất? |
| Data correctness | Duplicate, mismatch, missing record, reconciliation pending | Dữ liệu có nhất quán không? |
| Capacity | Pool wait, active connections, CPU, memory, I/O, saturation | Còn đủ headroom để mở traffic không? |
| User journey | SLI success, latency, freshness, completion | Người dùng đã nhận lại kết quả đúng chưa? |
| Recovery progress | Incident state, traffic stage, action items, recovery ETA | Có đủ bằng chứng để chuyển giai đoạn? |

Metric cần phân đoạn theo dependency, operation, region/zone và workload class khi điều đó giúp phát hiện ảnh hưởng cục bộ. Tránh label chứa transaction ID hoặc dữ liệu cá nhân. Đảm bảo telemetry pipeline cũng phục hồi; dashboard trống do collector mất kết nối không được hiểu là không có lỗi.

## 13. Cảnh báo trong và sau phục hồi

Một số alert cần được điều chỉnh khi dịch vụ ở chế độ recovery để tránh noise, nhưng không nên tắt các cảnh báo bảo vệ dữ liệu hoặc người dùng mà không có biện pháp thay thế.

Alert quan trọng có thể gồm:

- Dependency error/latency vượt ngưỡng hoặc health flapping.
- Circuit breaker mở lại sau khi đã chuyển half-open/closed.
- Retry rate hoặc request amplification tăng đột biến.
- Connection creation/reconnect storm.
- Queue oldest age hoặc backlog không giảm theo dự kiến.
- Consumer lag, DLQ và processing failure tăng.
- Database replication lag, lock wait hoặc connection saturation.
- Workflow ở trạng thái pending/unknown quá thời hạn.
- Reconciliation mismatch hoặc duplicate side effect.
- SLI người dùng không trở lại mục tiêu trong cửa sổ dự kiến.

Mỗi alert cần chỉ rõ owner, severity, dashboard và hành động đầu tiên. Nếu dùng maintenance window hoặc silence trong incident, phải có thời hạn và người chịu trách nhiệm bật lại. Không để silence tồn tại sau khi incident đã đóng.

## 14. Runbook xác minh phục hồi

Runbook cần ghi trình tự, quyền cần thiết, điều kiện pass/fail và cách rollback. Một mẫu quy trình:

1. Incident Commander xác nhận dependency owner báo đã khôi phục và xác định phạm vi còn bị ảnh hưởng.
2. Dependency Owner cung cấp trạng thái, giới hạn hiện tại, endpoint/region và các thay đổi trong lúc phục hồi.
3. SRE kiểm tra DNS, route, TLS, authentication và connectivity từ workload.
4. Service Owner xác nhận thao tác chức năng đại diện và trạng thái nghiệp vụ.
5. Kiểm tra connection pool, client state, circuit breaker, consumer và scheduler.
6. Xác minh dữ liệu không bị thiếu/trùng; chạy reconciliation nếu cần.
7. Đánh giá capacity và đặt traffic/concurrency limit ban đầu.
8. Mở traffic hoặc drain backlog theo từng bước, theo dõi dashboard và alert.
9. Dừng hoặc quay lại mức trước nếu bất kỳ stop condition nào xảy ra.
10. Xác nhận cửa sổ ổn định, SLI/SLO, backlog, DLQ và action item.
11. Incident Commander cùng Service Owner quyết định đóng incident hoặc giữ hypercare.
12. Ghi nhận timeline, evidence, quyết định và việc cần theo dõi sau incident.

### 14.1. Stop conditions

Dừng mở traffic hoặc drain backlog nếu:

- Dependency error/latency tăng trở lại hoặc quota bị vượt.
- Circuit breaker liên tục mở lại.
- Pool acquire timeout, connection creation hoặc thread queue vượt ngưỡng.
- Backlog tăng thay vì giảm khi đã bật consumer.
- DLQ hoặc duplicate tăng bất thường.
- Data reconciliation phát hiện sai lệch nghiêm trọng.
- SLI người dùng suy giảm dưới mức chấp nhận.
- Telemetry không đủ để xác nhận trạng thái.

Khi dừng, giữ dữ liệu và trạng thái công việc, giảm concurrency hoặc chuyển lại degraded mode theo runbook. Không xóa queue hoặc reset offset để làm dashboard xanh.

## 15. Ví dụ: database và payment provider cùng phục hồi

Giả sử dịch vụ đặt hàng phụ thuộc database nội bộ và payment provider bên ngoài. Trong outage, API đã nhận một số yêu cầu nhưng caller timeout; một số payment request có kết quả không chắc chắn; consumer xử lý đơn bị pause và queue tăng.

Khi database và provider báo hoạt động trở lại, nhóm không bật toàn bộ worker ngay. Trình tự an toàn có thể là:

1. Xác minh database primary, replication, read/write, connection limit và quyền workload.
2. Xác minh payment endpoint, TLS, credential, quota và trạng thái giao dịch qua query API.
3. Kiểm tra các order/payment ID có kết quả không chắc chắn; đối chiếu với provider trước khi retry.
4. Làm mới connection pool theo từng nhóm replica và theo dõi reconnect rate.
5. Mở API traffic mới ở mức thấp, giữ giới hạn payment concurrency.
6. Chạy một giao dịch thử an toàn bằng idempotency key và xác minh kết quả end-to-end.
7. Bắt đầu consumer với concurrency thấp; theo dõi queue age, DB pool, provider latency và duplicate.
8. Tăng consumer concurrency nếu backlog giảm và SLI vẫn ổn định.
9. Chạy reconciliation cho giao dịch trong khoảng outage; phân loại missing, duplicate và unknown.
10. Chờ job quan trọng hoàn tất, DLQ được xử lý và cửa sổ SLI ổn định trước khi đóng incident.

Trong tình huống này, database và provider có thể đều reachable nhưng workflow vẫn chưa phục hồi nếu payment state không được đối soát. Chỉ khi trạng thái đơn, thanh toán và tồn kho nhất quán, công việc tồn đọng được xử lý và người dùng tra cứu được kết quả đúng thì Service Owner mới có đủ cơ sở xác nhận phục hồi nghiệp vụ.

## 16. Mẫu hồ sơ recovery verification

Có thể lưu một bản ghi trong incident ticket hoặc hệ thống vận hành để mọi quyết định có thể truy vết.

```yaml
recovery_verification:
  incident_id: "[incident identifier]"
  service: "[service name]"
  dependency: "[dependency name]"
  affected_scope:
    environments: [production]
    regions: ["[affected region]"]
    operations: ["[affected operation]"]
  dependency_owner: "[owner]"
  service_owner: "[owner]"
  incident_commander: "[commander]"
  checks:
    - name: connectivity
      status: PASS
      evidence: "[DNS/TLS/connectivity test reference]"
    - name: functional_operation
      status: PENDING
      evidence: "[safe transaction test reference]"
    - name: data_reconciliation
      status: PENDING
      evidence: "[reconciliation report reference]"
    - name: capacity
      status: PENDING
      evidence: "[pool/latency/backlog dashboard]"
  controlled_resume:
    initial_traffic: "[approved percentage or concurrency]"
    max_concurrency: "[approved limit]"
    stop_conditions: "[dashboard/alert criteria]"
  recovery_window:
    start: "[timestamp]"
    end: null
    required_workload_cycles: "[defined cycles]"
  decision:
    status: IN_PROGRESS
    decided_by: null
    decided_at: null
    rationale: "Awaiting functional, data and capacity verification"
  open_actions:
    - description: "[remaining action]"
      owner: "[action owner]"
      due: "[date/time]"
```

Mẫu trên chỉ minh họa cấu trúc. Trạng thái `PASS` cần liên kết bằng chứng thật; không điền pass chỉ vì dependency owner đã thông báo hệ thống trở lại. Không lưu credential, token hoặc dữ liệu cá nhân nhạy cảm trong hồ sơ.

## 17. Kiểm thử khả năng phục hồi trước production

Không nên đợi outage thật mới biết quy trình recovery có hoạt động hay không. Có thể diễn tập trong pre-production hoặc môi trường kiểm soát với các tình huống:

- Dependency bị dừng rồi khởi động lại.
- DNS endpoint thay đổi sau failover.
- Connection bị reset khi request đang chạy.
- Credential/certificate được rotation trong lúc dependency unavailable.
- Circuit breaker chuyển open → half-open → closed.
- Queue tích lũy backlog rồi drain theo concurrency limit.
- Consumer crash trước/sau commit và ACK.
- Provider trả 429/5xx hoặc timeout với kết quả không xác định.
- Database replica lag hoặc failover làm thay đổi endpoint.
- Reconciliation phát hiện record thiếu/trùng.

Với mỗi diễn tập, ghi thời điểm dependency được khôi phục, thời gian đến khi application phục hồi, thời gian drain backlog, số lỗi lặp, dữ liệu sai lệch và kết quả SLI. Kiểm tra cả việc dừng recovery khi điều kiện không đạt. Diễn tập phải có phạm vi, người giám sát và tiêu chí dừng để tránh ảnh hưởng workload ngoài dự kiến.

### 17.1. Đo thời gian phục hồi

Có thể theo dõi các khoảng thời gian:

- `T_dependency`: từ khi dependency bắt đầu hoạt động ổn định đến khi đạt functional-ready.
- `T_reconnect`: từ lúc dependency sẵn sàng đến khi các workload kết nối lại.
- `T_backlog`: thời gian xử lý backlog và công việc tồn đọng về ngưỡng.
- `T_reconcile`: thời gian xác minh và sửa sai lệch dữ liệu.
- `T_service`: từ lúc dependency phục hồi đến khi SLI người dùng đạt tiêu chí ổn định.

Không cộng các khoảng thời gian này một cách máy móc nếu chúng diễn ra song song. Ghi rõ mốc bắt đầu/kết thúc và phạm vi từng phép đo để so sánh giữa các lần diễn tập.

## 18. Những lỗi thường gặp khi xác minh phục hồi

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dựa vào ping hoặc health endpoint | Dependency reachable nhưng chức năng vẫn lỗi | Kiểm tra protocol, auth, thao tác và capacity |
| Mở toàn bộ traffic ngay | Retry storm, reconnect storm và quá tải lần hai | Controlled resume và giới hạn concurrency |
| Bật lại retry đồng loạt | Dependency vừa phục hồi lại bị quá tải | Retry budget, backoff, jitter và ưu tiên |
| Replay toàn bộ queue/DLQ | Side effect trùng hoặc event cũ ghi đè state mới | Phân loại, idempotency, ordering và reconciliation |
| Không kiểm tra connection pool | Ứng dụng tiếp tục dùng socket stale hoặc endpoint cũ | Validate/recreate connection theo từng nhóm |
| Ép circuit breaker đóng | Traffic đi vào dependency chưa ổn định | Half-open probe có giới hạn và theo dõi flapping |
| Chỉ nhìn queue depth | Backlog nhỏ nhưng message cũ vẫn quá hạn | Theo dõi oldest age, lag và deadline miss |
| Không đối soát kết quả không chắc chắn | Giao dịch thiếu hoặc trùng kéo dài | Query trạng thái, reconciliation và manual review |
| Tăng consumer concurrency không kiểm tra downstream | Database/provider bị quá tải | Capacity budget và drain từng bước |
| Đóng incident sau một request thành công | Chưa bao phủ peak, job định kỳ hoặc dữ liệu tồn đọng | Cửa sổ ổn định và chu kỳ workload đại diện |
| Tắt alert trong incident rồi quên bật lại | Mất khả năng phát hiện lỗi tái diễn | Silence có expiry, owner và xác minh sau incident |

## 19. Tiêu chí hoàn thành phục hồi

Một dịch vụ có thể được xác nhận phục hồi khi các điều kiện phù hợp với mức độ quan trọng đã được đáp ứng:

1. Dependency đạt functional-ready từ đúng network, identity và workload path.
2. Các instance đã kết nối lại với endpoint, certificate và credential đúng.
3. Circuit breaker, retry và client state hoạt động theo policy bình thường.
4. Traffic mới được mở theo mức có kiểm soát và dependency còn headroom.
5. Backlog giảm theo dự kiến; oldest message age và workflow age nằm trong giới hạn.
6. DLQ, retry exhaustion và công việc hết hạn đã được phân loại, có owner và quyết định xử lý.
7. Giao dịch có kết quả không chắc chắn và dữ liệu có nguy cơ sai lệch đã được đối soát.
8. Không có duplicate hoặc side effect lặp vượt mức chấp nhận.
9. SLI người dùng quan trọng đạt tiêu chí trong cửa sổ ổn định và bao phủ chu kỳ workload cần thiết.
10. Dashboard, alert, runbook, on-call và escalation hoạt động trở lại.
11. Các thay đổi khẩn cấp, giới hạn tạm thời và alert silence có kế hoạch hoàn nguyên hoặc được đưa vào trạng thái chuẩn.
12. Service Owner và Incident Commander ghi nhận quyết định, bằng chứng và action item còn mở.

Khi xác minh phục hồi theo từng lớp và từng giai đoạn, nhóm tránh mở lại traffic quá sớm, hạn chế retry storm và phát hiện được sai lệch dữ liệu sau outage. Bằng chứng từ dependency, ứng dụng, backlog và hành vi người dùng giúp ORR đánh giá liệu dịch vụ có thể phục hồi an toàn và duy trì trách nhiệm vận hành sau khi sự cố kết thúc.
