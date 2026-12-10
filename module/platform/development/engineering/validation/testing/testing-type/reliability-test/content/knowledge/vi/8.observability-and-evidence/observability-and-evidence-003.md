# Theo dõi tỷ lệ lỗi, độ trễ, hàng đợi và mức sử dụng tài nguyên

Kiểm thử độ tin cậy cần cho biết hệ thống đang chịu áp lực ở đâu, người dùng bị ảnh hưởng như thế nào và điều gì xảy ra sau khi lỗi được gỡ. Bốn nhóm tín hiệu thường cần theo dõi là tỷ lệ lỗi, độ trễ, hàng đợi và mức sử dụng tài nguyên. Mỗi nhóm trả lời một câu hỏi khác nhau: bao nhiêu thao tác thất bại, thao tác mất bao lâu, công việc đang tích tụ ra sao và tài nguyên nào đang tiến gần giới hạn.

Một dashboard chỉ có CPU, RAM và số request không đủ để kết luận dịch vụ đáng tin cậy. CPU thấp vẫn có thể đi cùng timeout do dependency; queue depth nhỏ vẫn có thể chứa một message đã chờ quá lâu; tỷ lệ lỗi thấp có thể che một nhóm giao dịch quan trọng đang thất bại; latency trung bình có thể che các request ở đuôi phân phối rất chậm. Vì vậy, cần định nghĩa phép đo ở đúng ranh giới nghiệp vụ, đọc các tín hiệu cùng nhau và liên kết chúng với log, trace cùng trạng thái dữ liệu.

Bài học này trình bày cách định nghĩa, thu thập và phân tích bốn nhóm chỉ số; cách thiết kế dashboard và cảnh báo; cùng cách dùng chúng trong baseline, tải dài hạn, fault injection, failover và xác minh phục hồi. Mục tiêu là tạo bằng chứng có thể giải thích và tái hiện cho các kết luận về độ tin cậy.

## 1. Bốn nhóm tín hiệu và câu hỏi vận hành

| Nhóm | Câu hỏi chính | Ví dụ chỉ số | Rủi ro nếu chỉ nhìn riêng |
|---|---|---|---|
| Tỷ lệ lỗi | Bao nhiêu thao tác không đạt kết quả mong đợi? | Error rate, failed transaction count, timeout rate | Không cho biết lỗi nghiêm trọng đến đâu hoặc mất bao lâu |
| Độ trễ | Người dùng phải chờ bao lâu? | p50, p95, p99, latency theo bước | Trung bình có thể che tail latency và request bị treo |
| Hàng đợi | Công việc đang chờ bao nhiêu và chờ lâu đến đâu? | Queue depth, oldest age, consumer lag, drain rate | Queue ngắn không có nghĩa message được xử lý đúng hạn |
| Tài nguyên | Thành phần nào đang bão hòa hoặc cạn giới hạn? | CPU, memory, disk, network, pool usage, throttling | Utilization cao không tự động đồng nghĩa đã có lỗi người dùng |

Các nhóm tín hiệu cần được ghép với SLI/SLO đã định nghĩa. Ví dụ, SLI checkout có thể đo tỷ lệ giao dịch hợp lệ hoàn tất đúng và trong thời hạn. Error rate ở gateway là một tín hiệu gần ranh giới request; trạng thái đơn hàng và thanh toán là bằng chứng nghiệp vụ; latency của từng dependency và connection pool giúp tìm nguyên nhân.

Nên theo dõi hai lớp:

- **Tín hiệu kết quả:** tỷ lệ giao dịch thành công, latency đầu cuối, độ mới dữ liệu và thời hạn hoàn tất.
- **Tín hiệu chẩn đoán:** CPU, bộ nhớ, pool, queue, retry, dependency latency, replica lag và lỗi từng thành phần.

Tín hiệu kết quả cho biết người dùng có nhận được chất lượng đã cam kết không. Tín hiệu chẩn đoán giúp giải thích nguyên nhân và chọn hành động giảm thiểu.

## 2. Định nghĩa tỷ lệ lỗi đúng cách

Với một SLI dạng tỷ lệ, error rate thường là phần sự kiện xấu trong tổng số sự kiện đủ điều kiện:

\[
\text{Error rate} =
\frac{\text{số sự kiện xấu}}
{\text{tổng số sự kiện đủ điều kiện}}
\times 100\%
\]

Nếu trong một cửa sổ có 20.000 request hợp lệ và 100 request được phân loại là xấu, error rate là 0,5%. Mẫu số phải cùng đơn vị với cam kết. Nếu SLO nói về giao dịch checkout, không nên thay mẫu số bằng số lần gọi HTTP khi một giao dịch có thể tạo nhiều request hoặc retry.

### 2.1. Định nghĩa lỗi theo kết quả

Trước khi đếm lỗi, hãy xác định:

- Request hoặc giao dịch nào đủ điều kiện đi vào mẫu số.
- Trạng thái nào là thành công theo hợp đồng.
- Timeout, lỗi máy chủ, kết quả sai và vượt ngưỡng latency được phân loại ra sao.
- Lỗi đầu vào hợp lệ bị từ chối có thuộc phạm vi SLI hay không.
- Trạng thái chưa xác định được xử lý thế nào.
- Lỗi từ dependency có còn được tính ở SLI đầu cuối hay không.

HTTP 200 không nhất thiết là thành công nghiệp vụ. Một response có thể báo accepted nhưng đơn hàng chưa được commit; một request có thể timeout phía client dù server đã thực hiện side effect. Cần kết hợp response với transaction ID, trạng thái nghiệp vụ và quy tắc SLI.

Không loại lỗi từ dependency khỏi SLI đầu cuối chỉ vì nguyên nhân nằm ngoài service. Nếu người dùng không hoàn tất được thao tác đã cam kết, trải nghiệm vẫn bị ảnh hưởng. Có thể tách thêm metric theo nguyên nhân để chẩn đoán.

### 2.2. Phân loại lỗi

Nên có các nhóm lỗi đủ rõ để điều tra:

| Nhóm | Ví dụ | Cách dùng |
|---|---|---|
| Client/input | Request sai hợp đồng, thiếu trường bắt buộc | Thường tách khỏi SLI thành công của request hợp lệ nếu quy tắc đã công bố |
| Server | Exception không xử lý, HTTP 5xx, lỗi xử lý nội bộ | Theo dõi như lỗi dịch vụ |
| Timeout | Deadline ở client hoặc dependency bị vượt | Theo dõi riêng vì có thể giữ tài nguyên và che trạng thái commit |
| Dependency | Database, broker hoặc nhà cung cấp không đáp ứng | Phân loại nguyên nhân nhưng vẫn tính tác động đầu cuối |
| Business outcome | Đơn hàng sai trạng thái, giao dịch trùng, kết quả không đúng | Cần đo ở lớp nghiệp vụ, kể cả khi HTTP thành công |
| Unknown | Không đủ bằng chứng xác định kết quả | Không âm thầm xem là thành công; cần đối soát |

### 2.3. Đếm request logic và retry

Một request logic có thể tạo nhiều attempt. Với SLI đầu cuối, thường đếm một giao dịch logic và đánh giá kết quả cuối cùng. Với metric chẩn đoán của dependency, có thể đếm từng attempt để hiểu retry và áp lực tải.

Ví dụ, client gửi một yêu cầu tạo đơn. Attempt đầu timeout sau khi server commit; attempt thứ hai dùng cùng idempotency key và nhận lại kết quả đã tạo. SLI giao dịch có thể là thành công nhưng latency đầu cuối dài; metric attempt vẫn ghi nhận một timeout. Hai phép đo này bổ sung cho nhau và không nên trộn mẫu số.

## 3. Đo latency bằng phân phối, không chỉ bằng trung bình

Latency là thời gian từ mốc bắt đầu đến mốc kết thúc đã định nghĩa. Cần ghi rõ đo ở client, gateway, service hay toàn bộ giao dịch. Với request đầu cuối, thời gian chờ dependency, retry và xử lý bất đồng bộ có thể ảnh hưởng khác nhau tùy hợp đồng.

Các phân vị thường dùng:

- **p50:** một nửa request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.
- **p90:** 90% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.
- **p95:** 95% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.
- **p99:** 99% request hoàn tất trong thời gian bằng hoặc thấp hơn giá trị này.

Ví dụ, p50 là 80 ms nhưng p99 là 2.400 ms. Phần lớn request nhanh, nhưng một nhóm nhỏ phải chờ rất lâu. Với nghiệp vụ tương tác, tail latency có thể gây timeout, retry và làm cạn pool dù median vẫn đẹp.

### 3.1. Histogram và cách tổng hợp

Histogram ghi số quan sát theo các bucket thời gian. Nó cho phép tổng hợp phân phối giữa nhiều instance rồi tính phân vị ở phạm vi dịch vụ. Không nên lấy trung bình các giá trị p95 của từng pod để tạo p95 toàn hệ thống; phân vị không có tính cộng tuyến tính.

Ví dụ truy vấn Prometheus minh họa cho p95 của request:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Tên metric và label cần khớp với instrumentation thực tế. Tránh đưa user ID, request ID hoặc giá trị tùy ý vào label vì số lượng chuỗi thời gian có thể tăng không giới hạn.

### 3.2. Đo latency ở nhiều ranh giới

Với một luồng nhiều dependency, nên có:

- Latency đầu cuối ở client hoặc gateway.
- Latency xử lý nội bộ của service.
- Latency từng lời gọi dependency.
- Thời gian chờ pool hoặc queue trước khi xử lý.
- Thời gian hoàn tất nghiệp vụ, nếu có bước bất đồng bộ.

Không cộng máy móc latency của các thành phần nếu chúng chạy song song, retry hoặc có khoảng chờ không được ghi nhận. Trace giúp xác định phần nào nằm trên critical path và phần nào chồng lấp.

### 3.3. Timeout và request chưa hoàn tất

Chỉ tính latency của request hoàn tất thành công có thể làm số liệu đẹp giả tạo khi request chậm nhất bị timeout hoặc treo. Cần ghi riêng timeout, cancellation, in-flight request và deadline exceeded. Với SLI latency dạng tỷ lệ request trong ngưỡng, request timeout hoặc không hoàn tất phải được phân loại theo quy tắc sự kiện xấu.

Đối với thao tác bất đồng bộ, cần phân biệt thời gian API chấp nhận công việc với thời gian công việc thực sự hoàn tất. Response nhanh của producer không chứng minh người dùng nhận kết quả cuối đúng hạn.

## 4. Theo dõi hàng đợi và độ trễ xử lý

Queue hấp thụ biến động tải và tách producer khỏi consumer. Khi consumer chậm hoặc dừng, công việc tích tụ. Theo dõi queue cần nhiều chỉ số hơn chiều dài hàng đợi.

Các chỉ số quan trọng:

- **Queue depth:** số message đang chờ.
- **Oldest message age:** tuổi của message cũ nhất chưa hoàn tất.
- **Ingress rate:** tốc độ message đi vào.
- **Completion/egress rate:** tốc độ message được xử lý và commit.
- **Consumer lag:** khoảng cách giữa vị trí producer đã ghi và vị trí consumer đã xử lý.
- **In-flight messages:** message đã nhận nhưng chưa ack/commit.
- **Retry rate:** tốc độ message phải thử lại.
- **Dead-letter count:** số message chuyển sang vùng xử lý lỗi riêng.
- **Drain rate:** tốc độ backlog giảm ròng khi consumer xử lý nhanh hơn tốc độ message mới đến.

### 4.1. Queue depth và tuổi message

Queue depth cho biết có bao nhiêu công việc đang chờ, nhưng không nói công việc đã chờ bao lâu. Một queue có 10 message có thể vẫn vi phạm SLO nếu message cũ nhất đã chờ 30 phút trong khi yêu cầu xử lý trong 2 phút.

Oldest message age thường là tín hiệu gần với trải nghiệm của công việc nền hơn. Với queue phân vùng, cần theo dõi lag và tuổi theo partition hoặc nhóm key quan trọng để phát hiện một partition bị kẹt trong khi tổng thể vẫn tiến triển.

### 4.2. Ước tính thời gian xả backlog

Nếu producer gửi 100 message/giây và consumer xử lý 160 message/giây, năng lực xả ròng là 60 message/giây. Với backlog 18.000 message, thời gian lý thuyết để xả là:

\[
\text{Drain time} =
\frac{\text{Backlog}}
{\text{Completion rate} - \text{Ingress rate}}
= \frac{18.000}{160-100}=300\text{ giây}
\]

Phép tính chỉ hợp lệ khi tốc độ tương đối ổn định và completion rate lớn hơn ingress rate. Thời gian thực có thể dài hơn do retry, partition skew, poison message, giới hạn dependency hoặc consumer warm-up. Kiểm thử cần đo thời gian xả thực tế và oldest age, không chỉ dựa vào ước tính.

### 4.3. Retry và dead-letter

Retry tăng tải và có thể kéo dài thời gian hoàn tất. Theo dõi số lần thử trung bình, retry rate, backoff, số message vượt retry limit và dead-letter age. Một poison message có thể làm nghẽn partition hoặc lặp vô hạn nếu chính sách retry không có giới hạn.

Dead-letter queue cần có chủ sở hữu, cảnh báo và quy trình xử lý. Không xem message vào dead-letter là đã hoàn tất thành công. Nếu sự kiện quan trọng bị đưa vào dead-letter, nghiệp vụ có thể vẫn chưa được cập nhật.

## 5. Theo dõi mức sử dụng và mức bão hòa tài nguyên

Utilization mô tả phần tài nguyên đang được dùng. Saturation mô tả mức tài nguyên bị tranh chấp hoặc công việc phải chờ vì năng lực không đủ. Cần theo dõi cả hai.

| Tài nguyên | Chỉ số sử dụng | Dấu hiệu bão hòa hoặc cạn giới hạn |
|---|---|---|
| CPU | CPU usage theo process/container/node | CPU throttling, run queue tăng, latency xử lý tăng |
| Memory | Working set, heap, RSS | OOM kill, GC pause dài, allocation failure |
| Disk | Dung lượng, IOPS, throughput | Disk full, I/O wait, latency ghi tăng |
| Network | Throughput, packet rate | Packet loss, retransmit, connection reset, băng thông chạm giới hạn |
| Thread pool | Số worker đang dùng và số slot tối đa | Queue chờ tăng, task bị từ chối hoặc timeout |
| Connection pool | Connection đang dùng/tổng pool | Wait time tăng, pool exhausted |
| File descriptor | Số descriptor đang mở | Chạm giới hạn, lỗi mở socket/file |
| Runtime/GC | Heap, pause time, allocation rate | Pause kéo dài, GC liên tục, memory pressure |
| Database | Active connection, lock wait, I/O | Lock contention, slow query, replication lag |

CPU 80% không tự động là lỗi. Một hệ thống có thể hoạt động ổn định ở mức đó nếu latency và throughput vẫn trong mục tiêu. Ngược lại, CPU 30% nhưng connection pool đã cạn vẫn có thể khiến request timeout. Đọc tài nguyên cùng kết quả người dùng và thời gian chờ.

### 5.1. CPU và throttling

Trong môi trường container, CPU limit có thể khiến tiến trình bị throttling dù node còn CPU tổng thể. Theo dõi usage cùng throttled time hoặc throttled periods. Nếu latency tăng đồng thời CPU throttling tăng, giới hạn container hoặc mức concurrency có thể là yếu tố cần điều tra.

### 5.2. Memory và garbage collection

Memory cần được theo dõi theo heap, RSS, working set và giới hạn container. Một tiến trình có thể không chạm hết memory limit nhưng GC pause kéo dài hoặc allocation rate cao vẫn làm tăng latency. Ghi nhận OOM event, restart count, GC pause và xu hướng bộ nhớ trong soak test.

### 5.3. Pool, lock và tài nguyên chờ

Pool saturation thường biểu hiện qua thời gian chờ connection/thread tăng trước khi CPU chạm giới hạn. Theo dõi pool size, active, idle, pending waiters, acquisition timeout và thời gian giữ tài nguyên. Với database, bổ sung lock wait, transaction duration và query latency để xác định tranh chấp.

## 6. Dùng RED và USE để tránh bỏ sót tín hiệu

Hai cách nhóm chỉ số thường hữu ích:

**RED** tập trung vào dịch vụ xử lý request:

- **Rate:** số request hoặc giao dịch mỗi giây.
- **Errors:** số hoặc tỷ lệ request thất bại.
- **Duration:** thời gian xử lý, thường theo histogram và phân vị.

**USE** tập trung vào tài nguyên:

- **Utilization:** tỷ lệ tài nguyên đang được sử dụng.
- **Saturation:** mức chờ hoặc tranh chấp vì tài nguyên không đủ.
- **Errors:** lỗi phát sinh ở tài nguyên, ví dụ disk error hoặc network drop.

RED giúp nhìn chất lượng dịch vụ. USE giúp nhìn tình trạng hạ tầng. Với queue, có thể bổ sung nhóm chỉ số về depth, age, ingress, completion và lag để theo dõi công việc bất đồng bộ.

Không cần ép mọi hệ thống vào một dashboard duy nhất. Có thể tạo dashboard tổng quan theo RED, dashboard tài nguyên theo USE và dashboard queue riêng, rồi liên kết bằng service, route, dependency, partition và experiment ID.

## 7. Chọn label và độ chi tiết metric

Metric cần đủ chi tiết để điều tra nhưng không tạo cardinality quá cao. Các label thường hữu ích:

- Service hoặc component.
- Route template hoặc operation name đã chuẩn hóa.
- Kết quả phân loại như success, timeout, server_error.
- Dependency name.
- Region hoặc availability zone nếu có ý nghĩa.
- Queue hoặc consumer group.
- Phiên bản ứng dụng hoặc release.

Tránh dùng giá trị thay đổi theo từng request như user ID, email, order ID, raw URL có ID động hoặc exception message làm label. Các giá trị đó phù hợp hơn với log hoặc trace có kiểm soát. Cardinality quá cao có thể làm hệ thống metrics tốn bộ nhớ, truy vấn chậm và chính pipeline quan sát bị quá tải.

Nên chuẩn hóa tên metric và đơn vị. Ví dụ, latency dùng seconds hoặc milliseconds nhất quán; counter chỉ tăng; gauge biểu diễn giá trị hiện tại; histogram biểu diễn phân phối. Đặt tên sao cho người đọc hiểu được phạm vi và đơn vị mà không cần đoán.

## 8. Kết hợp metrics, logs và traces

Metrics cho biết xu hướng và mức độ ảnh hưởng trên diện rộng. Logs mô tả sự kiện cụ thể. Traces nối các bước xử lý trong một request hoặc transaction. Không tín hiệu nào thay thế hoàn toàn hai tín hiệu còn lại.

Một quy trình điều tra:

1. Dùng metric phát hiện service, route hoặc queue có dấu hiệu bất thường.
2. Chọn lát cắt theo thời gian, region, release hoặc dependency.
3. Tìm trace đại diện có latency cao hoặc lỗi.
4. Theo trace để xác định span chậm, retry hoặc dependency thất bại.
5. Dùng correlation ID để tìm log và trạng thái nghiệp vụ tương ứng.
6. Đối chiếu transaction, event ID hoặc version để xác minh kết quả dữ liệu.

Ví dụ, p99 checkout tăng. Trace cho thấy thời gian chờ payment provider tăng và số retry tăng. Logs ghi timeout với cùng correlation ID. Bản ghi đơn hàng cho thấy một số giao dịch ở trạng thái pending. Như vậy, nhóm có thể kết luận latency tăng liên quan đến dependency thanh toán và cần đối soát trạng thái giao dịch, thay vì chỉ tăng CPU của checkout.

Nếu hệ thống hỗ trợ exemplars, có thể gắn một số quan sát histogram với trace ID để chuyển từ metric đến trace đại diện. Không đưa toàn bộ trace ID thành label metric có cardinality cao.

## 9. Xây dựng dashboard theo câu hỏi

Dashboard cần giúp trả lời nhanh: người dùng có bị ảnh hưởng không, phạm vi nào, nguyên nhân có thể ở đâu và hệ thống đã phục hồi chưa.

Một bố cục tham khảo:

| Khu vực dashboard | Nội dung | Mục đích |
|---|---|---|
| Tổng quan SLI | Tỷ lệ thành công, error rate, p95/p99 đầu cuối | Nhận biết tác động người dùng |
| Lưu lượng | Request rate, transaction rate, throughput | Hiểu mẫu số và biến động tải |
| Dependency | Latency, timeout, error theo dependency | Khoanh vùng thành phần gây suy giảm |
| Queue | Depth, oldest age, ingress/completion, lag, dead-letter | Đánh giá công việc tồn đọng |
| Tài nguyên | CPU, throttling, memory, GC, disk, network, pool | Tìm bão hòa và giới hạn |
| Phục hồi | Fault timeline, SLI recovery, backlog drain, data reconciliation | Xác nhận phục hồi thực tế |

Mỗi biểu đồ cần có:

- Tên và đơn vị đo rõ.
- Khoảng thời gian và độ phân giải.
- Bộ lọc đang áp dụng.
- Nguồn metric và cách tổng hợp.
- Đường ngưỡng SLO hoặc ngưỡng chẩn đoán nếu có.
- Liên kết sang log/trace hoặc hướng dẫn điều tra.

Không nên dùng quá nhiều biểu đồ mà không có câu hỏi cụ thể. Đặt tín hiệu kết quả ở đầu dashboard; đặt các tín hiệu chẩn đoán bên dưới để người vận hành đi từ tác động đến nguyên nhân.

## 10. Thiết kế cảnh báo có ý nghĩa

Cảnh báo nên phản ánh một hành động cần thực hiện. Không phải mọi metric dao động đều cần alert. Một cảnh báo hữu ích có:

- Điều kiện kích hoạt rõ.
- Phạm vi và mức ảnh hưởng.
- Thời gian duy trì để tránh nhiễu.
- Mức độ khẩn cấp.
- Hướng dẫn bước điều tra đầu tiên.
- Chủ sở hữu hoặc nhóm nhận cảnh báo.

### 10.1. Cảnh báo theo SLO và burn rate

Nếu SLO dùng ngân sách lỗi, burn rate cho biết tốc độ tiêu thụ ngân sách so với tốc độ cho phép. Một burn rate cao trong cửa sổ ngắn có thể báo sự cố nghiêm trọng; burn rate thấp nhưng kéo dài có thể làm cạn ngân sách dần.

Có thể kết hợp cửa sổ ngắn và dài để phát hiện cả sự cố đột ngột lẫn suy giảm dai dẳng. Ngưỡng cụ thể cần dựa trên SLO, mức độ quan trọng và chi phí cảnh báo. Không sao chép một ngưỡng chung cho mọi dịch vụ.

### 10.2. Cảnh báo queue

Queue alert nên xem xét oldest message age, lag, tốc độ completion so với ingress và dead-letter. Chỉ cảnh báo queue depth có thể gây nhiễu khi backlog tăng trong đợt tải hợp lệ nhưng vẫn được xử lý đúng hạn.

Một điều kiện hữu ích có thể là oldest message age vượt thời hạn nghiệp vụ trong một khoảng duy trì, hoặc completion rate thấp hơn ingress kéo dài trong khi backlog tăng. Cần thêm phân đoạn theo queue hoặc consumer group quan trọng.

### 10.3. Cảnh báo tài nguyên

CPU hoặc memory cao có thể là cảnh báo sớm, nhưng nên kết hợp với saturation và ảnh hưởng dịch vụ. Ví dụ, connection pool gần đầy cùng acquisition wait tăng và p99 tăng có ý nghĩa hơn một ngưỡng CPU đơn lẻ.

Tránh alert cho mọi metric nội bộ vì có thể tạo alert fatigue. Cảnh báo chẩn đoán nên có ngưỡng và người sở hữu rõ; cảnh báo cần phản ứng ngay nên gắn với triệu chứng hoặc rủi ro cụ thể.

## 11. Đo trong baseline và kiểm thử tải

Trước khi tạo fault, thu thập baseline ở mức tải đại diện:

1. Ghi request rate và transaction rate.
2. Ghi error rate theo định nghĩa SLI.
3. Ghi histogram latency và p50/p95/p99.
4. Ghi queue depth, oldest age, ingress, completion và lag.
5. Ghi CPU, memory, GC, disk, network và pool usage.
6. Ghi phiên bản ứng dụng, cấu hình, số instance và topology.
7. Xác nhận telemetry không thiếu và các metric có đơn vị đúng.

Trong load test, tăng tải theo các mức đã chọn và theo dõi sự thay đổi đồng thời của RED, USE và queue. Xác định điểm mà throughput không tăng tương ứng với tải, latency bắt đầu tăng nhanh, error rate vượt ngưỡng hoặc queue không còn xả được.

Không kết luận năng lực chỉ từ một lần chạy. Cần giữ cùng phiên bản, cấu hình, dữ liệu và điều kiện môi trường để so sánh. Nếu môi trường dùng chung có tải nền thay đổi, ghi nhận điều đó như một yếu tố gây nhiễu.

## 12. Đo trong soak test và kiểm thử quá tải

Soak test cần theo dõi xu hướng dài hạn, không chỉ giá trị tức thời. Lưu chuỗi thời gian đủ dài để phát hiện:

- Memory hoặc heap tăng dần.
- File descriptor hoặc connection không được giải phóng.
- Queue backlog tăng chậm qua nhiều chu kỳ.
- Latency tăng theo thời gian dù request rate ổn định.
- Retry hoặc dead-letter tăng dần.
- Disk usage và log volume tăng đến giới hạn.
- Cache hit ratio hoặc freshness thay đổi bất thường.

Trong kiểm thử quá tải, theo dõi cách hệ thống từ chối hoặc giảm tải. Hành vi tốt có thể là rate limit, load shedding hoặc backpressure rõ ràng. Một hệ thống không bao giờ trả lỗi nhưng để mọi request chờ vô hạn không phải là hệ thống ổn định.

Sau khi giảm tải, tiếp tục theo dõi đến khi queue và tài nguyên trở lại vùng ổn định. Nếu request mới đã thành công nhưng backlog cũ còn tăng hoặc message cũ đã quá hạn, phục hồi chưa hoàn tất.

## 13. Đo trong fault injection và failover

Với fault injection, ghi mốc thời gian và theo dõi các giai đoạn:

- Baseline trước fault.
- Fault được áp dụng.
- Tác động đầu tiên ở SLI.
- Phát hiện và giảm thiểu.
- Fault được gỡ hoặc chuyển dự phòng.
- Chức năng phục hồi.
- Backlog và dữ liệu được đối soát.

Các tín hiệu cần quan sát theo loại fault:

| Fault | Tín hiệu ưu tiên |
|---|---|
| Dependency chậm | Dependency latency, timeout, retry, in-flight request, pool wait và SLI đầu cuối |
| Dependency từ chối kết nối | Error rate, circuit breaker, retry và hành vi fallback |
| Consumer dừng | Queue depth, oldest age, consumer lag, in-flight và dead-letter |
| Database failover | Connection errors, transaction outcome, replication lag, write latency và data reconciliation |
| Cache mất | Cache miss, nguồn chính QPS, DB pool, latency và freshness |
| CPU/memory pressure | Saturation, throttling, GC, OOM, latency và error rate |

Khi failover, không kết luận thành công chỉ vì node dự phòng đã nhận vai trò. Cần xác minh request đầu cuối, dữ liệu đã commit, replication lag, split-brain và khả năng xử lý tải sau chuyển đổi.

## 14. Ví dụ xuyên suốt: dashboard checkout khi payment provider chậm

Giả sử checkout gọi payment provider đồng bộ, ghi đơn hàng vào database và phát sự kiện qua outbox để worker xử lý thông báo.

### 14.1. Chỉ số cần thu thập

| Nhóm | Metric hoặc bằng chứng | Lý do |
|---|---|---|
| Tỷ lệ lỗi | Tỷ lệ checkout hợp lệ hoàn tất đúng; timeout payment; giao dịch pending | Đo tác động nghiệp vụ và trạng thái chưa rõ |
| Độ trễ | p50/p95/p99 checkout và payment span | Xác định tail latency và dependency chậm |
| Hàng đợi | Outbox age, queue depth, oldest message age, consumer completion rate | Kiểm tra công việc hậu xử lý |
| Tài nguyên | Checkout thread/connection pool, CPU, memory, DB active connections | Phát hiện chờ và bão hòa |
| Dữ liệu | Transaction ID, idempotency key, order/payment state | Đối soát side effect và giao dịch trùng |

### 14.2. Diễn giải kết quả

Nếu payment latency tăng trước, sau đó checkout p99 tăng và timeout rate tăng, trace có thể xác nhận dependency nằm trên critical path. Nếu connection pool wait tăng tiếp, thời gian chờ đang giữ tài nguyên checkout. Nếu retry rate tăng cùng lúc, cần kiểm tra retry có khuếch đại tải lên provider hay không.

Nếu checkout trả trạng thái pending đúng cách nhưng người dùng chưa có kết quả thanh toán cuối, không nên tính đó là hoàn tất nếu SLI yêu cầu giao dịch được xác định. Cần theo dõi thời gian đối soát và số giao dịch pending.

Sau khi provider phục hồi, checkout p99 có thể trở lại bình thường trước khi tất cả giao dịch pending được xử lý. Dashboard cần thể hiện riêng service restored, pending transaction count và thời gian đối soát hoàn tất.

### 14.3. Tiêu chí đạt minh họa

- Error rate của giao dịch hợp lệ nằm trong mục tiêu đã đặt.
- p95/p99 trở lại vùng mục tiêu trong các cửa sổ ổn định liên tiếp.
- Retry không tăng vô hạn và circuit breaker phản ứng đúng.
- Pool wait và in-flight request trở lại mức ổn định.
- Không có khoản thanh toán trùng hoặc đơn hàng sai trạng thái.
- Giao dịch pending được đối soát.
- Outbox và queue được xử lý trong giới hạn tuổi message.

## 15. Chất lượng dữ liệu quan sát

Metrics, logs và traces cũng có thể thiếu, trễ hoặc sai. Trước khi dùng chúng làm bằng chứng, kiểm tra:

- Có đủ instance và service đang gửi dữ liệu không?
- Counter có reset khi process restart và được tổng hợp đúng không?
- Histogram bucket có đủ độ phân giải quanh ngưỡng SLO không?
- Timestamp và timezone có thống nhất không?
- Label có cardinality tăng bất thường không?
- Sampling trace có làm mất những request lỗi hiếm không?
- Log có correlation ID nhưng tránh ghi secret hoặc dữ liệu nhạy cảm không?
- Queue metric đo message đã commit hay chỉ message đã nhận?
- Metric tài nguyên lấy ở container, node hay toàn cụm?

Không có telemetry không đồng nghĩa hệ thống khỏe. Nếu một instance ngừng gửi metric, số lỗi tổng có thể giảm giả tạo. Cần metric về số nguồn đang scrape, telemetry freshness, dropped samples hoặc missing span nếu nền tảng hỗ trợ. Khi dữ liệu không đủ, báo cáo nên đánh dấu unknown và giới hạn kết luận.

## 16. Mẫu báo cáo quan sát cho một lần kiểm thử

Một báo cáo có thể dùng cấu trúc:

| Trường | Nội dung |
|---|---|
| Experiment ID | Mã duy nhất của lần chạy |
| Service/version | Dịch vụ, release, cấu hình và số instance |
| Scenario | Tải nền, soak, overload, fault injection hoặc failover |
| SLI/SLO | Định nghĩa, ngưỡng và cửa sổ đo |
| Traffic | Request rate, transaction rate và mẫu số |
| Errors | Tổng sự kiện xấu, error rate và phân loại |
| Latency | p50/p95/p99 đầu cuối và theo dependency |
| Queue | Depth, oldest age, ingress/completion, lag, retry, dead-letter |
| Resources | CPU, memory, throttling, disk, network, pool và saturation |
| Timeline | Fault, impact, detection, mitigation, service restored, recovery complete |
| Data checks | Bản ghi thiếu/trùng, trạng thái pending và kết quả đối soát |
| Evidence | Dashboard, truy vấn metric, trace, log và artifact |
| Conclusion | Đạt/không đạt/chưa đủ bằng chứng theo tiêu chí đã đặt |

Nên lưu truy vấn dashboard hoặc cấu hình panel cùng phiên bản, không chỉ lưu ảnh chụp. Với metric đã tổng hợp, ghi rõ range, step, filter và cách tính để người khác tái tạo kết quả.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ nhìn HTTP 5xx | Bỏ sót timeout và lỗi nghiệp vụ | Đo kết quả đầu cuối và phân loại lỗi |
| Chỉ nhìn latency trung bình | Che tail latency | Dùng histogram và p95/p99 |
| Chỉ nhìn queue depth | Bỏ sót message cũ bị kẹt | Theo dõi oldest age, lag và completion |
| Chỉ nhìn CPU | Bỏ sót pool exhaustion, lock và I/O wait | Dùng USE cùng RED |
| Lấy trung bình p95 giữa các pod | Tính sai phân vị tổng thể | Gộp histogram trước khi tính |
| Retry được tính như giao dịch mới | Sai mẫu số SLI | Phân biệt request logic và attempt |
| Label chứa ID từng người dùng | Cardinality tăng mạnh | Dùng label có tập giá trị hữu hạn |
| Alert theo mọi metric cao | Alert fatigue | Cảnh báo theo tác động, SLO và hành động |
| Kết thúc quan sát khi fault được gỡ | Bỏ qua backlog và dữ liệu chưa hội tụ | Theo dõi đến recovery complete |
| Coi telemetry thiếu là không có lỗi | SLI đẹp giả tạo | Theo dõi độ đầy đủ telemetry và trạng thái unknown |

## 18. Checklist trước khi kết luận

- [ ] Error rate có mẫu số, đơn vị và quy tắc phân loại rõ.
- [ ] Request logic được phân biệt với retry attempt.
- [ ] Latency được đo ở ranh giới phù hợp và có phân phối p50/p95/p99.
- [ ] Histogram được tổng hợp đúng trước khi tính phân vị.
- [ ] Timeout và request chưa hoàn tất không bị loại âm thầm.
- [ ] Queue có depth, oldest age, ingress, completion, lag và dead-letter.
- [ ] Drain time được đo thực tế, không chỉ ước tính.
- [ ] CPU, memory, disk, network, pool và saturation được theo dõi cùng SLI.
- [ ] Dashboard phân biệt tín hiệu kết quả và tín hiệu chẩn đoán.
- [ ] Alert có ngưỡng, thời gian duy trì, phạm vi và hành động rõ.
- [ ] Metrics, logs và traces có thể liên kết bằng correlation ID.
- [ ] Cardinality, timestamp, sampling và telemetry completeness đã được kiểm tra.
- [ ] Baseline, fault, mitigation và recovery được phân tích riêng.
- [ ] Backlog, giao dịch pending và dữ liệu được đối soát sau phục hồi.
- [ ] Báo cáo lưu truy vấn, cấu hình và bằng chứng có thể tái hiện.

Theo dõi tỷ lệ lỗi, độ trễ, hàng đợi và tài nguyên giúp nhóm nhìn hệ thống từ kết quả người dùng đến nguyên nhân kỹ thuật. Error rate cần đúng mẫu số; latency cần phản ánh tail; queue cần thể hiện cả số lượng và tuổi công việc; tài nguyên cần cho thấy bão hòa và thời gian chờ. Khi các tín hiệu được liên kết với SLI/SLO, logs, traces và dữ liệu nghiệp vụ, nhóm có thể xác định tác động, khoanh vùng nguyên nhân và chứng minh phục hồi thay vì chỉ dựa vào một biểu đồ hoặc một health check.
