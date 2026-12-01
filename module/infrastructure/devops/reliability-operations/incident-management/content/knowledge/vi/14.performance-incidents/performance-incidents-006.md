# Nhận diện retry storm và hiệu ứng khuếch đại tải

Một nhà cung cấp thanh toán phản hồi chậm trong vài chục giây. Client timeout và thử lại; API gateway cũng thử lại; checkout service tiếp tục retry khi gọi payment provider. Ban đầu chỉ một phần yêu cầu chậm, nhưng vài phút sau **số lần gọi xuống dependency tăng nhiều lần** dù số khách hàng mua hàng gần như không đổi. Hàng chờ dài ra, connection pool cạn, CPU xử lý timeout/log tăng và một số khách bị trừ tiền hai lần. Đội trực nhìn RPS tăng rồi tưởng có chiến dịch bất ngờ, thêm application pods; thao tác ấy vô tình gửi thêm requests xuống dependency đã suy giảm.

Đây là một **retry storm**: hành vi thử lại vốn nhằm cải thiện xác suất thành công trở thành **nguồn tải khuếch đại và vòng phản hồi dương**, khiến dịch vụ ngày càng khó phục hồi. Muốn xử lý đúng, không thể chỉ “tắt mọi retry”, “tăng timeout” hay “scale nhiều máy”; cần xác định **ai đang retry, retry vì lỗi nào, theo chính sách nào, tổng attempts tăng ra sao, bao nhiêu giao dịch thật hoàn tất đúng hạn và tác dụng phụ có thể bị lặp hay không**.

Bài thuộc chương **Sự cố hiệu năng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Trọng tâm là vận hành một sự cố dịch vụ: phát hiện tác động, phân cấp mức độ, tổ chức Incident Command, điều tra và giảm thiểu, xác nhận phục hồi, truyền thông trong khẩn cấp, viết postmortem không đổ lỗi, cập nhật runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

1. Nhận diện retry storm và phân biệt nó với **nhu cầu người dùng tăng thật**, hàng đợi bình thường và autoscaling.
2. Tính **attempts per logical operation**, hệ số khuếch đại qua nhiều tầng và giới hạn của các phép tính.
3. Điều tra **timeout, retry amplification, 429/503, circuit breaker, queue redelivery, dependency saturation** bằng số liệu nhất quán.
4. Thiết kế retry **có giới hạn, có jitter, có deadline và ngân sách**, không gây tác dụng phụ trùng lặp.
5. Tổ chức mitigation, quyết định state và xác minh hồi phục theo **goodput, lỗi, độ trễ, tải đến, backlog và tính đúng dữ liệu**, không chỉ theo một biểu đồ RPS.

## 1. Retry storm là gì và khi nào retry vẫn hữu ích?

**Retry** là gửi lại một thao tác sau khi lần thử trước thất bại, timeout hoặc kết quả chưa xác định. Retry được dùng để vượt qua **lỗi tạm thời** như mất gói mạng ngắn, một node vừa khởi động lại hoặc upstream đang chuyển tuyến. Được thiết kế tốt, retry tăng xác suất hoàn tất **trong deadline cho phép**.

**Retry storm** xuất hiện khi số lần thử lại lớn đến mức:

- Tải attempts đến một service/dependency **tăng nhanh hơn nhu cầu nghiệp vụ hợp lệ**.
- Retries tiêu thụ công suất đang thiếu, làm latency, timeout, rejection hoặc lỗi **tăng thêm**.
- Lỗi mới kích hoạt **nhiều retry mới**, tạo vòng khuếch đại.
- Một số giao dịch hoàn tất muộn hoặc có **tác dụng phụ trùng lặp** vì retry không được gắn với logical operation.

Không có một ngưỡng chung “attempts/operation lớn hơn 2 là retry storm”. Giá trị bình thường khác nhau theo mạng, loại dịch vụ, loại lỗi và deadline. Retry storm được xác định bằng **mối quan hệ giữa retry, công suất, tác động và xu hướng**, không chỉ bằng số lần thử.

### Từ vựng cần dùng nhất quán

| Thuật ngữ | Ý nghĩa | Bẫy diễn giải |
|---|---|---|
| **Logical operation** | Một nhu cầu nghiệp vụ duy nhất, ví dụ “thanh toán đơn A”. | Không phải mỗi HTTP request đều là một đơn mới. |
| **Attempt** | Một lần gọi cụ thể ở một hop, có thể là lần đầu hoặc retry. | Retry của client và retry của payment SDK là các tập attempts khác nhau. |
| **First attempt** | Lần thử đầu tiên của logical operation ở một tầng xác định. | Không nhất thiết là lần đầu tiên của toàn hành trình. |
| **Retry attempt** | Lần thử thứ hai trở đi theo cùng logical operation/hop. | Tên nhãn “attempt=2” không tự cho biết có side effect hay chưa. |
| **Attempt outcome** | Success, timeout, 429, 503, network reset, cancellation... của một lần thử. | Một attempt lỗi không có nghĩa logical operation cuối cùng thất bại. |
| **Final logical outcome** | Trạng thái cuối: thành công, thất bại, hết hạn, chưa rõ cần đối soát. | Có thể chưa xác định dù client đã nhận timeout. |
| **Amplification factor** | Số attempts so với logical operations trong phạm vi và cửa sổ đo đã định. | Không được trộn HTTP requests của nhiều hops với số đơn theo thời gian khác nhau. |
| **Retry budget** | Ngân sách retries giới hạn bằng chính sách, token hoặc tỷ lệ so với traffic gốc. | Không chỉ là “mỗi thư viện được retry 3 lần”. |
| **Deadline/timeout** | Hạn hoàn tất end-to-end / thời gian chờ của một attempt hoặc hop. | Timeout không chứng minh upstream chưa thực thi thao tác. |
| **Idempotency** | Xử lý cùng yêu cầu lặp lại mà không tạo tác dụng phụ nghiệp vụ trùng. | Không tự có chỉ vì method là POST hoặc dùng một request ID. |

### Phân biệt với những hiện tượng gần giống

- **Flash crowd:** số người dùng/đơn hợp lệ tăng; attempt rate có thể tăng cùng tỷ lệ với logical demand, không nhất thiết storm.
- **Retry storm:** logical demand tương đối ổn nhưng số attempts/operation tăng; có thể xảy ra đồng thời với flash crowd.
- **Hedged requests:** gửi thêm yêu cầu song song để giảm tail latency theo cơ chế đã định; cũng tăng tải và cần quota, cancellation, idempotency nhưng không giống retry tuần tự sau lỗi.
- **Queue redelivery/replay:** broker giao lại công việc chưa ack hoặc chạy replay; có thể khuếch đại workload mà không có HTTP retry phía client.
- **Health-check loop hoặc polling:** request tăng vì client kiểm tra trạng thái quá thường xuyên; hiệu ứng tải tương tự nhưng cần định danh luồng riêng.
- **Lỗi telemetry:** counter bị đếm đôi, thay đổi nhãn hoặc routing; RPS tăng ảo phải được loại trừ trước khi hành động.

## 2. Retry có thể xuất hiện ở những tầng nào?

Một logical checkout có thể đi qua nhiều tầng tự động thử lại. Đội ứng phó cần vẽ đường đi và chỉ rõ **chính sách retry do tầng nào sở hữu**, bởi mỗi tầng thường không biết ngân sách retry của tầng còn lại.

~~~mermaid
flowchart LR
    C["Ứng dụng client<br/>retry khi timeout"] --> G["API gateway / proxy<br/>retry upstream"]
    G --> S["Checkout service<br/>retry payment call"]
    S --> P["Payment provider<br/>quota/capacity giới hạn"]
    S --> Q["Queue / worker<br/>redelivery, scheduled retry"]
    Q --> D["Database / notification provider"]
    P --> R["Kết quả thanh toán"]
    D --> R
~~~

| Tầng | Điểm thường kích hoạt retry | Rủi ro riêng |
|---|---|---|
| **Trình duyệt/mobile SDK** | Mạng mất, client deadline, refresh, người dùng bấm lại. | Bắt đầu nhiều logical attempts do UI không chống bấm đôi. |
| **CDN/gateway/service mesh** | Upstream connect failure, reset, 502/503, chính sách proxy. | Mỗi request client có thể tạo nhiều upstream calls; không thấy rõ ở app telemetry. |
| **Ứng dụng backend** | HTTP/gRPC timeout, 429/503, lỗi dependency, DB transaction conflict. | Retry liên tục khi dependency đã bão hòa; quên deadline tổng. |
| **Thư viện/SDK dependency** | Built-in retries không lộ ra cho application. | Retry chồng lớp, tăng calls bất ngờ khi đổi phiên bản SDK. |
| **Database driver/ORM** | Transient transaction errors, reconnection hoặc automatic retry. | Retry transaction không an toàn nếu side effect bên ngoài đã xảy ra. |
| **Broker/consumer** | Nack, lease/visibility hết hạn, process crash, exception. | At-least-once redelivery, xử lý trùng hoặc poison-message loop. |
| **Scheduler/cron/batch** | Job timeout, workflow restart, retry stage. | Một job logic tạo nhiều executions song song, tăng backlog. |

Một số thành phần có thể **không bật retry mặc định** hoặc chỉ retry các thao tác được xem là an toàn. Không được suy đoán cấu hình thực tế từ tên công nghệ; cần kiểm tra runtime config, logs, traces và phiên bản đang triển khai.

### Vì sao retry chồng tầng nguy hiểm?

Giả sử trong một sự cố liên tục thất bại:

- Client cho phép **3 attempts tổng cộng** (1 lần đầu + 2 lần retry).
- Gateway cho phép **2 attempts cho mỗi request từ client**.
- Payment SDK trong checkout cho phép **2 attempts cho mỗi request gateway**.

Trong trường hợp xấu khi mỗi lần đều đi tới payment SDK và thất bại:

\[
N_{\text{payment attempts per logical checkout}}
\le 3\times2\times2=12
\]

Với **300 logical checkouts/s**, số calls tới payment có thể lên tới **3.600 attempts/s** nếu các chu kỳ đủ nhanh để chồng lên cửa sổ quan sát. Đó là **12 lần nhu cầu logic**, trước khi tính các loại traffic khác.

Đây là **giới hạn trên theo cây attempts**, không phải khẳng định mỗi giây thực tế sẽ đúng 3.600 calls: deadline, backoff, abort, concurrency, caching, circuit breaker hoặc một hop thất bại sớm có thể giảm hoặc dịch chuyển attempts sang cửa sổ khác. Muốn khẳng định amplification thực tế phải **đo ở từng hop**.

**Một lời gọi có 3 attempts tổng cộng khác với 3 retries + 1 initial attempt.** Mọi runbook phải ghi rõ quy ước đếm để không vô tình cấu hình gấp đôi ngân sách.

## 3. Định lượng hệ số khuếch đại tải

### 3.1. Công thức cơ bản ở một ranh giới

Trong một tập logical operations đã xác định:

\[
A=\frac{N_{\text{attempts}}}{N_{\text{logical operations}}}
\]

Nếu 1.000 logical checkout được khởi tạo và tạo 2.500 HTTP calls ở **cùng hop**, hệ số attempts per operation = **2,5**. Trong đó có **1.500 retry attempts vượt số lần thử đầu** nếu mỗi operation có đúng một first attempt ở hop đó; điều kiện ấy phải được kiểm chứng.

Nếu trong cửa sổ dashboard 5 phút thấy 2.500 calls và 1.000 newly accepted orders, tỷ số **có thể sai** khi 2.500 calls gồm retry của đơn từ cửa sổ trước. Muốn tính theo cohort chuẩn, liên kết **attempts thuộc chính những logical operations đó** hoặc ghi rõ tỷ số rate là **ước lượng tức thời**, không phải hệ số chính xác trên cohort.

### 3.2. Bảng đo tránh nhầm đơn vị

| Chỉ số | Điểm đo và đơn vị | Câu hỏi |
|---|---|---|
| **New logical operations/s** | Entry business, operations/s. | Có bao nhiêu nhu cầu mới thật? |
| **Client attempts/s** | Client/edge, requests/s. | Mỗi thao tác bị gọi lại bao nhiêu lần? |
| **Gateway → service attempts/s** | Outbound proxy, calls/s. | Gateway có tự nhân traffic không? |
| **Service → payment attempts/s** | Outbound dependency, calls/s. | Payment provider đang phải chịu bao nhiêu calls? |
| **Retry attempts/s theo cause** | Tại từng tầng, retries/s phân loại timeout/429/503/reset. | Lỗi nào đang kích hoạt storm? |
| **Business goodput/s** | Final unique successful operations/s. | Có bao nhiêu giao dịch hữu ích hoàn tất? |
| **Final failure + pending** | Tập logical operations cùng cohort. | Bao nhiêu khách không có kết quả đúng hạn? |
| **Offered vs accepted calls** | Boundary rõ ràng trước/sau admission. | Phần tải nào bị từ chối có chủ đích? |

**Không cộng attempts ở các tầng rồi chia cho số users** để tạo một hệ số chung nếu một giao dịch fan-out thành nhiều dependency calls hợp lệ. Cần có **baseline calls/logical operation khi không retry** và phân biệt fan-out bắt buộc với amplification do retries.

### 3.3. Phép tính kỳ vọng khi mỗi attempt độc lập

Nếu mỗi attempt có xác suất lỗi tạm thời \(p\) độc lập và giới hạn tối đa \(n\) attempts tổng cộng, số attempts kỳ vọng theo mô hình đơn giản là:

\[
E[N]=1+p+p^2+\dots+p^{n-1}
=\frac{1-p^n}{1-p}\quad(p\neq1)
\]

Ví dụ \(p=0{,}6\), tối đa \(n=3\) attempts, thì:

\[
E[N]=1+0{,}6+0{,}36=1{,}96
\]

Nhưng **sự cố thật không thỏa giả định độc lập** khi nhiều attempts cùng đụng một dependency đang quá tải. Lỗi thường **tương quan**: nếu một node đang down thì attempt kế tiếp ngay lập tức cũng có xác suất lỗi rất cao. Chính việc thêm tải còn có thể **làm p tăng**, nên công thức kỳ vọng tĩnh này không mô tả được vòng feedback. Dùng nó để hiểu lý thuyết, **không dùng làm capacity forecast cuối cùng cho retry storm**.

### 3.4. Tác động lên công suất

Nếu backend có thể xử lý hữu ích khoảng 600 dependency calls/s theo workload đang xét, logical demand là 300/s và mỗi logical operation tạo trung bình 3 calls ở cùng hop, offered load tới dependency đã thành **900 calls/s**. Chênh lệch so với công suất đo được là 300 calls/s. Tăng concurrency ở application **không tạo thêm công suất dependency**; có thể khiến queue và timeout nặng hơn.

Trong thực tế throughput còn chịu ảnh hưởng của **request cost, connection pool, rate limits, cache, per-tenant quotas, retry overlap và distribution của thời gian phục vụ**. Các con số capacity phải là số đã kiểm chứng trong điều kiện tương ứng, không suy từ RPS một endpoint khác.

## 4. Vòng phản hồi dương: lỗi gây retry, retry gây thêm lỗi

~~~mermaid
flowchart TD
    A["Dependency bắt đầu chậm / giảm capacity"] --> B["p95/p99 latency và timeouts tăng"]
    B --> C["Client / gateway / SDK retry"]
    C --> D["Attempts đến dependency tăng"]
    D --> E["Queue, pool, CPU, workers bão hòa hơn"]
    E --> A
    E --> F["Goodput giảm, 429/503 và deadline misses tăng"]
    F --> C
    G["Retry budget + deadline + jitter"] -.-> C
    H["Admission + backpressure + circuit breaker"] -.-> D
    I["Idempotency + reconciliation"] -.-> F
~~~

Trong vòng này:

1. **Sự kiện kích hoạt** có thể nhỏ: một AZ mất kết nối, 5% payment calls chậm, deploy gây lock hoặc vendor bắt đầu rate limit.
2. Client hoặc service **giải thích timeout là lỗi tạm** và retry.
3. Những retries đến đúng dependency đang nghẽn, **giảm headroom** cho request mới.
4. Latency của requests còn lại tăng, thêm requests hết deadline.
5. Nếu nhiều client dùng cùng backoff cố định, retry xảy ra **đồng pha**, tạo đỉnh tải tiếp theo.
6. Hệ thống có thể phát **cảnh báo CPU, memory, connection pool, queue, 5xx** gần như đồng thời; đây thường là các triệu chứng của cùng đợt tác động.

### Phân biệt feedback loop với quan hệ đồng thời

Thấy attempts và timeout tăng cùng lúc **chưa đủ** để kết luận retry gây ra toàn bộ sự cố. Cần tìm bằng chứng:

- Attempts trên **mỗi logical operation** tăng, trong khi nhu cầu logic không tăng tương ứng.
- Tỷ lệ retry theo error class tăng **sau một tín hiệu lỗi đầu tiên**.
- Tải outbound vào dependency tăng đáng kể so với baseline/fan-out.
- Giới hạn retries ở một cohort **làm giảm attempted load và cải thiện goodput** hoặc tình trạng downstream trong thử nghiệm có kiểm soát.
- Dependency có bằng chứng capacity/latency/429/queue bị ảnh hưởng bởi tải lặp.

Một thay đổi traffic mix hoặc sự cố network có thể cùng gây những số liệu này; phải giữ **giả thuyết với mức chắc chắn**, không biến correlation thành RCA trước khi điều tra.

## 5. Loại lỗi nào có thể retry, lỗi nào không?

**Không retry mù theo mã HTTP**. Phân loại theo hợp đồng API, khả năng idempotent, deadline, tình trạng dependency và lời khuyên từ server.

| Kết quả/hiện tượng | Retry có thể phù hợp khi | Rủi ro nếu retry ngay hoặc retry vô hạn |
|---|---|---|
| **Connect timeout trước khi gửi request** | Có căn cứ request chưa được upstream xử lý, còn deadline và budget. | Nhiều client đồng thời tạo handshake storm. |
| **Read timeout sau khi gửi request** | Có thể retry nếu thao tác idempotent hoặc có key/ledger xác minh. | **Unknown outcome:** upstream có thể đã thực hiện side effect. |
| **HTTP 503 Service Unavailable** | Tài liệu service cho phép retry, quota/headroom và Retry-After phù hợp. | Khi service đang quá tải, retry tăng áp lực. |
| **HTTP 429 Too Many Requests** | Chính sách cho biết khi nào retry; tôn trọng Retry-After, hạn mức tenant và jitter. | Retry trước hạn tạo vòng tiếp tục bị 429 và gây nghẽn. |
| **HTTP 500/502/504** | Lỗi được phân loại transient theo service và thao tác an toàn. | Không phải mọi 5xx đều tự sửa bằng retry; có thể là bug liên tục. |
| **HTTP 408 hoặc network reset** | Xác định được safe semantics theo điểm request đã thực thi hay chưa. | Lỗi kết nối không đảm bảo server chưa commit. |
| **HTTP 400/401/403/404/422** | Chỉ theo ngoại lệ được API chỉ rõ sau khi điều kiện thay đổi. | Sai input, auth hoặc quyền thường **không hết** khi retry. |
| **HTTP 409 Conflict** | Hợp đồng cho phép giải quyết xung đột rồi retry, ví dụ conflict do version. | Retry cùng dữ liệu vô hạn có thể lặp conflict; đôi khi cần đọc lại state. |
| **gRPC UNAVAILABLE / RESOURCE_EXHAUSTED** | Theo semantics/idempotency/budget và tín hiệu server. | RESOURCE_EXHAUSTED có thể chính là yêu cầu giảm tốc, không retry ngay. |
| **gRPC DEADLINE_EXCEEDED** | Chỉ nếu còn deadline tổng và biết cách tránh side effect trùng. | Deadline vượt không có nghĩa upstream chưa làm xong. |
| **Lỗi nghiệp vụ không thể phục hồi** | Không retry tự động; đưa ra quyết định cuối hoặc con đường sửa dữ liệu. | Poison message loop, charge trùng, overload và DLQ không kiểm soát. |

**Lưu ý về idempotent methods:** GET/HEAD được thiết kế theo ngữ nghĩa đọc an toàn trong HTTP, nhưng **thực thi hệ thống thực tế vẫn phải đúng hợp đồng**, bao gồm cache, logging và giới hạn. PUT/DELETE thường có tính idempotent về trạng thái mong muốn theo HTTP semantics, nhưng các tích hợp có side effect phụ có thể cần kiểm chứng. POST thanh toán **không tự an toàn để retry** nếu không có idempotency key/đối soát.

Nếu response 500 được gửi **sau khi tiền đã chuyển**, client không được giả định giao dịch thất bại và gửi một lần thanh toán mới. Cần **xác minh trạng thái giao dịch qua business reference**, hoặc retry an toàn bằng key đã được server bảo đảm xử lý trùng đúng.

## 6. Timeout, deadline và retry budget phải được thiết kế cùng nhau

Một request có thể có **timeout mỗi attempt** và **deadline tổng cho toàn bộ logical operation**. Nếu mỗi tầng chỉ biết timeout của mình, tổng thời gian có thể vượt deadline người dùng từ lâu.

### 6.1. Ví dụ ngân sách thời gian

Checkout yêu cầu hoàn tất trong **3 giây** kể từ khi client bắt đầu. Một thiết kế minh họa:

| Thành phần thời gian | Mức dành tối đa minh họa |
|---|---:|
| Network/gateway và xử lý checkout ngoài payment | 0,5 s |
| Payment attempt đầu | 1,2 s |
| Backoff trước attempt thứ hai | Tối đa 0,3 s |
| Payment attempt thứ hai | 0,7 s |
| Dư địa response/commit cuối | 0,3 s |
| **Tổng** | **3,0 s** |

Đây là **mẫu phân bổ ngân sách**, không phải khuyến nghị chung. Một attempt có thể kết thúc sớm và phần dư có thể được dùng linh hoạt, nhưng request phải **dừng khi hết deadline tổng**.

Về nguyên tắc:

\[
\sum_i t_{\text{attempt},i}
+\sum_j t_{\text{backoff},j}
+t_{\text{overhead}}
\le D_{\text{end-to-end}}
\]

Nếu deadline tổng còn 400 ms mà attempt tiếp theo cần tối thiểu 700 ms theo contract, **không nên gửi retry vô ích** rồi để công việc tiếp tục lâu sau khi client đã bỏ cuộc. Nếu có background workflow riêng được phép chạy sau response, nó phải có **business deadline và trạng thái** độc lập, không mượn vô hạn deadline của request đồng bộ.

### 6.2. Vì sao “tăng timeout” không phải câu trả lời mặc định?

Một dependency xử lý chậm khiến mỗi request giữ connection hoặc worker lâu hơn. Tăng timeout từ 2 lên 20 giây có thể:

- Giảm số timeout hiển thị trong một khoảng nhưng làm **p99 trải nghiệm khách hàng xấu hơn**.
- Tăng in-flight, giữ DB connections lâu và làm cạn pool.
- Khi nhiều attempt khác chưa được hủy, tạo **overlapping retries**.
- Làm mục tiêu vận hành “error rate giảm” đẹp giả, trong khi business deadline misses tăng.

Timeout phải là một phần của **latency SLO, capacity model và khả năng hủy/đối soát**. Một số dependency cần thời gian dài hợp lệ; khi đó thiết kế async với trạng thái rõ ràng có thể phù hợp hơn việc kéo dài HTTP request vô hạn.

### 6.3. Ai sở hữu retry?

Một hướng thiết kế là chỉ cho **tầng gần nguồn biết business deadline** thực hiện retry có kiểm soát, trong khi các tầng còn lại đặt **retry max rất thấp hoặc tắt retry** đối với thao tác rủi ro. Tuy nhiên, không có quy tắc tuyệt đối “chỉ client được retry”: một backend có đủ ngữ cảnh idempotency và routing có thể là nơi phù hợp nhất.

Điều bắt buộc là:

1. Có **một chủ sở hữu policy** cho mỗi chuỗi thao tác.
2. Mọi tầng biết **deadline** hoặc ít nhất không vượt ngân sách tổng.
3. Tổng attempts có **giới hạn có thể quan sát**.
4. Không retry thao tác ghi không idempotent khi kết quả trước **chưa rõ**.
5. Khi server ra tín hiệu **overload**, hành vi client phải giúp giảm tải chứ không tự khuếch đại.

## 7. Backoff có jitter: tránh “bầy đàn” cùng thử lại

Retry ngay lập tức trong vài mili giây ít có ý nghĩa nếu dependency đang overload. **Exponential backoff** tăng thời gian chờ sau các lần thất bại; **jitter** tạo độ ngẫu nhiên để nhiều clients không retry cùng một nhịp.

### 7.1. Công thức minh họa

Giả sử số thứ tự retry \(k=0,1,2,\ldots\) (không tính initial attempt), base delay \(b\) và trần \(M\):

\[
d_k=\min(M,\;b\,2^k)
\]

Với **full jitter**, thời gian chờ thực tế:

\[
\text{sleep}_k \sim U(0,d_k)
\]

Ví dụ \(b=100\) ms, \(M=2.000\) ms:

| Retry thứ | Backoff trần trước jitter | Khoảng ngủ full jitter |
|---|---:|---|
| 1 (\(k=0\)) | 100 ms | Từ 0 đến 100 ms. |
| 2 (\(k=1\)) | 200 ms | Từ 0 đến 200 ms. |
| 3 (\(k=2\)) | 400 ms | Từ 0 đến 400 ms. |
| 4 (\(k=3\)) | 800 ms | Từ 0 đến 800 ms. |
| 5 (\(k=4\)) | 1.600 ms | Từ 0 đến 1.600 ms. |
| 6 (\(k=5\)) | 2.000 ms | Từ 0 đến 2.000 ms. |

Mỗi giá trị thực tế **không cố định**, và phải **dừng theo số attempts/deadline** trước khi gửi thêm request. Jitter giải đồng pha nhưng không biến một dependency đang down thành có công suất; nó **không thay thế retry budget, admission và circuit breaker**.

### 7.2. Thundering herd và Retry-After

Nếu hàng chục nghìn client nhận cùng một thông báo “thử lại sau 10 giây” rồi tất cả gọi đúng giây thứ 10, dependency có thể bị **đánh ngập lần hai**. Khi API công bố Retry-After, client phải tôn trọng ngữ nghĩa của giá trị đó và chính sách hợp đồng; có thể áp **staggering/jitter thêm sau thời điểm tối thiểu hợp lệ**, không tự ý gọi sớm hơn thời điểm server yêu cầu.

**Không hứa “Retry-After = 10 nghĩa là chắc chắn thành công sau 10 giây”.** Nó là tín hiệu điều tiết thời điểm thử lại, không cam kết availability. Nếu deadline người dùng hết trước mốc retry phù hợp, nên trả trạng thái rõ ràng/đường xử lý tiếp theo thay vì giữ request đến khi hết hạn.

### 7.3. Chống đồng bộ sau restart/deploy

Không chỉ network timeout mới tạo storm. Khi một vùng phục hồi hoặc toàn bộ pod start cùng lúc, health checks, cache warm-ups, consumer reconnects và scheduled tasks có thể **cùng retry theo đồng hồ giống nhau**. Dùng jitter cho **startup, scheduled reconnect, lease acquisition và background retry**, đồng thời giới hạn tốc độ toàn hệ thống và ưu tiên các tác vụ thiết yếu.

## 8. Retry budget: giới hạn tổng tải thử lại

**Giới hạn 3 attempts mỗi client** chưa đủ khi nhiều tầng cùng retry. Retry budget có thể được áp ở:

- **Mỗi logical operation:** tối đa N attempts tổng hoặc một deadline chung.
- **Mỗi client/tenant:** token bucket hoặc tốc độ retry cho một nhóm.
- **Mỗi service/dependency:** retries tiêu thụ quota riêng; bảo vệ một dependency có giới hạn nghiêm.
- **Một phần so với traffic gốc:** ví dụ policy cấp tối đa một số retry tokens theo first-attempt volume đã quan sát.
- **Theo error class:** có thể tắt retry với 429/RESOURCE_EXHAUSTED hoặc lỗi không thể phục hồi, giữ retry giới hạn cho connect transient.

### 8.1. Ví dụ ngân sách theo traffic gốc

Giả sử một dịch vụ nhận 1.000 first attempts trong một cửa sổ và policy thử nghiệm cho phép tối đa **100 retry attempts bổ sung** trong ngân sách chung. Nếu 400 first attempts timeout, không phải cả 400 đều được retry tức thời: budget sẽ chỉ cho phép **một phần**, có thể phân bổ theo ưu tiên và deadline.

Ngưỡng **100/1.000 = 10%** ở đây **chỉ là ví dụ**, không phải chuẩn SRE áp dụng cho mọi dịch vụ. Thiết kế thực tế phải xét business criticality, fairness, lỗi transient đã biết và tỷ lệ retry thành công thực.

### 8.2. Tránh budget reset gây bùng tải

Nếu token bucket được nạp dồn một lần mỗi phút, nhiều client có thể tiêu hết tokens ngay đầu phút. Cần xét **refill mượt, burst cap, per-tenant fairness và circuit breaker**. Không chỉ giới hạn retries ở service A trong khi SDK service B vẫn tạo số calls không giới hạn.

### 8.3. Chính sách giảm tải khi budget hết

Khi hết retry budget, hành động cần rõ:

1. **Dừng retries tự động** ở tầng đó.
2. Trả **kết quả cuối hoặc trạng thái chưa xác định** đúng semantics.
3. Bảo đảm người dùng có cách kiểm tra trạng thái trước khi gửi lại thao tác ghi.
4. Nếu công việc được chuyển async, gán **logical ID, deadline, retry owner và đường đối soát**.
5. Ghi **retry budget exhausted count** và tác động, không che lỗi bằng cách coi budget stop là success.

## 9. Khi nào circuit breaker, admission control và bulkhead giúp giảm storm?

Các biện pháp có vai trò khác nhau:

| Cơ chế | Mục tiêu | Mặt trái cần theo dõi |
|---|---|---|
| **Retry with budget** | Thử lại có giới hạn khi lỗi có khả năng tạm thời. | Thêm tải vào dependency vốn đang suy giảm. |
| **Circuit breaker** | Tạm ngừng gọi dependency sau mẫu lỗi đạt điều kiện, thăm dò phục hồi có kiểm soát. | Nhiều requests bị fail fast; latency thấp nhưng availability vẫn xấu. |
| **Admission control/rate limit** | Giới hạn công việc vào hệ thống hoặc dependency. | Một phần nhu cầu hợp lệ bị 429/503; phải đo và truyền thông. |
| **Backpressure** | Báo upstream chậm lại khi downstream không theo kịp. | Chuyển hàng chờ lên tầng trước; tổng latency phải được quản lý. |
| **Bulkhead/concurrency limit** | Cô lập tài nguyên giữa các dependencies/tenant/luồng ưu tiên. | Một nhánh bị giới hạn; fairness và quotas phải rõ. |
| **Load shedding** | Từ chối/giảm việc không thiết yếu để giữ chức năng cốt lõi. | Có tác động người dùng; không tự coi là Resolved. |
| **Cache/fallback** | Phục vụ kết quả an toàn khi downstream suy giảm. | Stale/mất consistency; không phù hợp với mọi nghiệp vụ. |
| **Queue/buffer** | Hấp thụ burst trong thời hạn và capacity có thể kiểm soát. | Backlog tăng, latency dồn, retry/redelivery tạo nợ. |

### 9.1. Circuit breaker không chứng minh dịch vụ đã phục hồi

Sau khi mở breaker, service trả lỗi nhanh trong **30 ms** thay vì timeout sau 3 giây. Histogram latency của **completed responses** có thể đẹp hơn, nhưng **goodput vẫn bằng 0 cho luồng đó**. Theo dõi tách **breaker-open rejections, success, deadlines, client impact** và thăm dò half-open có quota.

Nếu toàn bộ clients cùng được phép thử lại khi breaker half-open, có thể xảy ra **recovery storm**. Probe cần **concurrency giới hạn**, quan sát thành công ổn định và tăng traffic dần theo chính sách.

### 9.2. Không mở rộng thiếu kiểm soát vào bottleneck chung

Nếu retry storm làm DB connection pool, vendor quota hoặc queue bị nghẽn, thêm app replicas có thể **tăng tổng outbound concurrency**. Trước khi scale, xác minh nút cổ chai và headroom ở tầng thực sự giới hạn. Nếu đã có dấu hiệu DB/vendor quá tải, ưu tiên **giảm retry, giảm công việc không thiết yếu, giới hạn concurrency và sửa dependency**.

### 9.3. Load shedding phải công khai tác động

Từ chối 25% requests hợp lệ có thể giúp 75% còn lại phục vụ ổn định, nhưng **25% vẫn là tác động khách hàng**. Đây có thể là **mitigation một phần**, cần lộ rõ số rejected logical operations, phạm vi và con đường phục hồi.

## 10. Retry của hệ thống hàng đợi và tác vụ nền

Một retry storm không nhất thiết có HTTP client. Với queue và worker:

- Consumer xử lý lỗi rồi **nack/requeue ngay**, cùng message trở lại ready và lại thất bại.
- **Visibility timeout/lease** quá ngắn khiến message được giao lại khi worker cũ vẫn chạy.
- Worker crash sau business commit nhưng trước **ack**, dẫn tới duplicate delivery.
- Workflow scheduler thấy step timeout nhưng **step cũ chưa hủy**, tạo nhiều executions đồng thời.
- Retry jobs được enqueue như công việc mới, khiến queue depth tăng và lẫn logical demand.
- Một **poison message** thất bại chắc chắn nhưng policy cho retry vô hạn gây hot loop.

### 10.1. Đo ở hai mức

**Attempt level**: handler invocations, attempt number, processing duration, transient error, requeue, redelivery, lease expiry.

**Logical level**: số job duy nhất accepted, đã thành công, thất bại cuối, đang xử lý, quá hạn, cần đối soát.

Nếu 100 logical orders mỗi đơn thất bại 2 lần rồi thành công lần thứ 3:

- **300 processing attempts**.
- **200 retry attempts**.
- **100 logical successes**, không phải 300 orders thành công.

Không trộn attempts và logical outcomes khi báo cáo throughput, error rate hoặc công suất.

### 10.2. Poison message và DLQ

Job sai schema, thiếu dữ liệu bắt buộc hoặc vi phạm business rule có thể **không trở thành thành công chỉ bằng retry**. Policy cần phân loại:

1. Retryable lỗi tạm với backoff/jitter và max attempts.
2. Lỗi không retryable → final failure hoặc **DLQ có owner**.
3. Trạng thái chưa rõ kết quả bên ngoài → **đối soát trước redrive**.
4. Đủ điều kiện redrive → thử với **mẫu nhỏ, idempotency, đo tác động**, rồi mở rộng.

**Đẩy vào DLQ không có nghĩa hoàn thành nghiệp vụ**. Queue chính về 0 có thể là giả phục hồi nếu hàng nghìn đơn đã chuyển DLQ chưa giải quyết.

### 10.3. Lease và xử lý trùng

Một job cần 90 giây nhưng visibility timeout 30 giây có thể được consumer B nhận lại khi A vẫn xử lý. Tăng visibility vô hạn lại khiến job của worker đã chết chờ quá lâu. Thiết kế phải xét **lease renewal, heartbeat, max processing time, cancellation và idempotency** theo ranh giới nghiệp vụ.

### 10.4. Retry storm và ordering

Với stream có partition ordering, một message lỗi lặp có thể chặn những message sau (**head-of-line blocking**). Thêm consumers vượt số partitions chưa chắc tăng parallelism. Bỏ qua ordering hoặc reset offsets trong incident có thể làm **sai trạng thái đơn hàng**. Phải kiểm tra per-partition lag, consumer assignment, retry topic/DLQ semantics và dependency trước khi can thiệp.

## 11. Tính đúng dữ liệu: retry một lệnh thanh toán không giống retry GET

Retry có thể tăng xác suất hoàn thành nhưng đồng thời tăng **rủi ro side effect trùng**. Những luồng đáng chú ý: thu tiền, giữ chỗ, ghi tồn kho, gửi hóa đơn, tạo ticket, thực hiện chuyển tiền hoặc gọi hệ thống bên ngoài.

### 11.1. Unknown outcome

Giả sử:

~~~text
1. Client gửi POST /payments với payment_intent=O-123.
2. Payment provider thực hiện charge thành công.
3. Response trên đường về bị mất, checkout service thấy read timeout.
4. Checkout retry bằng một request hoàn toàn mới.
5. Nếu upstream không khử trùng, có thể charge lần thứ hai.
~~~

**Timeout ở client không đồng nghĩa giao dịch đã thất bại.** Trạng thái đúng trong nhiều hệ thống là **UNKNOWN/PENDING_RECONCILIATION** cho đến khi đã xác minh theo reference có quyền truy cập.

### 11.2. Idempotency key và phạm vi

Một idempotency mechanism đáng tin cần quy định:

- **Key ổn định cho cùng logical operation**, dùng lại qua các retries ở mọi tầng liên quan.
- **Scope**: merchant/tenant, loại thao tác, endpoint, currency hoặc ngữ cảnh hợp đồng phù hợp.
- **Request fingerprint**: cùng key nhưng payload khác phải được xử lý an toàn, không âm thầm coi là cùng thao tác.
- **Storage và atomicity**: kiểm tra/ghi key gắn với business side effect đúng ranh giới transaction hoặc giao thức tương đương.
- **TTL** và thời gian giữ key phù hợp với nguy cơ retry trễ, replay và thời hạn nghiệp vụ.
- **Concurrent duplicates**: hai attempts đồng thời phải có hành vi xác định, không cùng charge trước khi cập nhật key.
- **Outcome replay**: retry có thể nhận cùng kết quả đã biết hoặc trạng thái đang xử lý theo contract.

**Chỉ gắn một header Idempotency-Key không tự đảm bảo exactly-once.** Phải kiểm tra phía nhận có thực thi dedup/atomicity đúng và các side effects xuyên hệ thống có được đối soát.

### 11.3. Những ranh giới cần đối soát

Trong incident payment, nên phân loại:

| Trạng thái nghiệp vụ | Ý nghĩa | Hành động an toàn |
|---|---|---|
| **Confirmed success** | Giao dịch đã thành công, dữ liệu đồng nhất. | Không tạo lệnh charge mới; trả kết quả đã xác minh. |
| **Confirmed failure** | Có bằng chứng thất bại cuối, được phép xử lý theo contract. | Chỉ retry/new action nếu policy và deadline cho phép. |
| **Pending/unknown** | Chưa xác minh upstream đã commit hay chưa. | Tra cứu/đối soát theo reference, không tự đoán fail. |
| **Duplicate suspected** | Có dấu hiệu cùng logical operation có nhiều side effects. | Dừng auto retry liên quan, bảo vệ dữ liệu, xử lý nghiệp vụ được ủy quyền. |
| **DLQ/expired** | Công việc chưa hoàn thành trong luồng chính. | Có owner, phân loại, sửa/redrive kiểm soát, thông báo tác động nếu cần. |

Không khuyến nghị người dùng “bấm thanh toán lại liên tục” khi trạng thái không rõ; communications cần hướng dẫn **kiểm tra trạng thái giao dịch trước khi gửi lại**.

## 12. Bộ chỉ số để nhìn thấy storm, không chỉ lỗi

Một dashboard dùng để triage retry storm cần đặt **demand, attempts, capacity, user outcomes và nguồn lỗi** trên cùng cửa sổ.

| Nhóm quan sát | Metric gợi ý | Phát hiện gì? |
|---|---|---|
| **Nhu cầu logic** | New logical operations/s, unique checkout intents, client sessions. | Có thật nhiều người dùng hơn hay chỉ attempts nhiều? |
| **HTTP/SDK attempts** | Inbound/outbound requests per hop, first_attempts, retries theo reason. | Tầng nào đang nhân tải? |
| **Hệ số khuếch đại** | Attempts per logical operation/cohort, retry ratio, fan-out vs baseline. | Retry tăng bao nhiêu so với cần thiết? |
| **Deadline và kết quả** | On-time logical success, final failure, pending, client timeout, abandonment. | Khách hàng hoàn tất đúng hay chỉ nhận 5xx nhanh? |
| **Latency** | Client E2E p50/p95/p99, dependency latency success/failure, in-flight. | Có request chậm không xuất hiện trong histogram completed? |
| **Lỗi** | 429/503/5xx, connect/read timeout, gRPC codes, breaker-open. | Lỗi nào đang kích hoạt retry? |
| **Saturation** | DB pool active/pending, vendor quota, CPU, workers, queue oldest age. | Storm có đẩy dependency tới giới hạn không? |
| **Budget và điều tiết** | Tokens remaining/exhausted, dropped retries, backoff duration, Retry-After usage. | Guard có thực sự ngăn load amplification? |
| **Async hậu quả** | Retry queue, redelivery, DLQ, duplicate side effects, reconciliation mismatches. | Storm có để lại dữ liệu hoặc backlog cần xử lý không? |
| **Coverage** | Request sampling, missing telemetry, cohorts/regions không có mẫu. | Dashboard trống là khỏe hay mất nguồn đo? |

### 12.1. Dùng cùng phạm vi để không so sai

Nếu đo **payment outbound attempts** trên toàn bộ region nhưng logical checkouts chỉ trong một tenant, tỷ số vô nghĩa. Ghi rõ:

1. Đường đi/hop và loại thao tác.
2. Cửa sổ, event time hay completion time.
3. Nhãn region/tenant/route/dependency/version.
4. Có tính health checks, fan-out không do retry, async replays không?
5. Attempt nào gắn với logical operation nào, có sampling/missing IDs không?

Khi thiếu khả năng join theo logical ID, có thể báo cáo **tốc độ retries/s và attempts/s cùng xu hướng** như evidence, nhưng đừng gọi một phép chia bất kỳ là amplification chính xác.

### 12.2. Tránh survivor bias

Trong storm, request bị timeout có thể **không xuất hiện** trong latency histogram chỉ cập nhật khi request hoàn tất. Sau khi breaker mở, rất nhiều response 503 trả nhanh làm p95 tổng giảm, trong khi logical success thấp. Do đó phải xem **client timeout, request in-flight, deadline misses, unique outcomes và rejection** cùng latency.

### 12.3. Khoanh vùng theo cohort

Storm có thể chỉ xuất hiện ở:

- Một **vùng** do vendor endpoint mạng chậm.
- Một **phiên bản mobile** dùng retry policy mới.
- Một **payment method** hoặc currency.
- Một **tenant** có SDK bug gọi lại liên tục.
- Một **route** và **dependency** cụ thể.
- Một **consumer group/partition** có poison messages.

Không lấy average chung để che ảnh hưởng nhóm nhỏ. Khi debug một người dùng/giao dịch cụ thể, sử dụng **log/trace có phân quyền**; không gắn raw user ID, order ID, payment token hoặc trace ID vào metric labels cardinality cao.

## 13. Mẫu telemetry và correlation cho retry attempts

### 13.1. Sự kiện attempt minh họa

~~~yaml
event_at: '2026-12-01T09:06:12+07:00'
environment: production
service: checkout
dependency: payment_gateway
region: region-a
operation_type: capture_payment
logical_reference: 'Reference đã băm/bảo vệ'
attempt_id: att-003
attempt_number: 3
max_attempts_total: 3
retry_reason: upstream_read_timeout
request_outcome: timeout_unknown_business_result
deadline_remaining_ms: 0
idempotency_reference: 'Reference phân quyền'
retry_budget_status: exhausted
trace_reference: 'Trace phân quyền'
~~~

Schema **minh họa**, không phải contract của một sản phẩm. Với attempt_number=3 và max_attempts_total=3, service **không nên tạo attempt thứ tư**. Nếu deadline_remaining_ms=0, phải **ngừng retry** và quản lý outcome chưa rõ theo business policy. Dữ liệu nhạy cảm chỉ có trong log/ledger được bảo vệ, không phát tán vào dashboard công khai.

### 13.2. Liên kết log với hai cấp ID

Nên phân biệt:

- **Logical operation ID**: một nhu cầu thanh toán/đặt hàng xuyên suốt mọi retries.
- **Attempt ID**: một lần gọi cụ thể ở một hop.
- **Trace/span ID**: đường theo dõi thực thi, có thể đổi hoặc liên kết qua retry.
- **Idempotency key**: key xử lý trùng side effect, không nhất thiết công khai bằng logical ID.
- **Upstream business reference**: đối chiếu charge/order thật với provider.

Không dùng cùng một ID cho mọi loại rồi nghĩ rằng semantics giống nhau. Mỗi ID có mục tiêu, độ nhạy cảm và vòng đời khác; quan trọng là **có thể đối chiếu an toàn** khi điều tra.

## 14. Bẫy thường làm storm khó nhận diện

| Biểu hiện | Vì sao dễ kết luận sai | Cách kiểm tra |
|---|---|---|
| **Ingress RPS tăng, marketing không triển khai gì.** | Có thể là retry từ client/SDK, polling hoặc bot. | Logical new operations, first vs retry attempts, client version. |
| **p95 HTTP giảm sau breaker.** | Lỗi 503 được trả rất nhanh. | Goodput, on-time success, error/rejection ratio. |
| **CPU cao và pool đầy.** | Có thể là hệ quả của retry và dependency chậm, không phải nguyên nhân đầu. | Timeline, attempts, trace spans, pool hold/acquire. |
| **Traffic giảm sau rate limit.** | Có thể do nhiều người dùng hợp lệ bị chặn. | Rejected logical operations, success và vùng/tenant. |
| **Client timeout, server báo success.** | Server có thể đã commit sau khi client hết deadline. | Payment ledger, idempotency, correlation. |
| **Không có 5xx nhưng queue age tăng.** | Async retry/redelivery không tạo HTTP 5xx. | Consumer attempts, DLQ, logical completion deadline. |
| **Retry budget hết, lỗi giảm.** | Những attempts bị chặn không phải business success. | Exhaustion count, fail-final/pending, user outcome. |
| **Scale app giúp RPS cao hơn.** | Có thể chỉ nhiều requests lỗi hơn tới DB/vendor. | Dependency outbound RPS, goodput, latency/429, data. |
| **Retry-After làm mọi client thử lại cùng lúc.** | Herd tại một thời điểm sau backoff cố định. | Retry histogram theo giây, synchronization, jitter. |
| **Queue chính rỗng.** | Công việc có thể chuyển in-flight/DLQ hoặc ack sớm. | Business ledger, DLQ, attempts/job, reconciliation. |
| **Một cohort có p99 xanh nhưng không có mẫu.** | Có thể traffic bị route đi hoặc telemetry lỗi. | Coverage, client synthetic, accepted/attempt counts. |
| **Phần lớn request retry thành công cuối cùng.** | Có thể hoàn tất quá deadline, tốn tải cao, tạo charge trùng. | On-time outcome, attempts per logical, duplicate checks. |

**Kết luận quan trọng của phần nhận diện:** Retry không phải “lỗi thứ cấp nhỏ” khi nó nhân tổng tải. Cần coi retry attempts là **một luồng traffic riêng có ngân sách**, cùng mức quan trọng quan sát như first attempts, queue age, goodput và deadline misses.

## 15. Triage retry storm: tìm nguồn nhân tải trước khi scale

Một cuộc điều tra hiệu quả bắt đầu từ **tác động người dùng**, sau đó lần theo số lần thử. Không nên bắt đầu bằng “CPU cao thì tăng pods” hoặc “vendor lỗi thì tăng số lần retry”.

### 15.1. Mười bước kiểm tra

1. **Xác minh tác động thật:** logical checkouts không hoàn tất, deadline misses, timeout phía client, 429/503, pending thanh toán và phản ánh khách hàng.
2. **Xác minh telemetry:** cùng cửa sổ, cùng region/route/tenant, counters không reset bất thường; có đủ mẫu cho kết luận không?
3. **Đo nhu cầu mới:** logical operations mới theo thời gian, so baseline/ngày/chiến dịch. Tách số thao tác người dùng khỏi HTTP attempts.
4. **Đo attempts ở từng hop:** client → gateway, gateway → checkout, checkout → payment và async workers. Tính attempts/first attempts và attempts/logical operation khi có join đúng.
5. **Tìm lỗi kích hoạt:** connect timeout, read timeout, 429, 503, circuit breaker, lease expiry, transaction conflict, fail-final. Đối chiếu mốc bắt đầu.
6. **Kiểm tra cấu hình:** max attempts **tổng cộng**, backoff, jitter, Retry-After, total deadline, SDK defaults, feature flags, config rollout.
7. **Xác định saturation:** dependency quota, pool pending/acquisition, worker queue, CPU/throttle, in-flight, queue oldest age và rate limit.
8. **Tìm nhóm kích hoạt:** client version, region, payment method, tenant hoặc consumer group nào có retry tỷ lệ cao khác thường?
9. **Đánh severity/declare:** rủi ro tiền/dữ liệu, phạm vi người dùng và tác động hiện tại quyết định phản ứng; không đợi chứng minh RCA.
10. **Chọn mitigation có bảo vệ dữ liệu:** người thực hiện, người duyệt, phạm vi, rollback, chỉ số trước/sau và mốc kiểm tra.

### 15.2. Cây quyết định rút gọn

~~~mermaid
flowchart TD
    A["RPS / timeout / latency tăng"] --> B["Số logical operations mới có tăng tương ứng?"]
    B -->|"Có"| C["Nhu cầu thật tăng: kiểm tra capacity và retry đồng thời"]
    B -->|"Không"| D["Tìm attempts/operation tăng ở hop nào"]
    C --> D
    D --> E{"Retry chủ yếu do lỗi gì?"}
    E -->|"429/503/quota"| F["Kiểm tra overload: budget, Retry-After, admission"]
    E -->|"Timeout/reset"| G["Kiểm tra deadline, unknown outcome, latency và retry policy"]
    E -->|"Poison/requeue"| H["Kiểm tra broker lease, max attempts, DLQ và redrive"]
    E -->|"Không rõ"| I["Xác minh metric, SDK mặc định, client version, trace"]
    F --> J["Bảo vệ dependency + tính đúng dữ liệu"]
    G --> J
    H --> J
    I --> J
    J --> K["Mitigate từng bước, đo goodput và retry amplification"]
    K --> L["Backlog/đối soát và cohort recovery guard"]
~~~

Sơ đồ là **trật tự tìm giả thuyết**, không phải máy xác nhận RCA. Có thể có cả nhu cầu tăng thật **và** retry storm, hoặc timeout phát sinh từ network rồi được retry khuếch đại ở gateway.

### 15.3. Ma trận giả thuyết và phép phản chứng

| Quan sát | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo hoặc phản chứng |
|---|---|---|
| Logical demand giữ ~300/s, outbound payment từ ~330 lên ~1.500/s. | Payment retries tăng mạnh. | First/retry counters, trace attempt IDs, SDK version và error causes. |
| Client app mới có attempts/operation gấp nhiều lần bản cũ. | Rollout thay đổi retry loop/client UX. | Feature flag, policy, cohort success, tần suất bấm lại. |
| Gateway outbound tăng, checkout ingress tăng nhưng client ingress ổn. | Proxy retry upstream. | Gateway attempt logs/config, status/timeout, trace hops. |
| Payment 429 tăng sau khi application scale. | Tổng concurrency vượt quota provider. | Quota/accepted/rejected tại provider, pool/circuit breaker, instance count. |
| Server success log tăng trong khi khách timeout. | Unknown outcome và response bị mất/chậm. | Ledger, upstream reference, client deadline, end-to-end traces. |
| Retry giảm sau policy update nhưng goodput không cải thiện. | Tải không còn là bottleneck chính, dependency vẫn lỗi. | Provider health, DB wait, circuit state, final failure/pending. |
| Queue depth giảm nhưng DLQ và attempts/job tăng. | Poison/requeue hoặc chuyển nhánh. | Delivery histories, final outcomes, DLQ reasons. |
| Một nhóm ít traffic có 100% final failures, tổng error rate thấp. | Incident theo cohort quan trọng bị che. | Synthetic, cohort sample, business impact/risk. |

### 15.4. Nhật ký điều tra tránh hindsight bias

~~~text
09:05 DETECTED
Checkout completion SLI giảm; client timeouts và payment attempts tăng.
Hiện biết: 300 logical checkouts/s gần baseline; payment outbound tăng.
Chưa biết: nhà cung cấp chậm trước hay retry policy mới nhân tải trước.

09:08 DECLARED
IC được chỉ định, SEV2 tạm theo ảnh hưởng; chia nhóm app/payment/data.
Comms lên kế hoạch cập nhật; Scribe lưu evidence và mốc đánh giá.

09:12 HYPOTHESIS
Nghi retry chồng tại gateway + payment SDK sau read timeout.
Evidence: trace có nhiều outbound attempts/logical checkout và pool pending.
Chưa xác nhận: đã có charge trùng hay chưa; data owner đang đối soát.
~~~

Trong hệ thống thực cần lưu **ngày, múi giờ, actor, nguồn, mức chắc chắn và next action**. Không sửa lại câu “nghi” thành “đã biết chắc” sau khi postmortem tìm được nguyên nhân.

## 16. Phân cấp severity và tổ chức Incident Command

Retry storm không có severity cố định theo số attempts. Severity cần dựa trên **tác động người dùng, phần dịch vụ thiết yếu, thời gian, phân đoạn, nguy cơ dữ liệu và khả năng giảm thiểu** theo policy nội bộ.

| Tình huống | Điều phải xem | Ứng phó phù hợp |
|---|---|---|
| Attempts tăng 20%, goodput và deadline success bình thường, dependency còn headroom. | Có phải regression cần theo dõi/ticket thay vì incident? | On-call triage, đánh giá guard và chỉnh policy theo quy trình. |
| Retry loop làm một payment method timeout với nhiều khách. | Nhóm quan trọng bị ảnh hưởng dù aggregate còn khỏe? | Declare/escalate theo phạm vi và business criticality. |
| Retry đẩy database/vendor quá quota, checkout nhiều vùng thất bại. | Tác động dây chuyền, backlog và nguy cơ sập thêm. | Incident Command đa đội, điều phối containment cấp tốc. |
| Có dấu hiệu charge trùng hoặc trạng thái chuyển tiền không rõ. | Rủi ro tài chính/dữ liệu có thể nghiêm trọng với rất ít mẫu. | Kích hoạt quy trình bảo vệ dữ liệu/thanh toán, không đợi đủ p95 samples. |
| RPS tăng do bot hoặc polling vô ý, không có user impact. | Phạm vi, khả năng gian lận, false positive chặn nhầm. | Triage phối hợp Security khi cần, không tự gọi SEV cao. |

### 16.1. Vai trò và sản phẩm đầu ra

| Vai trò | Trách nhiệm trong retry storm |
|---|---|
| **Incident Commander (IC)** | Giữ một nguồn điều phối chính; phân scope/severity; quyết định mục tiêu giảm tác động, thẩm quyền thay đổi và state; duy trì nhịp cập nhật. |
| **Technical Lead** | Lập bản đồ retries theo hops, phân tích saturation, đề xuất policy/mitigation có rollback, kiểm chứng hiệu quả kỹ thuật. |
| **Client/gateway owner** | Xác minh retry policy, HTTP deadlines, proxy behavior, canary/rollback, tác động cohort. |
| **Application/service owner** | SDK retries, concurrency, business semantics, circuit breaker, idempotency và logs. |
| **DB/vendor/broker SME** | Quota/capacity, connection pool, 429/503, lease/DLQ, đường xử lý an toàn. |
| **Data/payment owner** | Reconciliation, unknown outcomes, duplicate/missing effects, giải quyết giao dịch treo. |
| **Communications Lead** | Nói rõ tác động checkout, cách kiểm tra trạng thái và giờ cập nhật; không khuyến khích retry liên tục. |
| **Scribe** | Timeline, nguồn metrics/traces, giả thuyết, phê duyệt thay đổi, kết quả và handoff. |

Trong đội nhỏ có thể kiêm vai trò, nhưng **quyền phê duyệt thao tác payment, database, retry policy production và redrive** phải tuân thủ change/incident policy. IC điều phối không phải giấy phép bỏ qua guard dữ liệu.

### 16.2. Một incident hay nhiều incident?

Retry storm có thể phát alert CPU, pool, gateway 503, payment 429 và queue lag. Nếu cùng đợt tác động, **liên kết các alert vào một incident có workstreams** giúp tránh trùng IC và chỉnh policy xung đột. Chỉ tách một incident mới khi **tác động thực sự độc lập, có phạm vi phục hồi riêng** hoặc policy yêu cầu; vẫn cần liên kết causal chain khi có bằng chứng.

## 17. Mitigation: cắt vòng khuếch đại theo cách có thể đảo ngược

| Hướng can thiệp | Khi đáng cân nhắc | Rủi ro và điều kiện an toàn | Bằng chứng sau hành động |
|---|---|---|---|
| **Giảm số attempts/operation** | Retry nhiều tầng nhân tải. | Không chặn cả initial traffic cần phục vụ; unknown payment outcome vẫn phải đối soát. | Retry attempts giảm, dependency giảm tải, logical goodput không xấu đi. |
| **Bật retry budget/tokens** | Cần giới hạn retries toàn service/tenant. | Fairness, giới hạn khác nhau cho critical operations; budget hết không đồng nghĩa success. | Exhausted count rõ, retry amplification hạ, đúng SLA ưu tiên. |
| **Backoff/jitter và tôn trọng Retry-After** | Nhiều retries cùng thời điểm; upstream rate limit. | Không gọi trước hạn; không giữ quá deadline. | Retry rate bớt đỉnh đồng bộ, 429/timeouts giảm. |
| **Rollback SDK/proxy retry config** | Có bằng chứng rollout đổi attempts. | Gateway/client version compatibility và hành vi in-flight. | Attempts/hop và on-time outcomes cải thiện. |
| **Circuit breaker + limited probes** | Dependency thất bại kéo dài, mỗi call tốn connection. | Fail fast vẫn làm khách không hoàn tất; half-open probe không tạo recovery herd. | Downstream bớt overload, tỷ lệ phục vụ phục hồi theo từng bước. |
| **Targeted concurrency/admission cap** | Pool/quota downstream cạn. | Rejected users là impact; phải đo 429/503, có fairness. | Goodput của accepted traffic tăng, rejected demand có kế hoạch phục vụ. |
| **Tạm dừng batch/traffic không thiết yếu** | Workload phụ cạnh tranh DB/vendor với checkout. | Backlog công việc phụ cần owner/deadline. | Critical goodput tăng, backlog phụ được kiểm soát. |
| **Tăng capacity ở đúng bottleneck** | CPU/worker thực sự giới hạn, downstream còn headroom. | Scale app có thể nhân concurrency/connection tới vendor. | Total goodput tăng, dependency quota/latency không xấu hơn. |
| **Routing/failover có kiểm soát** | Chỉ một vendor/region suy giảm, nơi khác còn quota. | Split-brain, charge trùng, quota tuyến mới và data consistency. | Cohort cũ/mới đều phục vụ đúng, đối soát pass. |
| **Cô lập poison jobs/DLQ** | Async redelivery loop chặn công việc còn lại. | DLQ vẫn là outstanding business impact, cần owner/redrive. | Các jobs hợp lệ tiến lên, lỗi được kiểm kê/giải quyết. |
| **Dừng/tạm khóa thao tác ghi nguy cơ trùng** | Có nghi ngờ side effect financial trùng hoặc mất. | Gián đoạn sản phẩm, cần quyết định của data/payment owner. | Không sinh duplicate mới, ledger được đối soát và đường phục hồi an toàn. |

### 17.1. Thứ tự thực hành gợi ý

Khi dependency đang sụp vì retry amplification:

1. **Bảo vệ tính đúng của các thao tác ghi**; với unknown outcome, không gửi charge mới thiếu idempotency.
2. **Đánh dấu phạm vi retry đang nhân tải** và giảm những retry vô ích nhất có thể đảo ngược nhanh.
3. **Cô lập dependency và giới hạn concurrency** để tránh overload lây lan tới các luồng quan trọng.
4. **Kiểm tra dependency có thực sự hồi phục công suất** rồi nới giới hạn theo từng bước.
5. **Xử lý pending, DLQ và giao dịch cần đối soát**, không xem tải giảm là đủ.

Thứ tự có thể thay đổi theo rủi ro; một hệ thống thanh toán có dấu hiệu charge trùng cần ưu tiên bảo vệ dữ liệu trước khi cố tăng throughput.

### 17.2. Mỗi thao tác phải có “action card”

~~~yaml
incident_id: INC-RETRY-026
state: RESPONDING
severity: SEV2
action_id: MIT-04
hypothesis: 'SDK + gateway retry chồng khi payment read timeout'
confidence: probable_not_confirmed
scope: 'Checkout card vùng A, production'
owner: 'Checkout Technical Lead'
decision_owner: 'Incident Commander'
approval_required: 'Change approver theo policy'
change:
  type: reduce_retry_budget
  max_total_payment_attempts_per_logical_operation: 2
  respect_deadline: true
  keep_idempotency_reference: true
risks:
  - 'Giao dịch lỗi tạm thời có thể cần xử lý theo đường pending'
  - 'Unknown payment outcome không được phát charge mới'
rollback: 'Khôi phục policy đã duyệt nếu guard kỹ thuật/nghiệp vụ xấu đi'
expected_effects:
  - 'Payment attempts/logical checkout giảm'
  - 'Provider 429, pool wait và timeout giảm'
  - 'Unique checkout success đúng hạn tăng'
  - 'Không tăng duplicate/missing charges'
review_at: '2026-12-01T09:20:00+07:00'
~~~

Đây là **bản ghi quyết định minh họa**, không phải file cấu hình ứng dụng dùng được nguyên xi. Phải xác minh số 2 ở đây nghĩa là **2 attempts tổng**, không phải 2 retries cộng 1 initial, và xem nó được thực thi **ở những hop nào**.

### 17.3. Guard rollback của mitigation

Không chỉ rollback khi CPU tăng. Cần nhìn **logical goodput giảm ngoài dự kiến, tỷ lệ lỗi cuối tăng, các luồng ưu tiên bị từ chối, duplicate/data mismatch, queue age hoặc ảnh hưởng lan sang vùng khác**. Nếu biện pháp gây rủi ro mới, IC và technical owner phải dừng/nắn hành động, giữ audit và thông báo scope thay đổi.

## 18. Ví dụ thiết kế retry policy và pseudocode có giới hạn

### 18.1. Policy mô tả ở mức học tập

~~~yaml
retry_policy_example:
  operation: capture_payment
  owner: checkout_service
  production_policy_requires_review: true
  client:
    max_total_attempts: 1
    on_unknown_outcome: query_existing_operation_status
  gateway:
    max_total_attempts: 1
    allow_automatic_retry_for_payment_post: false
  payment_sdk:
    max_total_attempts: 2
    retryable_classes:
      - safe_connect_transient
      - rate_limit_with_valid_retry_after_and_budget
    non_retryable_classes:
      - invalid_payload
      - unauthorized
      - confirmed_business_failure
    require_idempotency_key: true
    require_remaining_deadline: true
    max_per_attempt_timeout_ms: 1200
    exponential_backoff_base_ms: 100
    backoff_cap_ms: 1000
    jitter: full
    shared_retry_budget: payment_dependency_budget
  cross_cutting:
    preserve_logical_operation_id: true
    do_not_charge_again_on_unknown_outcome_without_status_check: true
    track_first_attempts_and_retries_separately: true
    emit_budget_exhaustion_and_final_outcomes: true
    retain_reconciliation_path: true
~~~

**Không triển khai nguyên xi.** Chính sách thực tế phụ thuộc contract của payment provider, API idempotency, thời hạn thanh toán và mức độ an toàn khi retry từng error class. Một số nhà cung cấp có cơ chế tự retry và phản hồi khác, phải được đọc và xác minh trước khi áp dụng.

### 18.2. Pseudocode nguyên tắc

~~~text
function execute_with_bounded_retry(logical_op, deadline, policy):
    stable_key = get_or_create_idempotency_key(logical_op)
    first_attempt = true

    for attempt_no from 1 to policy.max_total_attempts:
        remaining = deadline - monotonic_now()
        if remaining <= policy.min_safe_remaining:
            return final_or_pending_status(logical_op)

        if not first_attempt:
            if not retry_budget.try_consume(logical_op.scope):
                record_retry_budget_exhausted()
                return final_or_pending_status(logical_op)

        result = call_dependency(
            idempotency_key = stable_key,
            timeout = min(policy.attempt_timeout, remaining)
        )
        first_attempt = false

        if result.confirmed_business_success:
            return confirmed_success(result)

        if result.business_outcome_unknown:
            confirmed = query_status_by_stable_reference(stable_key)
            if confirmed.is_final:
                return confirmed
            if not policy.safe_to_repeat_ambiguous_request:
                return pending_reconciliation(logical_op)

        if not is_retryable_under_contract(result, logical_op):
            return final_or_pending_status(logical_op)

        if attempt_no == policy.max_total_attempts:
            return final_or_pending_status(logical_op)

        delay = compute_exponential_backoff_with_jitter(attempt_no)
        delay = respect_valid_retry_after_minimum(delay, result)
        if deadline - monotonic_now() <= delay + policy.min_safe_remaining:
            return final_or_pending_status(logical_op)

        sleep_cancellable(delay)

    return final_or_pending_status(logical_op)
~~~

Đây **không phải chương trình chạy**. Đặc biệt:

- **Initial attempt** không tiêu thụ ngân sách retry bổ sung trong ví dụ; nếu có admission budget riêng, nó phải được kiểm soát ở bước khác.
- **Timeout có thể là unknown outcome**, nên việc tự retry chỉ an toàn khi hợp đồng upstream bảo đảm idempotency hoặc đã xác minh trạng thái. Hàm query_status_by_stable_reference có thể phải theo quy trình riêng.
- Retry-After phải được **giải mã theo HTTP contract** và không gọi trước thời điểm tối thiểu; thời gian ngủ còn bị chặn bởi deadline.
- Hàm final_or_pending_status phải **trả trạng thái thật** và tạo đường đối soát khi còn nghi vấn, không biến timeout thành confirmed failure.
- Cancellation không luôn hủy được side effect upstream; phải giữ ledger để xử lý kết quả đến trễ.
- Retry budget “chia sẻ” giữa process/regions cần giải quyết khả năng phân tán, race conditions và quota có hiệu lực thực. Nếu token service down, fallback phải theo chính sách an toàn được phê duyệt.

### 18.3. Kiểm thử trước khi bật policy

| Ca kiểm thử | Điều cần chứng minh |
|---|---|
| Kết nối lỗi **trước khi gửi request**. | Retry có budget/backoff và không vượt deadline. |
| Upstream đã charge nhưng response bị mất. | Retry không tạo charge trùng; trạng thái unknown được đối soát. |
| 429 kèm Retry-After. | Client không thử quá sớm, có jitter/phân tán và dừng theo deadline. |
| Dependency trả 503 liên tục. | Circuit breaker/budget bảo vệ upstream; không có retry vô hạn. |
| Hai attempts cùng logical key chạy song song. | Idempotency chống side effect trùng, outcome hợp đồng nhất quán. |
| SDK + gateway cùng bật retry. | Tổng outbound attempts bị giới hạn theo chính sách mong muốn. |
| Consumer crash giữa commit và ack. | Redelivery được dedup/đối soát; không tạo đơn/charge trùng. |
| Traffic thấp hoặc mất telemetry. | No-data không bị tô xanh như recovery. |

## 19. PromQL minh họa giám sát retry storm

Các metric sau chỉ **giả định** để minh họa cách đặt phép đo. Tên và nhãn phải được thay theo instrumentation thật; không mặc định mọi hệ thống đều xuất metric này.

### 19.1. Attempts ở cùng hop và retry ratio

Giả sử counter **payment_outbound_attempts_total** tăng cho **mỗi lần gọi thực sự** tới payment provider, có nhãn attempt_kind là first/retry và cùng các chiều service/region/payment_method:

~~~promql
# Tổng payment outbound calls/second:
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{service="checkout"}[5m])
)

# Retry calls/second tại cùng hop:
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{
    service="checkout",attempt_kind="retry"
  }[5m])
)

# Tổng attempts / first attempts ở cùng hop trong cửa sổ.
# Đây là proxy của amplification, không phải join cohort logic chính xác:
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{service="checkout"}[5m])
)
/
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{
    service="checkout",attempt_kind="first"
  }[5m])
)
~~~

Tỷ số cuối chỉ có ý nghĩa khi một **first attempt tại hop đó** được định nghĩa nhất quán, mẫu số đủ lớn và không bị thay đổi đáng kể bởi backlog/cửa sổ. Nó có thể bị méo khi retries thuộc operations từ cửa sổ trước, một operation không đi tới payment hoặc dữ liệu sampling không đầy đủ.

Khi cần hệ số **theo đúng logical operation**, nên dùng bảng events/tracing có join theo logical ID và kiểm soát privacy.

### 19.2. Errors, budget và kết quả nghiệp vụ

~~~promql
# Tỷ lệ 429 của tất cả payment outbound attempts đã ghi outcome:
sum(rate(payment_outbound_attempts_total{
  service="checkout",status_class="429"
}[5m]))
/
sum(rate(payment_outbound_attempts_total{
  service="checkout"
}[5m]))

# Số lần retry budget bị chặn:
sum by (dependency, region) (
  rate(retry_budget_exhausted_total{service="checkout"}[5m])
)

# Logical checkout thành công cuối, units operations/second:
sum by (region) (
  rate(checkout_logical_final_outcomes_total{
    outcome="success"
  }[5m])
)

# Logical checkout final failure / mọi logical outcomes đã kết thúc:
sum by (region) (
  rate(checkout_logical_final_outcomes_total{outcome="failure"}[5m])
)
/
sum by (region) (
  rate(checkout_logical_final_outcomes_total[5m])
)
~~~

**Cảnh báo:** Một counter attempts nếu chỉ tăng khi service **nhận HTTP response** có thể không đếm được connect timeout; instrument phải ghi **mỗi attempt cùng outcome cuối**. status_class="429" ở đây là ví dụ label theo mã cụ thể, không phải quy ước exporter chung. Denominator bằng 0 phải hiển thị **không đủ dữ liệu**, không coi là error rate 0 và hệ thống khỏe.

Tỷ lệ final failure trên outcomes đã kết thúc **không bao gồm pending**; cần thêm pending/unknown logical operations và deadline misses để đánh tác động trong giai đoạn sự cố.

### 19.3. Latency và trạng thái bão hòa

~~~promql
# p95 dependency response của những attempts hoàn tất, đơn vị giây:
histogram_quantile(
  0.95,
  sum by (le, region) (
    rate(payment_attempt_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)

# Kết nối đang chờ mượn pool nếu đã instrument:
sum by (region) (
  db_pool_pending_acquires{service="checkout"}
)

# Số logical checkouts đang ở trạng thái unknown/pending:
sum by (region) (
  checkout_pending_logical_operations{service="checkout"}
)
~~~

Histogram của **attempts đã kết thúc** có thể **bỏ qua in-flight và client-side timeouts**. Không so p95 trước/sau nếu một bên lọc thành công, bên kia tính mọi outcome. Histogram cổ điển phải gộp bucket cùng ngữ nghĩa, đơn vị và le trước khi tính percentile; **không lấy trung bình p95 giữa pods**.

### 19.4. Dashboard tối thiểu trong Incident Bridge

| Hàng | Biểu đồ | Mục đích |
|---|---|---|
| **Impact** | Logical checkout final success đúng hạn, errors, pending/unknown, duplicate suspected. | Người dùng/dữ liệu đang thế nào? |
| **Demand** | New logical operations, first attempts và outbound attempts theo hop. | Đỉnh tải đến từ nhu cầu hay retry? |
| **Amplification** | Attempts/first attempts theo cohort, retry reasons, attempt-number histogram. | Chính sách nào đang nhân calls? |
| **Dependency** | Vendor latency, 429/503, quota, circuit state, DB pool pending. | Có bão hòa do retries không? |
| **Control** | Budget exhaustion, rejected rate, backoff distribution và traffic shift. | Guard giảm storm hay chỉ giấu lỗi? |
| **Async hậu quả** | Queue retry, oldest age, DLQ, reconciliation. | Việc còn tồn hoặc cần sửa dữ liệu? |
| **Change timeline** | Deploy, config/SDK version, retry policy rollout, failover. | Mốc liên quan để kiểm chứng giả thuyết. |

## 20. SQL phân tích attempts theo cohort thật

Khi dữ liệu metric không thể liên kết attempts qua nhiều cửa sổ, truy vấn trên logical operation ledger và attempt events có thể đưa ra hệ số theo cohort. Ví dụ SQL kiểu **PostgreSQL** với bảng giả định:

- **logical_operations**: mỗi operation duy nhất, accepted_at, region, payment_method, final_status, deadline_at, completed_at.
- **payment_attempts**: attempt_id, logical_operation_id, attempted_at, outcome; **mỗi payment SDK call ở cùng hop có đúng một record**.

~~~sql
WITH cohort AS (
  SELECT
      operation_id,
      region,
      payment_method,
      final_status,
      deadline_at,
      completed_at
  FROM logical_operations
  WHERE accepted_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
    AND accepted_at < TIMESTAMPTZ '2026-12-01 09:05:00+07'
),
attempts_per_operation AS (
  SELECT
      c.operation_id,
      COUNT(a.attempt_id) AS attempt_count
  FROM cohort c
  LEFT JOIN payment_attempts a
    ON a.logical_operation_id = c.operation_id
  GROUP BY c.operation_id
)
SELECT
    c.region,
    c.payment_method,
    COUNT(*) AS logical_operations,
    SUM(a.attempt_count) AS payment_attempts,
    AVG(a.attempt_count::numeric) AS attempts_per_logical_op,
    COUNT(*) FILTER (
      WHERE c.final_status = 'success'
        AND c.completed_at <= c.deadline_at
    ) AS completed_on_time,
    COUNT(*) FILTER (
      WHERE c.final_status IN ('pending', 'unknown')
    ) AS unresolved
FROM cohort c
JOIN attempts_per_operation a USING (operation_id)
GROUP BY c.region, c.payment_method;
~~~

**Điều kiện diễn giải:**

1. Phải chờ cohort đủ thời gian **qua deadline và telemetry ingestion delay** để đánh giá final outcomes; những operations pending chưa thể coi là thành công hay thất bại cuối.
2. Record attempts phải ở **cùng hop**; nếu bảng payment_attempts có cả attempts ở gateway và SDK, phải lọc đúng trước khi tính.
3. Một operation có **0 payment attempts** nếu bị chặn trước khi tới payment; khi đó AVG trên toàn cohort trả lời “payment calls per logical checkout”, không đồng nhất với “retries per operation đã đi tới payment”.
4. Một payment attempt có thể được ghi hai lần do logging retry; cần dedup theo attempt_id đã thiết kế và tính đúng phạm vi.
5. Không đưa raw IDs, payment references hoặc dữ liệu cá nhân vào báo cáo công khai; dùng kho phân tích có quyền và aggregate theo nhóm hợp lệ.

### Kiểm tra cơ cấu lưu lượng

Nếu version v3 chiếm 80% requests sau rollout và có retry ratio cao, số attempts tổng tăng có thể do **hai tác động**: traffic mix dịch chuyển và policy v3 khác. Phân tích **attempts/logical op trong từng version và vùng**, thêm số mẫu/cohort coverage, để tránh kết luận sai từ biểu đồ aggregate.

## 21. Tình huống xuyên suốt: checkout bị khuếch đại tải ở payment provider

**Bối cảnh giả định:** Checkout tại vùng A tiếp nhận khoảng **300 logical payment operations/s** trong giờ cao điểm, phần lớn thanh toán thẻ. Một SDK version mới và chính sách proxy có retries. Payment provider bắt đầu phản hồi chậm; timeout kích hoạt retries chồng lớp. Công suất có thể phục vụ hữu ích ở provider trong request mix hiện tại vào khoảng **600 calls/s** trước khi latency/429 suy giảm mạnh. Các con số và mốc dưới đây chỉ là **tình huống học tập**, không phải số liệu hệ thống thật hoặc một severity threshold chung.

### 21.1. Số liệu ở ba thời điểm

| Chỉ số | 08:55 — bình thường | 09:06 — retry storm | 09:20 — sau giới hạn retry ban đầu |
|---|---:|---:|---:|
| **New logical checkouts/s** | 300 | 300 | 300 |
| **Payment outbound first calls/s** | ~300 | ~300 | ~300 |
| **Payment outbound retry calls/s** | ~30 | ~1.200 | ~150 |
| **Payment outbound total calls/s** | ~330 | ~1.500 | ~450 |
| **Attempts/first calls tại hop** | ~1,1 | ~5,0 | ~1,5 |
| **Logical checkout goodput/s** | ~297 | ~120 | ~245 |
| **Client timeout/deadline misses** | Nền thấp | Tăng rõ | Giảm nhưng chưa hết |
| **Provider 429/5xx và pool wait** | Thấp | Cao | Bắt đầu giảm |
| **Pending/unknown transactions** | Ổn định/thấp | Tăng | Cần tiếp tục đối soát |

**Giải thích:**

- Từ 300 first calls/s và 1.200 retry calls/s, tổng payment outbound là **1.500 calls/s**; tỷ số tại hop là **1.500/300 = 5**. Đây là mức rate xấp xỉ trong cửa sổ, không phải hệ số cohort chính xác.
- Nhu cầu mới không tăng: vẫn khoảng **300 logical checkouts/s**. Vì vậy không thể gọi outbound 1.500/s là “khách hàng tăng 5 lần”.
- Payment provider chịu khoảng 1.500 offered calls/s trong khi công suất đã biết với workload tương ứng khoảng 600/s. Thừa tải **không có nghĩa đúng 900 calls/s sẽ vào queue**: có request bị từ chối, timeout trước khi tới, được drop hoặc đang in-flight.
- Tại 09:20, giới hạn retry làm total calls giảm còn ~450/s, dependency có thêm dư địa để xử lý, logical goodput tăng từ ~120 lên ~245/s. Tuy vậy, ~55 logical checkouts/s tương ứng chưa thành công ở tỷ lệ vận hành minh họa, có thể bao gồm pending/failure/timeout; **chưa được gọi Resolved**.

**Không lấy 245/300 làm tỷ lệ hoàn tất cuối của chính cohort 09:20** nếu 245 successes/s gồm các đơn accepted trước đó đang được xả tồn. Khi cần đánh success rate đúng hạn, phải đo **operations accepted trong cùng cohort và outcomes tại deadline** như mục 20.

### 21.2. Timeline sự cố

| Thời gian (UTC+07:00) | Quan sát/Quyết định | Điều đội trực được biết tại mốc đó |
|---|---|---|
| **08:55** | Tình trạng bình thường; ~300 logical/s và ~330 outbound payment calls/s. | Baseline và dashboards sẵn có. |
| **09:00** | Rollout SDK/proxy configuration cho một nhóm; payment provider có dấu hiệu latency dao động. | Change marker, **chưa kết luận nguyên nhân duy nhất**. |
| **09:02** | Client deadline misses và payment pool wait bắt đầu tăng. | Ước lượng **impact start** từ RUM/traces. |
| **09:05** | Alert good-event ratio và outbound retry attempts phát; on-call xác minh. | **DETECTED**; logical demand không tăng tương ứng. |
| **09:06** | Outbound ~1.500/s, ~5 attempts/first call; logical goodput ~120/s. | Nghi retry amplification; provider 429 và p99 tăng. |
| **09:08** | IC declare SEV2 tạm theo phạm vi checkout, huy động checkout/gateway/payment/data. | IC, Technical Lead, Comms, Scribe, kênh và next update. |
| **09:12** | Traces cho thấy retry ở gateway và SDK trên cùng logical checkout; một số timeout có unknown outcome. | Giả thuyết chồng retries mạnh hơn; chưa xác nhận duplicate charge. |
| **09:15** | IC phê duyệt giảm proxy retry cho capture payment, giới hạn budget SDK và concurrency; giữ idempotency. | Mitigation owner, approver, rollback và data guard. |
| **09:18** | Calls tới provider giảm, pool wait/429 giảm; logical goodput bắt đầu tăng. | Biện pháp có hiệu quả ban đầu, **vẫn có người dùng lỗi**. |
| **09:20** | Outbound ~450/s, goodput ~245/s, pending/unknown chưa hết. | **MITIGATING**, không tuyên bố phục hồi hoàn toàn. |
| **09:24** | Data owner kiểm tra charge references, rà giao dịch pending và retry overlap; không bật replay tự động. | Đối soát có kiểm soát, theo dõi duplicate/missing effects. |
| **09:30** | Provider ổn định hơn, rate limit dần về nền; đội nới điều tiết từng bước có guard. | Theo dõi nhóm được nới, các vùng nhận tải và quota. |
| **09:34** | Payment outbound ~330/s, goodput ~297/s, on-time outcomes mới đạt ngưỡng. | First-call traffic phục vụ tốt; vẫn phải xác minh tồn đọng. |
| **09:38** | Ledger và các giao dịch từng pending được xử lý/đối soát theo policy; không còn lỗi dữ liệu chưa được quản lý ngoài tiêu chí. | Business/data owner ký nhận evidence. |
| **09:40** | IC chuyển **MONITORING** với cửa sổ 20 phút liên tục và cảnh báo tái phát. | Mọi nhóm đã biết bị ảnh hưởng có tín hiệu đại diện. |
| **09:50** | Attempts ratio, provider errors, goodput, client deadline và backlog ổn; chưa có dấu hiệu tái phát. | Đang Monitoring, chưa xác nhận Resolved. |
| **10:00** | Đủ 20 phút ổn định, E2E và reconciliation pass; IC xác nhận **RESOLVED**. | Recovered decision với timestamp, source và scope. |
| **10:05** | Communications Lead gửi thông báo đã xác nhận phục hồi. | Mốc public update **khác** recovered_at. |
| **10:15** | Đóng điều phối, chuyển action items về chủ sở hữu. | CLOSED, postmortem và kiểm thử tiếp tục. |

### 21.3. Giải thích các quyết định

**Lúc 09:06:** RPS tới payment tăng ~4,5 lần so với baseline (~1.500/330), nhưng lượng logical checkout **không tăng**. Điều tra ưu tiên retries trước khi đề xuất scale app.

**Lúc 09:12:** Dữ liệu traces cho thấy retries chồng tầng, nhưng timeout có thể **đã xảy ra sau khi provider commit**. Đội phải giữ idempotency và đối soát trước khi gửi lại các giao dịch ở trạng thái unknown. Nếu có dấu hiệu charge trùng, severity/quy trình dữ liệu phải được nâng theo policy.

**Lúc 09:15:** Giảm retry budget/concurrency giúp hạn chế khuếch đại tại nơi nghẽn; kỹ thuật này cũng có thể khiến một số requests trả pending/failed sớm hơn. Do đó điều cần chứng minh là **unique business success đúng hạn tăng, người dùng bị từ chối/timeout giảm, không tạo side effect trùng**.

**Lúc 09:20:** Giảm outbound calls không chứng minh recovery. Goodput vẫn thấp hơn nhu cầu minh họa, các khoản thanh toán chưa rõ kết quả vẫn cần xử lý, nên trạng thái phù hợp là **đang giảm tác động**.

**Lúc 09:40:** Chỉ khi provider ổn, retries về ngưỡng, **toàn bộ nhóm từng ảnh hưởng và hậu quả dữ liệu** đã được kiểm tra thì IC mới vào Monitoring. Cửa sổ cần có sample/hoạt động đủ đại diện; không lấy 20 phút không có traffic làm bằng chứng.

### 21.4. Mốc thời gian

- Impact start ước lượng **09:02**; detected **09:05** → detection delay **3 phút**.
- Declare **09:08** → từ detected tới declare **3 phút**.
- Mitigation action **09:15**; cải thiện nhìn thấy **09:18** → hai mốc khác nhau.
- Monitoring **09:40–10:00** → **20 phút** ổn định minh họa.
- Impact start tới recovered decision **09:02–10:00 = 58 phút** theo quy ước tình huống.
- Public update **10:05**, Closed **10:15** không tự cộng vào downtime nếu user impact đã được xác nhận kết thúc.

Đây là thời lượng **một incident**, không phải MTTD/MTTR trung bình. Nếu postmortem tìm thấy impact end thực tế sớm hơn lúc quyết định recovered, cần ghi cả **impact end dựa trên evidence** và **decision time** theo convention, tránh sửa lặng lẽ lịch sử.

### 21.5. Những phương án không nên làm thiếu kiểm chứng

| Phương án vội vàng | Vì sao rủi ro | Thay bằng |
|---|---|---|
| Tăng checkout pods gấp 5. | Tăng concurrency tới payment provider đã sát quota. | Kiểm tra bottleneck và giảm attempts trước. |
| Tăng timeout từ 3 lên 30 giây. | In-flight và pool hold tăng, client deadline vẫn vượt. | Thiết kế deadline/hop budgets, async khi hợp đồng cho phép. |
| Retry mọi response 503 ngay lập tức. | Tạo feedback loop và herd. | Budget, backoff/jitter, Retry-After, breaker. |
| Tắt hoàn toàn kiểm tra idempotency để tăng throughput. | Charge trùng/mất tính đúng dữ liệu. | Giữ guard và đối soát, hy sinh peak throughput nếu cần bảo vệ giao dịch. |
| Đóng incident vì vendor 429 giảm. | Người dùng còn pending và dữ liệu chưa được xác minh. | Goodput, deadlines, unknown outcomes, reconciliation, Monitoring. |
| Gửi yêu cầu khách tự bấm lại liên tục. | Có thể tạo tải mới và thao tác thanh toán trùng. | Hướng dẫn kiểm tra trạng thái trước khi gửi lại. |

## 22. Guard chuyển Monitoring và Resolved

### 22.1. Khi nào có thể chuyển Monitoring?

Chỉ nên chuyển khi:

- Tốc độ attempts/operation đã giảm tới dải an toàn so với baseline **và chính sách thực**.
- Dependency errors, 429, latency, pool/queue saturation được kiểm soát.
- **Logical goodput và on-time completion** cải thiện đủ theo SLO, không chỉ attempt RPS giảm.
- Rejected logical demand, client timeouts, pending/unknown và DLQ còn lại được đánh giá tác động rõ.
- Rủi ro **duplicate/missing transactions** có guard, data owner và kế hoạch đối soát.
- Có **monitoring owner, thời lượng, phạm vi cohort, dấu hiệu tái phát và nhịp cập nhật**.

Monitoring là **giai đoạn xác minh ổn định**, không phải quyết định dịch vụ đã phục hồi hoàn toàn.

### 22.2. Recovery evidence pack

| Lĩnh vực | Bằng chứng cần có | Điều không đủ để tuyên bố Resolved |
|---|---|---|
| **User journey** | Tỷ lệ logical operations thành công đúng hạn trên các cohort đã ảnh hưởng. | HTTP 200/202 hoặc latency p95 request thành công. |
| **Attempts amplification** | First/retry rate, attempts/operation, budgets và policy hoạt động đúng. | RPS giảm vì client bỏ cuộc hoặc gateway từ chối hết requests. |
| **Dependency** | Provider 429/5xx/timeouts, pool pending, latency và quota trong ngưỡng. | CPU app thấp hoặc circuit breaker trả 503 nhanh. |
| **Admission/rejection** | Tác động bị 429/503 đã giảm về mức chấp nhận, có coverage/fairness. | Backend ổn nhưng một nhóm vẫn không được phục vụ. |
| **Async hậu quả** | Retries/requeues, oldest age, DLQ và unresolved logical jobs được xử lý theo policy. | Queue chính rỗng hoặc retry attempts bằng 0. |
| **Dữ liệu** | Reconciliation xác nhận không còn duplicate/missing/unknown ngoài tiêu chí đã duyệt. | Không có alert dữ liệu mới hoặc log success của service. |
| **Phân đoạn** | Region/payment method/client version/tenant từng bị ảnh hưởng đã xác minh. | Aggregate success rate che nhóm nhỏ. |
| **Coverage** | Có số mẫu/transactions đại diện hoặc synthetic hợp lệ, telemetry healthy. | Không có request trong cửa sổ rồi coi khỏe. |
| **Độ ổn định** | Đủ thời gian hoặc chu kỳ nghiệp vụ đại diện liên tục; có guard tái phát. | Một điểm metric xanh hoặc rollback trả về 200. |
| **Quyết định** | Technical Lead + data/business owner xác nhận, IC ghi recovered_at/source. | Bot tự chuyển Resolved khi một alert hết firing. |

### 22.3. Khi nào phải tiếp tục incident?

Nếu **payment outage đã hết nhưng một nhóm đơn vẫn ở trạng thái unknown** gây tác động đáng kể, có thể vẫn cần giữ incident mở hoặc quản lý công việc tồn như một workstream có tiêu chí rõ; không được che dưới nhãn “đã phục hồi hoàn toàn”. Cách phân biệt **công việc hậu kiểm được chấp nhận** và **tác động đang diễn ra** phải theo chính sách dịch vụ.

Nếu retry tăng lại trong cửa sổ Monitoring, IC cần quay lại **RESPONDING**, kiểm tra policy và **bắt đầu lại cửa sổ ổn định** khi quy định yêu cầu liên tục. Nếu đã Resolved mà lỗi tái phát, ghi sự kiện và quyết định **reopen hoặc tạo incident liên kết** theo policy; không xóa quyết định cũ.

## 23. Truyền thông khi retry storm ảnh hưởng thanh toán

Người dùng thường không cần biết “gateway đã nhân calls 5 lần”, nhưng cần biết **tính năng nào chậm/thất bại, trạng thái giao dịch có thể chưa rõ và họ nên làm gì để tránh thao tác trùng**.

### 23.1. Thông báo ban đầu

> **09:10 — Đang điều tra.** Một phần người dùng đang gặp tình trạng thanh toán chậm hoặc không nhận được kết quả xác nhận. Đội kỹ thuật đang kiểm tra khả năng xử lý và tính đúng của các giao dịch liên quan. Nếu giao dịch chưa có kết quả, vui lòng kiểm tra trạng thái đơn trước khi thực hiện lại; chúng tôi sẽ cập nhật tiếp lúc 09:25.

### 23.2. Thông báo đang giảm tác động

> **09:21 — Đang giảm tác động.** Chúng tôi đã điều chỉnh cơ chế thử lại và lưu lượng xử lý thanh toán; tỷ lệ phản hồi chậm đang giảm. Một số giao dịch trước đó vẫn cần được xác minh trạng thái cuối, nên chúng tôi chưa xác nhận dịch vụ phục hồi đầy đủ. Cập nhật tiếp lúc 09:35.

### 23.3. Thông báo Monitoring

> **09:42 — Đang theo dõi.** Các giao dịch thanh toán mới đang hoàn tất ổn định hơn. Đội ngũ tiếp tục kiểm tra các nhóm từng bị ảnh hưởng, giao dịch đang chờ và dữ liệu liên quan để xác nhận khôi phục đầy đủ. Cập nhật tiếp lúc 10:00.

### 23.4. Thông báo Resolved

> **10:05 — Đã xác nhận phục hồi.** Dịch vụ thanh toán được xác minh hoạt động ổn định trở lại lúc 10:00, sau khi đội kỹ thuật điều chỉnh cơ chế xử lý yêu cầu và kiểm tra giao dịch đầu-cuối. Những giao dịch liên quan đã được đối soát hoặc xử lý theo quy trình đã xác định. Chúng tôi tiếp tục phân tích để ngăn sự cố tương tự.

**Không công bố root cause chưa xác minh** hoặc chi tiết credential, reference giao dịch, tên tenant và rủi ro dữ liệu nội bộ chưa được phép chia sẻ. Khi phát hiện phạm vi lớn hơn, Communications Lead phải cập nhật ngôn từ và mốc mới; không tiếp tục dùng thông báo “chỉ bị chậm” nếu xuất hiện lỗi thanh toán hoặc giao dịch trùng đã được xác nhận.

## 24. Postmortem không đổ lỗi và cải tiến hệ thống

Một postmortem có chất lượng không dừng ở câu “kỹ sư bật retry sai” hay “nhà cung cấp thanh toán yếu”. Phải giải thích **vì sao retry chồng lớp được cho phép, ai có thể thấy attempts thực, tại sao tải bị khuếch đại, và những guard nào thiếu hoặc không có hiệu lực**.

### 24.1. Câu hỏi cần trả lời

1. **Tác động:** bao nhiêu unique users/logical operations bị chậm, timeout, không hoàn tất đúng hạn, cần đối soát hoặc bị side effect trùng?
2. **Trigger:** sự kiện khởi đầu là vendor slowdown, mạng, deploy, SDK/default config hay traffic change nào? Bằng chứng và độ chắc chắn?
3. **Amplification path:** client, gateway, SDK, DB driver, queue/consumer đã retry như thế nào; giới hạn tổng attempts thực tế?
4. **Feedback:** khi attempts tăng, dependency latency, 429, pool wait và goodput thay đổi theo thứ tự nào; điều gì là nguyên nhân/hệ quả?
5. **Deadline:** timeout mỗi hop và deadline tổng có nhất quán, cancellation có hoạt động, Retry-After có được tôn trọng?
6. **Semantics:** những thao tác nào không idempotent, có unknown outcome, duplicate, missing hoặc out-of-order side effects?
7. **Observability:** vì sao dashboard ban đầu thấy RPS tăng như nhu cầu thật? Có tách first/retry và logical outcome không?
8. **Rollout:** thử nghiệm/canary trước release có mô phỏng vendor 429/timeout và multi-layer retry không?
9. **Incident Command:** quyết định nào dựa trên dữ liệu tại thời điểm đó, phê duyệt nào cần và có handoff đủ thông tin không?
10. **Mitigation:** biện pháp nào giảm attempts nhưng chưa khôi phục business success; có tác động phụ do rate limit/failover không?
11. **Recovery:** dữ liệu và nhóm ít traffic có được kiểm tra, thời gian Monitoring đủ đại diện không?
12. **Prevention:** retry budget, idempotency, guardrails, dashboard, runbook và game day nào cần bổ sung và kiểm chứng?

**Không đổ lỗi** không có nghĩa không mô tả rõ quyết định. Nên chỉ ra bối cảnh: SDK từng được dùng cho calls đọc an toàn, nhưng áp vào capture payment; gateway có retry mặc định; không ai thấy **tổng attempts qua chuỗi**, còn alert chỉ theo 5xx. Hành động tốt phải sửa **rào chắn thiết kế/quy trình** thay vì chỉ nhắc “cẩn thận hơn”.

### 24.2. Action items với tiêu chí nghiệm thu

| Khoảng trống | Hành động cụ thể | Owner minh họa | Kiểm chứng |
|---|---|---|---|
| Không có attempts/logical op theo hop. | Instrument first vs retry, reason và logical outcome theo cohort có bảo vệ. | Observability/checkout owner | Trong test multi-layer retry, dashboard thấy đúng amplification. |
| SDK và proxy cùng retry POST payment. | Rà soát retry ownership, disable/giới hạn đúng tầng và thêm review rule. | Gateway + payment owner | Fault injection cho thấy tổng payment attempts không vượt budget. |
| Retry đồng pha sau 503/429. | Thêm jitter, tuân thủ Retry-After, rate limit và controlled breaker probes. | Platform/SDK owner | Test 10.000 simulated clients không tạo đỉnh retry đồng loạt. |
| Timeout làm lẫn confirmed fail với unknown. | Bổ sung trạng thái pending/reconciliation và idempotency key end-to-end. | Payment/data owner | Mất response sau charge không tạo charge trùng, ledger đúng. |
| Scale app làm provider 429 tăng. | Guard autoscale theo dependency capacity, outbound concurrency budget. | SRE/platform owner | Load test scale pods không làm giảm provider goodput. |
| Queue main rỗng nhưng DLQ có đơn. | Bổ sung pending/DLQ/side-effect checks vào recovery checklist. | Order worker/data owner | Game day DLQ tăng: IC không được Resolved khi dữ liệu chưa xử lý. |
| Một client version storm nhưng aggregate đẹp. | Thêm SLI và sample count theo client cohort/payment method. | Mobile/observability owner | Test lỗi v3 được phát hiện dù tổng error rate thấp. |
| Runbook chỉ có “retry nhiều hơn”. | Viết playbook theo error class, budget, deadline, action owner và rollback. | Reliability owner | Game day xử lý storm thành công không cần suy đoán policy. |
| Truyền thông khuyến khích bấm lại. | Soạn thông điệp kiểm tra trạng thái giao dịch, quy trình hỗ trợ. | Comms/product owner | Diễn tập unknown payment outcome, không hướng dẫn tạo charge mới. |

Tất cả action items trong hệ thống thật cần **owner cụ thể, deadline, mức ưu tiên, ticket và test chấp nhận**. Không đánh dấu “đã sửa retry” hoàn thành khi mới thay đổi một biến cấu hình mà chưa kiểm tra tổng attempts và business outcomes.

## 25. Game day: diễn tập retry storm có kiểm soát

Một buổi diễn tập hiệu quả phải kiểm tra **khả năng phát hiện, quyết định, thay đổi an toàn, truyền thông và phục hồi**, chứ không chỉ biểu đồ HTTP RPS.

### 25.1. Kịch bản nhiều bước

1. **Baseline:** 300 logical operations/s, ~330 payment calls/s, p95 và goodput đạt mục tiêu.
2. **Transient slowdown:** thêm latency ở payment mock/test dependency, một số attempts timeout.
3. **Multi-layer retry:** bật retry ở proxy và SDK test, quan sát amplification so với logical demand.
4. **Retry synchronization:** nhiều simulated clients cùng nhận 503/Retry-After; xem herd và jitter.
5. **Unknown business outcome:** mock payment đã commit nhưng response mất; kiểm thử idempotency/ledger.
6. **Circuit breaker:** dependency lỗi kéo dài; xác minh breaker fail fast và half-open probes không tạo thundering herd.
7. **Admission/retry budget:** giới hạn attempts, đối chiếu outbound load, goodput và rejected logical demand.
8. **Async hậu quả:** tạo một số retry jobs/poison messages, kiểm tra DLQ, redrive và duplicate guards.
9. **Hồi phục dependency:** nới traffic từng phần, đo groups và capacity, xác minh không tăng lỗi thứ cấp.
10. **Monitoring/Resolved:** kiểm tra 20 phút hoặc chu kỳ đủ đại diện, business ledger, data reconciliation, truyền thông và handoff.

### 25.2. Kịch bản lỗi bổ sung

| Inject | Điều đội trực phải phát hiện |
|---|---|
| **Timeout nhưng charge thành công** | Unknown outcome, phải query status và giữ idempotency. |
| **429 với Retry-After** | Không retry sớm; có jitter/staggering tránh herd. |
| **Client v3 retry 5 lần, v2 chỉ 1** | Khoanh vùng cohort và cấu hình, không gọi traffic tăng thật. |
| **Gateway retry + SDK retry chồng** | Tính được bound và attempts thực ở payment hop. |
| **Scale app tăng thêm pool connections** | Downstream headroom và quota trước khi scale. |
| **Circuit breaker fail fast** | p95 đẹp nhưng user success xấu vẫn là tác động. |
| **Queue depth rỗng vì DLQ** | Recovery guard chặn Resolved giả. |
| **Không có samples trong một vùng** | Synthetic và telemetry coverage, không coi zero traffic là healthy. |

### 25.3. Thang kiểm chứng

- Đội **xác định logical operations khác HTTP attempts** và mỗi hop retry.
- Có **mốc tác động, phát hiện, công bố** và đánh severity dựa người dùng/dữ liệu.
- Đặt giả thuyết đúng, có **bằng chứng phản chứng** thay vì kết luận theo RPS.
- Thao tác giảm tải có **owner, approver, scope, rollback và data guard**.
- Phát hiện **attempts/logical tăng** và không tự scale app vào vendor cạn quota.
- Không tạo **side effects trùng** khi timeout sau commit hoặc redelivery.
- Truyền thông **không khuyến khích retry vô hạn**, có mốc cập nhật và scope.
- Monitoring/Resolved kiểm tra **goodput, deadlines, DLQ, unknown và data**.
- Postmortem có **hành động kiểm chứng được**, thay vì chỉ trách cá nhân.

Không chạy mass retries, artificial vendor failures, replay hàng loạt hoặc unknown-charge injection trên production đang phục vụ khách hàng nếu chưa có kế hoạch cô lập, phê duyệt, khả năng rollback và bảo vệ dữ liệu.

## 26. Runbook khẩn cấp cho người trực

~~~text
1. CONFIRM USER IMPACT
   Logical checkout success, deadline misses, client timeout, data risk.

2. VALIDATE SIGNAL
   Metric source, samples, window, cohort; telemetry healthy?

3. SPLIT TRAFFIC
   New logical operations vs first/retry attempts at each hop.

4. FIND AMPLIFICATION
   Gateway, service SDK, client, broker, retry reasons and versions.

5. IDENTIFY TRIGGER & BOTTLENECK
   429/503/timeout, vendor quota, DB pool, queue, CPU, connection wait.

6. CHECK RETRY SEMANTICS
   Max total attempts, backoff/jitter, Retry-After, deadline, budget.

7. PROTECT BUSINESS DATA
   Idempotency, unknown outcome, pending, duplicate, DLQ, ledger.

8. DECLARE / ORGANIZE
   Impact-based severity; IC, Tech Lead, dependency/data owners, Comms.

9. MITIGATE SAFELY
   Scope, owner, approver, reduce retries, concurrency, breaker, rollback.

10. VERIFY EFFECT
    Attempts ratio + goodput + timeout + 429/503 + pool/queue + data.

11. RESTORE GRADUALLY
    Probe dependency, release admission with guard, no recovery herd.

12. MONITOR & RESOLVE
    Cohort coverage, stable window, E2E, reconciliation and IC approval.

13. COMMUNICATE & LEARN
    User impact messages, handoff, blameless postmortem, game day.
~~~

### 26.1. Checklist cho Incident Commander

- [ ] Đã tách **nhu cầu giao dịch thật, first attempts, retry attempts và business goodput**?
- [ ] Biết **tầng nào retry** (client/proxy/app/SDK/DB/queue), policy và max **total attempts** ở từng tầng?
- [ ] Có bảng **attempts/logical hoặc attempts/first attempts** đúng cohort/hop và sample count?
- [ ] Đã xác minh **trigger lỗi và nguồn saturation** với bằng chứng, không chỉ dựa CPU/RPS?
- [ ] Có theo dõi **429/503, timeouts, Retry-After, circuit breaker và budget exhaustion**?
- [ ] Các thao tác ghi có **idempotency, stable reference, pending/unknown và đường đối soát**?
- [ ] Đã kiểm tra **client deadline và timeout ở mỗi hop** trước khi thay đổi số retries?
- [ ] Mọi mitigation có **owner, người duyệt, phạm vi, rollback, tác động kỳ vọng và next check**?
- [ ] Khi giới hạn retry/admission, có ghi **nhu cầu hợp lệ bị từ chối hoặc không hoàn tất**?
- [ ] Khi scale/failover, đã đánh giá **dependency headroom/quota, phiên và tính nhất quán dữ liệu**?
- [ ] Có **retry queue, in-flight, DLQ, duplicate/missing side effects** chưa xử lý?
- [ ] Có kiểm tra từng **vùng, payment method, client version và tenant trọng yếu** từng bị ảnh hưởng?
- [ ] Monitoring có **cửa sổ, owner, sample coverage, tiêu chí quay RESPONDING**?
- [ ] IC xác nhận **Resolved theo business E2E và reconciliation**, không chỉ attempt RPS hạ?
- [ ] Communications Lead đã thông báo **tác động, cách kiểm tra trạng thái và mốc cập nhật**?
- [ ] Postmortem có **owner và test nghiệm thu** cho những guard thiếu?

## 27. Sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách thay thế |
|---|---|---|
| **RPS cao = có thêm khách hàng.** | Có thể mỗi logical operation phát nhiều attempts. | First/retry theo hop và unique business operations. |
| **Mỗi thư viện được retry 3 lần nên tổng 3 lần.** | Retry chồng tầng có thể nhân lên nhiều lần. | Bound toàn chuỗi, một owner và global/local budgets. |
| **Retry mọi 5xx ngay.** | 5xx có thể kéo dài hoặc báo overload. | Error classification, backoff/jitter, deadline và circuit breaker. |
| **429 thì cứ gửi lại ngay.** | Làm rate limiting nặng hơn. | Respect Retry-After, quota, jitter và budget. |
| **Timeout nghĩa là charge chưa xảy ra.** | Response có thể mất sau commit. | Idempotency, status inquiry, reconciliation. |
| **Tăng timeout giúp hết lỗi.** | In-flight/pool tăng và deadline nghiệp vụ vẫn vi phạm. | Total deadline, per-hop budget và async path nếu hợp lệ. |
| **Thêm pods là tăng capacity bất kỳ dependency.** | Vendor/DB quota không tăng cùng app. | Kiểm tra bottleneck và concurrency budget. |
| **p95 giảm sau breaker = recovered.** | 503 trả nhanh làm latency aggregate giảm. | Logical goodput, on-time, errors/rejections. |
| **Retry budget exhausted nghĩa là hệ thống khỏe.** | Các retries bị chặn không tạo thành công nghiệp vụ. | Theo dõi pending/failure và trải nghiệm. |
| **Đẩy jobs vào DLQ là đã xử lý.** | Hàng nghìn business operations vẫn chưa hoàn tất. | DLQ owner, redrive/idempotency, reconciliation. |
| **Không có requests ở cohort = cohort khỏe.** | Routing thay đổi hoặc thiếu telemetry. | Sample coverage, synthetic và kết quả E2E. |
| **Ước lượng attempts bằng tổng traffic nhiều hop / orders.** | Fan-out và khác cửa sổ làm sai mẫu số. | Cùng hop, cohort, correlation IDs và semantics rõ. |
| **Retry toàn bộ event stream sau timeout.** | Trùng side effects, quá tải và sai thứ tự. | Kiểm kê đã commit, scope replay, dedup và phê duyệt. |
| **Tắt mọi retry vĩnh viễn.** | Mất resilience với lỗi transient thật. | Retry phân loại lỗi, có deadline/budget, kiểm chứng tỷ lệ thành công. |
| **Quy cá nhân “bật retry sai”.** | Bỏ sót SDK defaults, lack of budgets và rollout test. | Blameless RCA về rào chắn, quan sát và tổ chức. |

## 28. Bài tập tự kiểm tra và đáp án

### Bài 1 — Khuếch đại ba tầng

Client tối đa 3 attempts tổng, gateway tối đa 2 cho mỗi client attempt, payment SDK tối đa 2 cho mỗi gateway attempt. Trong tình huống tất cả đều đi đến payment và liên tục thất bại, giới hạn calls tới payment cho một logical checkout là bao nhiêu?

**Đáp án:** \(3\times2\times2=12\) calls/logical checkout ở trường hợp xấu. Đây là **bound**, không phải số thật luôn đạt; deadline, backoff và abort có thể cắt bớt. Cần đo các attempts ở payment hop để xác nhận.

### Bài 2 — Không nhầm attempts với người dùng

Một hệ thống có 300 logical operations/s, payment outbound từ 330 lên 1.500 calls/s, còn logical demand không đổi. Có thể kết luận người dùng tăng khoảng 4,5 lần không?

**Đáp án:** **Không.** Outbound calls tăng ~\(1500/330\approx4{,}55\) lần nhưng logical demand không tăng. Điều tra retry amplification, fan-out, SDK/proxy policy và dependency errors.

### Bài 3 — Tính attempts/first attempts

Trong một cửa sổ đã đo đúng một hop, payment có 300 first attempts/s và 1.200 retry attempts/s. Hệ số attempts/first attempts xấp xỉ bao nhiêu?

**Đáp án:** \((300+1200)/300=5\). Đây là **proxy tại một hop trong cửa sổ**, không phải hệ số theo cùng accepted cohort nếu retries có thể thuộc operations cũ.

### Bài 4 — “3 retries” khác “3 attempts”

Một tài liệu ghi “max_retries=3”, tài liệu khác ghi “max_total_attempts=3”. Nếu initial attempt được tính riêng trong max_retries, mỗi policy cho phép tối đa bao nhiêu calls?

**Đáp án:** max_retries=3 có thể cho phép **4 calls** (1 initial + 3 retries); max_total_attempts=3 cho phép **3 calls**. Phải xác minh contract/config của thư viện thật trước khi deploy.

### Bài 5 — Xác suất lỗi trong mô hình đơn giản

Với xác suất lỗi độc lập 0,6 cho mỗi attempt và giới hạn 3 attempts tổng, số attempts kỳ vọng theo mô hình lý tưởng là bao nhiêu?

**Đáp án:** \(1+0{,}6+0{,}6^2=1{,}96\). **Không dùng kết quả này như forecast thực của storm**, vì lỗi cùng dependency thường tương quan và retries làm capacity/lỗi thay đổi.

### Bài 6 — Hết deadline có nên retry?

Client còn 200 ms trước deadline, trong khi payment attempt kế tiếp theo contract có thể cần tới 700 ms và backoff tối thiểu còn 100 ms. Có nên gửi lại?

**Đáp án:** **Không nên** theo policy có deadline tổng. Tác vụ không có đủ ngân sách thời gian; phải trả trạng thái hợp lệ và quản lý pending/unknown nếu business side effect chưa được xác minh.

### Bài 7 — HTTP 429 và Retry-After

Nhà cung cấp trả HTTP 429 và yêu cầu thử lại **không trước 10 giây**. Client cố retry ở giây thứ 1. Điều gì sai?

**Đáp án:** Vi phạm tín hiệu điều tiết, làm overload nặng hơn. Client phải tuân thủ mốc tối thiểu, cân nhắc jitter **không gọi sớm**, budget và deadline; nếu deadline hết trước khi được retry, dừng hoặc chuyển trạng thái phù hợp.

### Bài 8 — Thundering herd

10.000 clients cùng timeout và retry chính xác sau 5 giây. Vì sao exponential backoff cố định vẫn có thể gây storm?

**Đáp án:** Các clients có thể **đồng pha** và gửi cùng một thời điểm, tạo burst tiếp theo. Cần jitter/staggering, rate/concurrency budget, circuit breaker và giảm tải tại dependency.

### Bài 9 — Charge thành công nhưng response timeout

Payment provider đã ghi giao dịch thành công, response bị mất và checkout chỉ thấy read timeout. Có nên tạo một lệnh thanh toán mới với ID khác?

**Đáp án:** **Không.** Đây là unknown outcome ở phía checkout; phải dùng **stable idempotency key/business reference** và tra cứu/đối soát, không tự khởi tạo charge mới có nguy cơ trùng.

### Bài 10 — Circuit breaker làm p95 đẹp hơn

Sau breaker, p95 response đã hoàn tất từ 2,5 giây còn 30 ms nhưng 40% checkout nhận 503. Có thể tuyên bố phục hồi?

**Đáp án:** **Không.** Fail fast làm responses lỗi nhanh hơn; logical success, deadline misses và rejected demand vẫn xấu. Có thể là containment nhưng chưa phải user recovery.

### Bài 11 — Scale app khi vendor quota cạn

Provider chịu hữu ích khoảng 600 calls/s; payment attempts hiện là 1.200/s, gateway 429 tăng. Thêm checkout pods x5 có bảo đảm khôi phục không?

**Đáp án:** **Không.** Scale app không tăng quota provider, có thể nhân pool/concurrency và làm storm nặng hơn. Ưu tiên giảm retry attempts, kiểm soát concurrency, quota, retries có budget và kiểm tra capacity thực.

### Bài 12 — Tính ngân sách retry

Chính sách minh họa cấp tối đa 100 retry attempts bổ sung cho 1.000 first attempts trong một khoảng. Nếu 300 initial attempts timeout, có được retry cả 300 ngay không?

**Đáp án:** **Không theo ngân sách minh họa.** Chỉ tối đa 100 retry attempts được cấp trong phạm vi budget đó, phân bổ theo policy/ưu tiên/deadline; số 10% là ví dụ chứ không phải chuẩn chung.

### Bài 13 — Queue retry và thành công nghiệp vụ

100 logical orders mỗi đơn được xử lý ba attempts: hai lần lỗi và lần thứ ba thành công. Tổng attempts, retry attempts và logical successes?

**Đáp án:** **300 attempts**, **200 retry attempts**, **100 logical successes**. Đếm 300 thành công hoặc coi 200 retries là 200 đơn mới là sai.

### Bài 14 — DLQ không phải success

Queue chính còn 0 sau khi 5.000 payment jobs được chuyển sang DLQ; nhiều khách chưa xác nhận giao dịch. Có được Resolved?

**Đáp án:** **Không** nếu tác động nghiệp vụ chưa được quản lý theo guard. Cần kiểm kê DLQ, owner, kiểm tra trạng thái payment, redrive có idempotency và đối soát trước khi xác nhận phục hồi.

### Bài 15 — So sánh before/after đúng cohort

Dashboard lấy retries trong 09:10–09:15 chia logical operations mới của 09:10–09:15, nhưng nhiều retries thuộc orders được nhận từ 09:00. Tỷ số này có chính xác là attempts/logical operation không?

**Đáp án:** **Không.** Đây chỉ là rate ratio dễ bị lệch khi backlog/retries qua cửa sổ. Muốn hệ số theo cohort phải join attempts thuộc **chính logical operations được nhận trong cohort**.

### Bài 16 — Một payment method bị lỗi

Retry storm chỉ ảnh hưởng payment card vùng A với lưu lượng 3%, p95 tổng checkout vẫn bình thường. Có được bỏ qua vì aggregate khỏe?

**Đáp án:** **Không.** Phải xem tỷ lệ deadline success, timeout, duplicate/unknown và tác động của nhóm cụ thể; severity dựa vào giá trị/rủi ro nghiệp vụ, không chỉ tỷ trọng requests.

### Bài 17 — Tính các mốc sự cố

Tác động bắt đầu 09:02, phát hiện 09:05, declare 09:08, mitigation bắt đầu 09:15, Monitoring 09:40, Resolved 10:00, thông báo 10:05 và Closed 10:15. Tính detection delay và khoảng impact start tới recovered decision.

**Đáp án:** Detection delay **3 phút**; từ 09:02 đến 10:00 là **58 phút**. Các mốc mitigation, public update và Closed phải ghi riêng; không tự là thời điểm hết ảnh hưởng.

### Bài 18 — Khi retry giảm nhưng chưa phục hồi

Sau giảm retry, outbound calls về gần baseline, CPU và DB pool đều ổn. Tuy nhiên 20% giao dịch mới vẫn không hoàn tất đúng hạn và một số charge ở trạng thái unknown. Có thể chuyển Resolved?

**Đáp án:** **Chưa.** Cần kiểm tra nguyên nhân còn lại, logical goodput/deadline, dependency, pending/unknown và đối soát. Tải bớt khuếch đại mới là **mitigation**, chưa chứng minh trải nghiệm và dữ liệu đã phục hồi.

## 29. Kết luận

**Retry storm là một vấn đề điều khiển tải và tính đúng nghiệp vụ, không chỉ là một biểu đồ lỗi HTTP.** Một logical operation có thể trở thành nhiều attempts qua client, gateway, service SDK và queue. Khi dependency chậm, những attempts này có thể tự làm suy giảm công suất, tăng timeout và sinh thêm retry — một vòng phản hồi dương cần được **nhận diện bằng nhu cầu thật, attempts theo hop, retry reasons, saturation và business outcomes**.

Retry đúng cần có **phân loại lỗi, số attempts giới hạn, deadline tổng, backoff có jitter, retry budget và idempotency/đối soát**. Circuit breaker, backpressure, admission control, bulkhead, failover hoặc scale chỉ hữu ích khi được chọn theo đúng bottleneck và có guard cho người dùng bị từ chối cùng dữ liệu có nguy cơ trùng.

Trong incident, Incident Commander phải điều phối các quyết định giảm khuếch đại có người chịu trách nhiệm, quyền phê duyệt, mốc kiểm chứng và đường lui. **Không tuyên bố phục hồi chỉ vì attempts, p95 hay CPU giảm**: cần xác nhận logical operations hoàn tất đúng hạn, các cohort từng lỗi được phục vụ, unknown/DLQ được quản lý an toàn, dữ liệu được đối soát và cửa sổ Monitoring đạt yêu cầu. Sau đó, dùng postmortem không đổ lỗi, runbook và game day để biến vòng lặp retry nguy hiểm thành một cơ chế phục hồi có giới hạn, có thể quan sát và có thể tin cậy.
