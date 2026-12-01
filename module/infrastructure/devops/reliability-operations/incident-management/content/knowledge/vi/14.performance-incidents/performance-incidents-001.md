# Phân biệt tăng độ trễ, giảm thông lượng và tăng tỷ lệ lỗi

Một dịch vụ checkout có thể vẫn trả HTTP 200 cho nhiều yêu cầu nhưng mất **2,5 giây** thay vì **250 mili giây**. Một dịch vụ khác phản hồi cực nhanh với HTTP 503 cho một nửa khách hàng. Dịch vụ thứ ba có số request thành công mỗi giây giảm mạnh, dù dashboard độ trễ của **những request còn hoàn thành** vẫn xanh. Cả ba đều có thể là sự cố hiệu năng, nhưng triệu chứng, phạm vi tác động, cách điều tra và biện pháp giảm thiểu **không giống nhau**.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, chủ đề **Sự cố hiệu năng** cần được nhìn dưới góc độ quản lý incident: phát hiện tác động thật, phân cấp severity, huy động Incident Command khi cần, tìm nguyên nhân mà không suy diễn từ một biểu đồ, giảm thiểu có kiểm soát, xác nhận khôi phục bằng dữ liệu nghiệp vụ và ghi lại quyết định để học hỏi qua postmortem không đổ lỗi, runbook và diễn tập.

**Mục tiêu học tập:** Sau bài này, bạn có thể phân biệt và tính đúng **latency**, **throughput** và **error rate**; nhận ra vì sao một chỉ số đẹp có thể che giấu sự cố; xây dựng bộ quan sát gồm traffic, độ trễ, lỗi, backlog và trải nghiệm người dùng; lựa chọn hành động theo mẫu triệu chứng; và chỉ xác nhận phục hồi khi đủ bằng chứng trên toàn bộ luồng nghiệp vụ bị ảnh hưởng.

## 1. Ba chỉ số trả lời ba câu hỏi khác nhau

| Chỉ số | Câu hỏi trọng tâm | Đơn vị phổ biến | Điều có thể xảy ra khi xấu đi |
|---|---|---|---|
| **Độ trễ (latency)** | *Một yêu cầu hoặc giao dịch mất bao lâu để hoàn thành?* | ms, s; p50, p95, p99. | Người dùng phải chờ, dễ timeout, retry hoặc bỏ tác vụ. |
| **Thông lượng (throughput)** | *Hệ thống hoàn thành được bao nhiêu yêu cầu hoặc công việc trong một đơn vị thời gian?* | requests/s, giao dịch/s, messages/s, jobs/min. | Ít giao dịch được xử lý; đơn hàng, queue hoặc batch tích tụ. |
| **Tỷ lệ lỗi (error rate)** | *Bao nhiêu yêu cầu hoặc giao dịch được xem là thất bại trên một tổng số được định nghĩa rõ?* | %, lỗi/s; đếm số lỗi theo loại. | Khách hàng không hoàn thành được thao tác, phát sinh retry, lỗi dữ liệu hoặc tác động kinh doanh. |

**Đừng xem chúng là ba cách gọi cùng một vấn đề.** Latency thường mô tả **thời gian của một đơn vị công việc**; throughput mô tả **tốc độ hoàn thành nhiều đơn vị công việc**; error rate mô tả **tỷ trọng thất bại trong một mẫu được xác định**. Chúng có thể cùng tăng/xấu đi, hoặc thay đổi độc lập.

Ví dụ:

- p95 tăng từ 200 ms lên 2 giây, throughput và error rate gần như giữ nguyên: dịch vụ **chậm nhưng vẫn trả kết quả**.
- Throughput thành công giảm từ 100 xuống 40 giao dịch/s, error rate nhìn thấy rất thấp: có thể request **bị xếp hàng, bị chặn ở tầng trước hoặc không hoàn thành trong cửa sổ đo**.
- Error rate tăng từ 0,2% lên 20%, p95 trên request **thành công** lại thấp: dịch vụ có thể **fail fast**, trả lỗi ngay thay vì chờ.
- Throughput request được xử lý tăng nhưng số đơn thanh toán thành công không tăng: có thể có **retry storm**, một thao tác nghiệp vụ bị gọi nhiều lần.

### “Tăng độ trễ” không đồng nghĩa “giảm tốc độ xử lý thành công”

Một dịch vụ có thể vẫn hoàn thành 100 yêu cầu/s khi p95 tăng, nếu nó có đủ concurrency và tài nguyên để xử lý nhiều yêu cầu đồng thời. Ngược lại, một dịch vụ trả lỗi ngay có thể báo throughput rất cao nhưng không có giá trị với khách hàng. Vì vậy phải hỏi thêm **loại công việc nào được đếm và kết quả có hữu ích không**.

## 2. Độ trễ: đo từ đâu đến đâu?

### 2.1. Định nghĩa điểm bắt đầu và điểm kết thúc

Độ trễ có nhiều lớp:

| Phép đo | Bắt đầu và kết thúc | Phù hợp khi |
|---|---|---|
| **Client-perceived latency** | Người dùng/gọi API bắt đầu thao tác → nhận được kết quả cuối cùng hoặc timeout. | Đánh giá trải nghiệm thật và SLO hướng người dùng. |
| **Gateway/edge latency** | Gateway nhận request → trả response cho client. | Kiểm tra hành vi ở biên: routing, upstream, rate limit và timeout. |
| **Application service time** | Ứng dụng bắt đầu xử lý → tạo response. | Tìm phần thời gian ứng dụng tiêu tốn, nhưng có thể bỏ qua queue trước app. |
| **Dependency latency** | Bắt đầu gọi DB/cache/vendor → nhận phản hồi hoặc lỗi. | Khoanh vùng dịch vụ phụ thuộc. |
| **End-to-end business duration** | Khách bắt đầu checkout → giao dịch được xác nhận đúng, kể cả xử lý bất đồng bộ nếu thuộc mục tiêu dịch vụ. | Phát hiện API trả 200 nhưng đơn vẫn treo. |
| **Queue wait / processing time** | Message được enqueue → worker bắt đầu xử lý; worker bắt đầu → hoàn thành. | Phân biệt chậm do đợi việc và chậm do thực thi. |

**Không so sánh trực tiếp hai đường đo khác nhau** mà không ghi nhãn. Nếu application p95 là 150 ms còn trải nghiệm người dùng p95 là 2 giây, khoảng chênh có thể nằm ở mạng, gateway, tải phía client, retry hoặc hàng đợi trước app.

Đặc biệt, đo latency của **HTTP response** chưa chắc đo đúng kết quả nghiệp vụ. Một API trả 202 Accepted rất nhanh nhưng batch xử lý đơn mất 20 phút vẫn có thể khiến người dùng chịu tác động.

### 2.2. Vì sao cần p50, p95 và p99 thay vì chỉ trung bình?

Giả định 100 request gồm 95 request nhanh quanh 100 ms và 5 request mất 5 giây. Trung bình sẽ bị kéo lên nhưng **không cho thấy rõ nhóm chậm nhất đang tệ đến đâu**. Phân vị giúp diễn giải phân bố:

- **p50**: khoảng một nửa mẫu có latency không vượt quá giá trị này.
- **p95**: khoảng 95% mẫu không vượt quá giá trị này; khoảng 5% ở đuôi chậm hơn.
- **p99**: khoảng 99% mẫu không vượt quá giá trị này; nhạy với đuôi latency, nhưng dễ dao động khi lưu lượng thấp.

Các phân vị được tính trên **một tập request cụ thể và một cửa sổ thời gian**. p95=800 ms không có nghĩa mỗi request đều mất 800 ms, và cũng không có nghĩa “95% dịch vụ khỏe” nếu 5% còn lại là các giao dịch quan trọng.

**Lưu ý:** Phân vị p95 trên **request thành công** có thể che timeout, vì các request thất bại được loại khỏi mẫu. Để đánh giá incident, phải xem đồng thời:

1. Latency của mọi request **đã kết thúc** nếu hệ thống có đo.
2. Latency của request **thành công**, tách theo endpoint/loại nghiệp vụ.
3. **Timeout, cancellation và request còn đang chờ**, vì chúng có thể không xuất hiện trong histogram của request hoàn thành.
4. Tỷ lệ lỗi và trải nghiệm giao dịch đầu-cuối.

### 2.3. Phân vị và cửa sổ đo có thể gây bẫy

- p99 tại một endpoint chỉ có vài request trong 5 phút có thể thay đổi rất lớn giữa các cửa sổ; cần xem **số mẫu** và synthetic checks.
- Trung bình các p95 của từng pod **không tạo ra p95 toàn hệ thống**. Với histogram tương thích, cần gộp số đếm theo bucket rồi mới tính phân vị.
- Một dashboard với bucket 5 phút có thể làm mờ một đợt timeout kéo dài 40 giây. Khi triage dùng các cửa sổ phù hợp và giữ mẫu đủ để tránh nhiễu.
- Nếu hệ thống chỉ đo request hoàn tất, các yêu cầu bị kẹt có thể không vào số liệu cho tới khi kết thúc hoặc timeout: cần thêm **in-flight requests, queue age và client timeout**.
- Đừng quy latency tăng thành lỗi ứng dụng ngay; **mạng, database, downstream, trình duyệt và retry** đều có thể góp phần.

## 3. Thông lượng: cần tách lưu lượng đến, năng lực hoàn thành và kết quả hữu ích

Cụm từ “RPS giảm” rất dễ bị hiểu sai nếu không biết bộ đếm nằm ở đâu.

| Tên nên dùng | Định nghĩa | Ý nghĩa vận hành |
|---|---|---|
| **Offered load / ingress rate** | Số yêu cầu đến biên dịch vụ trong một đơn vị thời gian. | **Nhu cầu** mà hệ thống đang nhận; có thể gồm retry. |
| **Accepted rate** | Số yêu cầu được nhận để xử lý hoặc enqueue. | Cho biết tải thực đi vào hệ thống sau lọc/rate limit. |
| **Completion throughput** | Số công việc có kết quả kết thúc trong một đơn vị thời gian, kể cả thành công hoặc thất bại nếu được định nghĩa như vậy. | Năng lực cho ra kết quả; cần đi kèm outcome. |
| **Successful throughput / goodput** | Số giao dịch **thành công và có giá trị nghiệp vụ** trong một đơn vị thời gian. | Gần nhất với kết quả người dùng mong muốn. |
| **Failure throughput** | Số yêu cầu thất bại có kết quả kết thúc trong một đơn vị thời gian. | Phần tải đã xử lý nhưng không tạo kết quả thành công. |
| **Backlog/queue depth** | Số công việc đã nhận nhưng chưa hoàn tất. | Tín hiệu khả năng tiếp nhận vượt khả năng phục vụ hoặc xử lý nền bị tắc. |

Nếu số yêu cầu đến tăng từ 100 lên 160/s nhưng số giao dịch thành công giảm từ 100 xuống 80/s, **RPS ingress tăng không có nghĩa hiệu năng tốt hơn**. Có thể phần lớn tải đến là retry và hệ thống đang bị bão hòa.

Nếu RPS completion giảm khi **ingress cũng giảm**, có thể chỉ là ít người dùng/ít công việc hơn, chưa chắc có incident. Cần đối chiếu baseline theo giờ, ngày, kỳ kinh doanh, traffic từ đối tác, chiến dịch và tình trạng upstream.

### 3.1. Công thức và điều kiện áp dụng

Giả sử trong cửa sổ đo dài \(\Delta t\), hệ thống quan sát được:

\[
\text{Completion throughput} = \frac{N_{\text{completed}}}{\Delta t}
\]

\[
\text{Goodput} = \frac{N_{\text{successful business operations}}}{\Delta t}
\]

Đơn vị phải rõ: request/s, order/s hay job/min. Đừng so sánh đơn hàng/s với HTTP requests/s nếu một đơn hàng tạo nhiều HTTP call hoặc retry.

Khi một hệ thống hàng đợi **nhận tất cả công việc**, không hủy và không có công việc mất ngoài số đo, chênh lệch giữa lượng vào và lượng hoàn thành trong một khoảng sẽ làm **backlog thay đổi**:

\[
\Delta Q \approx N_{\text{accepted}} - N_{\text{completed}}
\]

Tuy nhiên, thực tế có thể có **rejection, cancellation, requeue, dead-letter, retry và công việc chuyển nhánh**. Phải kiểm tra luồng dữ liệu trước khi diễn giải chênh lệch này là “toàn bộ request đang nằm trong queue”.

### 3.2. Đừng nhầm throughput với công suất tối đa

Throughput quan sát được 80 request/s không cho biết hệ thống **chỉ có khả năng tối đa 80 request/s** nếu nhu cầu lúc đó cũng chỉ 80 request/s. Muốn hiểu sức chịu tải, cần đối chiếu nhu cầu, utilization, concurrency và thử nghiệm tải có kiểm soát.

**Goodput là chỉ số quan trọng** trong sự cố: một hệ thống trả 10.000 phản hồi lỗi rất nhanh có thể có throughput HTTP cao, nhưng người dùng không hoàn thành thêm giao dịch nào.

## 4. Tỷ lệ lỗi: tử số và mẫu số quyết định kết luận

### 4.1. Công thức cơ bản

Với một tập yêu cầu có kết quả trong cùng phạm vi và cửa sổ:

\[
\text{Error rate} = \frac{N_{\text{failed}}}{N_{\text{total eligible}}} \times 100\%
\]

Nếu 90 request **đã kết thúc**, trong đó 9 được phân loại lỗi, thì **error rate trên các request đã kết thúc = 9/90 = 10%**. Không được tự gọi đó là “10% người dùng thất bại” nếu một người có thể gửi nhiều request.

**Mẫu số phải được nêu rõ:** all requests at edge, completed requests ở app, logical checkout attempts, giao dịch cần đối soát hay unique customers. Các số này có thể khác nhau rất lớn trong một đợt retry.

### 4.2. Lỗi nào cần tính?

| Loại kết quả | Có nên tính là lỗi? | Điều cần ghi rõ |
|---|---|---|
| **HTTP 5xx từ service** | Thường có trong availability/error SLI. | Một số gateway sinh 5xx thay service; cần biết điểm đo. |
| **Client timeout hoặc connection reset** | Thường là thất bại từ góc nhìn khách hàng nếu thao tác không hoàn tất. | Có thể không được service ghi là 5xx; cần telemetry phía client/edge. |
| **HTTP 429/rate limited** | Phụ thuộc SLO và kỳ vọng sản phẩm. | Có thể là load shedding có chủ đích, nhưng vẫn là tác động nếu khách hàng không thực hiện được thao tác. |
| **HTTP 4xx vì input sai** | Thường không tính vào lỗi khả dụng của backend. | Có thể là lỗi logic hoặc thay đổi API nếu 4xx tăng bất thường với request hợp lệ. |
| **HTTP 200 nhưng giao dịch sai hoặc chưa hoàn tất** | Có thể là **lỗi nghiệp vụ nghiêm trọng**. | Cần business SLI/đối soát, không chỉ HTTP code. |
| **Retry thất bại rồi thành công** | Tùy đơn vị đo: attempt-level có lỗi, logical operation-level có thể thành công nhưng chậm. | Cần theo dõi cả tỷ lệ thất bại từng attempt và tỷ lệ hoàn thành cuối cùng. |
| **Request bị cancel** | Tùy nguyên nhân và SLO. | Người dùng bỏ thao tác vì chậm khác với client chủ động hủy vì không còn nhu cầu. |

**Một mã HTTP không đủ để kết luận tác động kinh doanh.** Với thanh toán, một response 500 có thể xảy ra **sau khi tiền đã được ghi**; client retry không kiểm soát có thể gây giao dịch trùng. Ngược lại, HTTP 200 có thể chỉ báo request được nhận chứ không đảm bảo đơn hàng đã xử lý xong.

### 4.3. Cảnh giác khi số request hoàn tất bị giảm

Nếu một phần lớn request đang chờ và chưa timeout, **mẫu số các request hoàn tất sẽ nhỏ**. Error rate tính trên kết quả đã kết thúc có thể tạm thời thấp, trong khi trải nghiệm người dùng vẫn rất tệ. Hãy kiểm tra thêm:

- Lượng ingress và accepted.
- In-flight/concurrency, queue depth và tuổi công việc cũ nhất.
- Số request timeout hoặc không có kết quả theo client.
- Tỷ lệ giao dịch hoàn tất **trước deadline nghiệp vụ**, không chỉ giao dịch cuối cùng trả kết quả.

Khi traffic bằng 0, tỷ lệ lỗi **không phải 0% theo nghĩa dịch vụ khỏe**; phép chia không có mẫu phải được hiển thị là **không đủ dữ liệu**, kèm synthetic và trạng thái nguồn đo.

## 5. Mối quan hệ giữa ba chỉ số: không có quy luật một chiều

Ba hiện tượng thường cùng xuất hiện khi một nút cổ chai bị bão hòa, nhưng quan hệ của chúng phụ thuộc vào **kiến trúc, tải, queueing, timeout, retry và chính sách từ chối tải**.

~~~mermaid
flowchart TD
    A["Nhu cầu cao / retry tăng / dependency chậm"] --> B["Tài nguyên hoặc dependency đến giới hạn"]
    B --> C["Queue và in-flight tăng"]
    C --> D["Latency đuôi tăng"]
    D --> E["Timeout / hủy / retry"]
    E --> F["Tỷ lệ lỗi tăng hoặc goodput giảm"]
    E --> A
    B --> G["Load shedding / fail fast"]
    G --> H["Lỗi tăng nhanh; latency của request hoàn tất có thể thấp"]
    B --> I["Backpressure hoặc giới hạn admission"]
    I --> J["Throughput thành công có thể giảm, dù một số request còn nhanh"]
~~~

### 5.1. Queueing và Little's Law

Trong hệ thống **ổn định ở trạng thái cân bằng** với luồng công việc được đo nhất quán, Little's Law cho quan hệ:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình **đang ở trong hệ thống**.
- \(\lambda\): **thông lượng thực tế hoàn thành** trung bình trong hệ thống ổn định.
- \(W\): thời gian trung bình một công việc ở trong hệ thống, gồm cả chờ và xử lý nếu đã định nghĩa như vậy.

Ví dụ, nếu một hệ thống ổn định hoàn thành 100 công việc/s và thời gian trung bình trong hệ thống là 0,2 s, lượng công việc đồng thời trung bình xấp xỉ **20**. Nếu thông lượng vẫn 100/s nhưng thời gian trung bình lên 1 s, lượng công việc trong hệ thống xấp xỉ **100**, theo cùng phạm vi đo.

**Không áp dụng máy móc công thức để suy luận một incident đang bùng phát**, khi backlog tăng liên tục, lưu lượng biến động mạnh, request bị drop hoặc điểm đo không nhất quán. Trong giai đoạn đó, theo dõi trực tiếp queue/in-flight và dòng vào/ra sẽ hữu ích hơn một phép thế số cho trạng thái cân bằng không tồn tại.

### 5.2. Bốn mẫu kết hợp quan trọng

| Mẫu quan sát | Cách diễn giải có thể đúng | Không được kết luận vội |
|---|---|---|
| **Latency tăng, throughput giữ, error rate giữ** | Hệ thống chậm hơn nhưng concurrency còn đủ; downstream chậm, GC, mạng, lock. | “Không có incident vì số lỗi không tăng.” |
| **Latency tăng, goodput giảm, error rate tăng** | Bão hòa, queueing, timeout, retry hoặc dependency thất bại. | “CPU cao chắc chắn là nguyên nhân gốc.” |
| **Error rate tăng, latency của request hoàn tất giảm** | Fail fast, circuit breaker, 503/429 trả ngay, request chậm không còn vào mẫu thành công. | “Độ trễ giảm nên khách hàng đã phục hồi.” |
| **Throughput giảm, error rate thấp, latency của request đã kết thúc bình thường** | Tải đến giảm tự nhiên; hoặc load bị chặn upstream, công việc bị kẹt/chưa kết thúc. | “Tất cả đều khỏe vì lỗi bằng 0 và p95 thấp.” |

Một mẫu thứ năm thường gặp là **ingress RPS tăng nhưng goodput giảm** do retry storm. Trong mẫu này, chính những yêu cầu cố gắng khắc phục timeout từ phía client có thể làm dependency quá tải hơn; cần đo **logical transaction success**, không chỉ attempt count.

### 5.3. “Triệu chứng đầu tiên” chưa chắc là “nguyên nhân đầu tiên”

Latency p95 có thể tăng trước 5xx và trước khi throughput giảm; điều đó **không chứng minh latency tự gây ra lỗi**. Cũng có thể dependency timeout bắt đầu nhưng chỉ sau khi queue đủ lớn dashboard mới báo p95. Trình tự alert chịu ảnh hưởng từ **ngưỡng rule, cửa sổ, độ trễ thu thập và vị trí đo**.

Trong live incident log, ghi rõ **mốc metric bắt đầu suy giảm, alert phát, người nhận và khi nào xác minh**. Postmortem sau đó đối chiếu để tìm cơ chế, tránh sửa timeline theo kết luận mới.

## 6. Đo ở đúng lớp: người dùng, edge, app, dependency và background

Một dashboard chỉ nhìn vào service có thể bỏ qua lỗi nằm **trước khi request tới app** hoặc **sau khi HTTP trả thành công**.

| Lớp đo | Nên đo gì? | Điểm mù nếu chỉ xem lớp này |
|---|---|---|
| **Client / RUM / synthetic** | Hoàn thành thao tác, thời gian nhìn từ người dùng, timeout, retry, vùng/thiết bị. | Có thể ít mẫu hoặc phụ thuộc coverage của SDK, synthetic. |
| **API gateway / load balancer** | Ingress RPS, status, rejected rate, upstream latency, active requests. | Không thấy kết quả nghiệp vụ sau 202 Accepted. |
| **Application service** | Completed RPS, success/failure outcome, histogram request latency, concurrency, thread pool. | Bỏ sót request bị edge chặn, client hủy trước khi app nhận. |
| **Dependency** | DB query latency, connection pool wait, cache hit/miss, vendor timeout và retry. | Lỗi dependency không luôn có nghĩa khách hàng chịu ảnh hưởng. |
| **Queue / worker** | Enqueue, dequeue, completion, lag, age, retry, dead-letter, idempotency. | Không thấy rõ chậm ở hành trình người dùng nếu job không liên kết business ID. |
| **Business outcome** | Đơn xác nhận thành công, thanh toán đã đối soát, hóa đơn phát hành đúng. | Cần định nghĩa window và tránh đếm trùng giao dịch retry. |

Khi phân tích end-to-end, hãy vẽ **đường đi của một giao dịch**: client → gateway → checkout → payment-gateway → order-worker → kết quả nghiệp vụ. Dùng request/trace ID có kiểm soát để tìm phần latency nằm ở đâu và xem một lỗi có sinh retry hoặc hệ quả thứ cấp không.

### Tách theo phân đoạn

Thống kê tổng có thể che nhóm chịu ảnh hưởng:

- **Route/endpoint:** login khỏe, checkout lỗi.
- **Vùng/zone:** vùng A chậm, vùng B bình thường.
- **Tenant/nhóm khách hàng:** số ít khách VIP lỗi 100% nhưng tổng error rate vẫn thấp.
- **Phương thức thanh toán:** card timeout, chuyển khoản bình thường.
- **Phiên bản/feature flag:** canary routing v2 lỗi, routing v1 khỏe.
- **Loại request:** đọc nhanh nhưng ghi chậm, giao dịch nhỏ ổn còn giao dịch lớn timeout.

Cần có **tối thiểu lưu lượng mẫu** trong mỗi phân đoạn; với vùng ít request, bổ sung synthetic checks hoặc xác minh thực tế. Không “lấy trung bình tất cả” để bỏ qua một nhóm đã được xác định ảnh hưởng.

## 7. Bộ công thức và ví dụ đo thống nhất

Giả sử bảng dưới đây là thống kê minh họa ở **cùng điểm đo đã định nghĩa**, trong các cửa sổ đủ dài để đo được mức hoạt động tương ứng. Đơn vị thông lượng là request/s, p95 tính trên request **thành công** ở checkout, lỗi tính trên **request đã kết thúc**.

| Chỉ số | Bình thường | Trong incident | Sau giảm thiểu, đang theo dõi |
|---|---:|---:|---:|
| **Offered ingress load** | 100/s | 160/s | 110/s |
| **Completion throughput** | 100/s | 90/s | 110/s |
| **Goodput** | 99,8/s | 81/s | 109,45/s |
| **Completed failures** | 0,2/s | 9/s | 0,55/s |
| **Error rate trên completions** | 0,2% | 10% | 0,5% |
| **p95 latency của request thành công** | 250 ms | 2.400 ms | 380 ms |
| **Queue / in-flight** | Ổn định | Tăng rõ, cần điều tra | Giảm về ngưỡng có kiểm soát |

Các con số được chọn để thỏa quan hệ:

~~~text
Bình thường: 99,8 success/s + 0,2 failure/s = 100 completions/s
Incident:    81 success/s + 9 failure/s = 90 completions/s
Sau giảm thiểu: 109,45 success/s + 0,55 failure/s = 110 completions/s

Error rate incident = 9 / 90 = 10%
Throughput hoàn tất giảm: (100 - 90) / 100 = 10%
Goodput giảm: (99,8 - 81) / 99,8 ≈ 18,84%
p95 của request thành công tăng: 2.400 / 250 = 9,6 lần
~~~

**Cảnh báo về diễn giải:** Offered load 160/s trong khi completion 90/s không có nghĩa chính xác 70 request/s đang tăng trong queue nếu không biết **bao nhiêu request được chấp nhận, từ chối, hủy, retry và tác vụ đang dang dở**. Phải xem cả hai biên và sổ đếm tại từng lớp, tránh áp dụng một phép trừ không có giả định.

Nếu 160/s chủ yếu là retry, số **giao dịch checkout logic** người dùng thực sự muốn thực hiện có thể không tăng tương ứng. Cần một goodput theo **logical order/payment ID** để phát hiện retry không mang lại kết quả kinh doanh.

### Ví dụ dễ sai: 200 nhanh hơn nhưng ít người dùng thành công

Sau khi bật circuit breaker, hệ thống trả 503 trong 20 ms cho những request trước đó timeout sau 5 giây. Histogram **của mọi response đã hoàn tất** có thể cho p95 thấp hơn, trong khi tỷ lệ thành công giảm. Đó là **giảm thời gian chờ cho phản hồi lỗi**, không phải phục hồi dịch vụ. Báo cáo phải tách trải nghiệm request thành công và tỷ lệ giao dịch hoàn tất.

## 8. Thiết kế dashboard và cảnh báo cho sự cố hiệu năng

Một trang điều phối hữu ích nên hiển thị cả **trải nghiệm**, **dòng công việc** và **nguyên nhân khả dĩ**:

| Hàng/biểu đồ | Nội dung | Điều cần hỏi khi phát hiện bất thường |
|---|---|---|
| **User journey SLI** | Checkout completion rate, thao tác thành công đúng hạn, RUM/synthetic latency. | Người dùng có làm xong tác vụ không? |
| **Latency distribution** | p50/p95/p99 và histogram, tách success/failure/timeout. | Có nhóm chậm ở đuôi? Có thiếu mẫu vì request chưa hoàn tất? |
| **Traffic & goodput** | Offered, accepted, completed, business success, rejected. | Nhu cầu đang tăng hay năng lực phục vụ đang giảm? |
| **Failure rate & counts** | 5xx, timeout, 429, lỗi nghiệp vụ, số lượng tuyệt đối. | Mẫu số là gì, lỗi thuộc vùng/route nào? |
| **Saturation & concurrency** | CPU, memory, GC, thread pool, DB pool wait, in-flight, connection count. | Có tài nguyên/đường chờ nào đang đến giới hạn? |
| **Async effects** | Queue depth/oldest age, retry, dead-letter, reconciliation. | Có hậu quả kéo dài dù API đã khỏe? |
| **Change & dependency markers** | Deploy, feature flag, config, vendor incident, traffic shift. | Điều gì thay đổi gần thời điểm suy giảm? Chỉ là tương quan hay có bằng chứng? |

### 8.1. Công thức cảnh báo minh họa

~~~text
# Ví dụ biểu diễn policy, không phải cấu hình công cụ:
latency_degraded =
  p95_success_checkout_5m > service_latency_threshold
  AND completed_success_samples_5m >= minimum_sample_size

business_failure_degraded =
  failed_logical_checkouts_5m / eligible_logical_checkouts_5m
    > business_error_threshold
  AND eligible_logical_checkouts_5m >= minimum_sample_size

capacity_warning =
  offered_load_5m > completed_throughput_5m
  AND queue_age_is_rising()

critical_data_risk =
  reconciliation_mismatch_detected()
~~~

**Tên metric, ngưỡng và cửa sổ đều là ví dụ học tập**. Không thể suy ra ngưỡng p95 hay error rate chung cho mọi hệ thống. Một giao dịch tài chính bị ghi trùng có thể cần escalates ngay cả khi lưu lượng thấp và điều kiện “minimum_sample_size” chưa đạt; nhánh rủi ro dữ liệu phải có cơ chế riêng.

### 8.2. Dùng cửa sổ ngắn và dài cùng lúc

- **Cửa sổ ngắn** giúp phát hiện suy giảm đột ngột và phục hồi/tái phát nhanh, nhưng dễ nhiễu khi ít mẫu.
- **Cửa sổ dài** giúp xem xu hướng và tác động bền vững, nhưng có thể làm chậm nhận biết một đợt lỗi ngắn và nghiêm trọng.
- Khi so sánh “trước/sau”, giữ **cùng điểm đo, cùng nhãn, cùng cách phân loại lỗi**. Đổi denominator giữa hai biểu đồ có thể tạo cảm giác cải thiện giả.
- Với một SLO được định nghĩa, có thể dùng **error-budget burn-rate** và nhiều cửa sổ để kích hoạt mức ứng phó phù hợp, nhưng vẫn cần kiểm tra tác động nghiệp vụ và tính hợp lệ của telemetry.

### 8.3. Tham khảo truy vấn kiểu Prometheus

Các đoạn sau **minh họa cách tính** khi hệ thống *đã instrument* metric tương ứng. Tên metric và labels chỉ giả định; cần chỉnh theo hệ thống thực:

~~~promql
# Throughput request đã hoàn tất (request/s) ở checkout:
sum(rate(app_requests_total{service="checkout"}[5m]))

# Goodput dựa trên nhãn outcome có quy ước success:
sum(rate(app_requests_total{service="checkout",outcome="success"}[5m]))

# Error rate của response đã hoàn tất, đơn vị tỷ lệ 0..1:
sum(rate(app_requests_total{service="checkout",outcome="server_error"}[5m]))
/
clamp_min(sum(rate(app_requests_total{service="checkout"}[5m])), 0.000001)

# p95 request thành công (histogram bucket đơn vị giây):
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_request_duration_seconds_bucket{service="checkout",outcome="success"}[5m])
  )
)
~~~

**Giới hạn quan trọng:** Tỷ lệ dùng \`outcome="server_error"\` chỉ đếm loại lỗi đã được gắn nhãn đó; timeout ở phía client, 429 tại gateway và lỗi nghiệp vụ có thể không xuất hiện. Ngưỡng mẫu số nhỏ trong ví dụ để tránh chia cho 0 **không biến dữ liệu không có lưu lượng thành bằng chứng hệ thống khỏe**. Cần hiển thị số mẫu/khả năng quan sát và có cảnh báo riêng khi mất dữ liệu.

Histogram bucket từ các instance chỉ nên gộp khi **rìa bucket và đơn vị nhất quán**. Không cộng trung bình p95 của từng pod rồi coi là p95 chung; tính phân vị sau khi gộp bucket.

## 9. Quy trình triage: bắt đầu bằng tác động, không bắt đầu bằng CPU

Khi một trong ba chỉ số xấu đi, người trực nên làm một vòng ngắn:

1. **Xác minh tín hiệu có thật:** nguồn telemetry có còn hoạt động không; sample count, aggregation, time window và labels có hợp lệ? Synthetic/client báo gì?
2. **Đánh giá tác động:** chức năng chính nào chậm, thất bại hoặc không hoàn thành? Có mất dữ liệu, ghi trùng hoặc phát sinh backlog không?
3. **Khoanh vùng:** vùng, tenant, route, phiên bản, dependency, lưu lượng mới/cũ.
4. **Phân biệt offered, completed và goodput:** traffic tăng do nhu cầu hay do retry? Completion giảm do hệ thống hay do upstream chặn?
5. **So ba chỉ số cùng cửa sổ:** p95/p99, error rate theo mẫu số được công bố, goodput; thêm queue/in-flight.
6. **Xem dependency và thay đổi:** deploy, feature flag, DB pool, cache, traffic shift, vendor. Đánh dấu **giả thuyết** thay vì kết luận sớm.
7. **Đánh severity và declare khi đủ ngưỡng:** có tác động người dùng hoặc rủi ro nghiêm trọng thì huy động Incident Command, không chờ RCA.
8. **Lập kế hoạch giảm thiểu đo được:** thay đổi nào có thể làm gì tốt hơn, rủi ro và cách đảo ngược ra sao?

### Bảng câu hỏi nhanh theo dấu hiệu đầu tiên

| Dấu hiệu khởi đầu | Hỏi ngay | Nguồn kiểm tra tiếp |
|---|---|---|
| **p95 tăng** | Chậm ở client, gateway hay dependency? Có request không hoàn tất? | Trace waterfall, histogram theo route, pool wait, queue age, client timeout. |
| **Completion throughput giảm** | Offered load có đổi không? Bị rate limit, drop, stall hay queue? | Ingress/accepted/completed, 429/503, in-flight, queue, upstream traffic. |
| **Goodput giảm** | Một logical operation bị retry nhiều lần hay thực sự thiếu nhu cầu? | Business success, unique order IDs, retry, timeouts, client journey. |
| **Error rate tăng** | Mẫu số ở đâu? Lỗi thuộc 5xx, timeout, 429, 4xx hay nghiệp vụ? | Client+edge+app outcome, logs, phân đoạn theo vùng/route. |
| **Một metric xanh trở lại** | Các metric còn lại và nghiệp vụ đã phục hồi chưa? | Synthetic E2E, backlog, reconciliation, per-segment checks. |

### Điều nên ghi trong live incident log

~~~text
09:07 DETECTION
Checkout success rate dưới ngưỡng; p95 tăng tại vùng A.
Đã kiểm tra: metric có mẫu đủ, synthetic checkout cũng thất bại.
Chưa biết: lỗi ở gateway hay payment dependency.

09:10 DECLARED SEV2
IC nhận vai trò; Technical Lead kiểm tra timeout, queue và retry.
Comms cập nhật đầu tiên lúc 09:15; lần tiếp theo lúc 09:30.

09:16 HYPOTHESIS
Nghi ngờ retry policy mới làm tăng tải payment-gateway.
Evidence: dependency timeout và retry attempt tăng đồng thời;
chưa kết luận root cause.
~~~

Nên lưu **ngày/múi giờ, nguồn, actor, mức chắc chắn và next action** trong hệ thống thực. Các ví dụ rút gọn giờ để dễ theo dõi.

## 10. Chẩn đoán ba kiểu sự cố tiêu biểu

### 10.1. Độ trễ tăng do đường phụ thuộc chậm

**Dấu hiệu:** p95 từ 250 ms lên 1,8 giây; error rate chưa tăng nhiều; completion throughput còn gần mức bình thường.

**Giả thuyết đáng kiểm tra:** DB pool chờ connection, lock contention, cache miss, network latency, vendor API chậm, GC pause, số lượng query/transaction bất thường.

**Cách kiểm tra:** Traces của request chậm, thời gian từng span, pool wait, tỷ lệ cache hit, error/timeout của dependency, thử nghiệm một đường request đại diện.

**Giảm thiểu tùy bối cảnh:** chuyển sang đường dự phòng, giảm truy vấn không thiết yếu, điều chỉnh timeout hoặc bật cache an toàn, rollback thay đổi gần đây khi bằng chứng ủng hộ. Mọi thay đổi phải xem **tính đúng dữ liệu và khả năng đảo ngược**.

**Điều không nên làm tự động:** tăng timeout vô hạn để “giảm tỷ lệ lỗi” mà không kiểm tra queue. Điều này có thể làm người dùng chờ lâu hơn, request in-flight tăng và bão hòa nặng hơn.

### 10.2. Thông lượng giảm vì nghẽn công suất hoặc admission

**Dấu hiệu:** ingress 140/s, completions 70/s, queue age tăng, CPU hoặc pool worker gần giới hạn; error rate của các completion có thể thấp lúc đầu.

**Giả thuyết:** giới hạn concurrency, thread pool bị nghẽn, hàng đợi dài, sự cố upstream routing, rate limit, DB connection pool cạn hoặc workload nặng mới.

**Cách kiểm tra:** phân biệt yêu cầu bị **từ chối**, đang **đợi**, đang **xử lý**, hoàn thành và bị **hủy**. Xác định có bao nhiêu logical operations hoàn thành đúng hạn.

**Giảm thiểu tùy bối cảnh:** giới hạn tải vào có kiểm soát, ưu tiên luồng quan trọng, chuyển lưu lượng khỏi vùng hỏng, bật backpressure, mở rộng capacity nếu nút cổ chai cho phép, hoặc tạm ngừng batch không thiết yếu. **Chỉ scale app** khi bottleneck ở database chung có thể khiến backend chịu tải tệ hơn.

**Điều cần cân nhắc:** load shedding có thể giúp request còn được nhận hoàn thành nhanh hơn, nhưng tỷ lệ 429/503 và tác động của khách hàng bị từ chối **không được che giấu**.

### 10.3. Tỷ lệ lỗi tăng vì fail fast hoặc timeout

**Dấu hiệu:** 503 tăng trong vài giây, latency trên response hoàn tất có thể giảm, tỷ lệ thao tác nghiệp vụ thành công sụt mạnh.

**Giả thuyết:** dependency không khả dụng, circuit breaker mở, credential/config lỗi, rate limit, bad deployment, network reset hoặc service crash.

**Cách kiểm tra:** phân loại status/outcome, source của 503 (gateway hay app), timeout client và dependency, circuit breaker state, thay đổi gần đây, tỷ lệ success theo từng loại giao dịch.

**Giảm thiểu tùy bối cảnh:** rollback/disable flag, route tới dependency khỏe, rollback cấu hình circuit breaker nếu an toàn, dùng chế độ suy giảm được thiết kế trước, giới hạn retry có jitter và idempotency; tránh retry bừa gây tải thêm.

**Đầu ra phải đo:** tỷ lệ **giao dịch hoàn tất** tăng, 5xx/client timeout giảm, latency và backlog tiến về ngưỡng, dữ liệu không bị trùng hoặc thiếu.

## 11. Incident Command: dùng ba chỉ số để phân cấp và phân việc

Không có quy tắc phổ quát rằng “p95 vượt 1 giây là SEV1” hoặc “5xx trên 5% luôn SEV2”. Severity phải dựa trên **mức ảnh hưởng thực tế, chức năng cốt lõi, phạm vi khách hàng, thời lượng, nguy cơ dữ liệu và khả năng giảm thiểu**, theo policy của tổ chức.

| Tình huống | Điều cần đánh giá khi phân cấp | Tổ chức ứng phó |
|---|---|---|
| Chỉ một route ít quan trọng chậm, không vượt SLO, người dùng vẫn hoàn thành. | Có phải regression cần ticket thay vì incident? | On-call triage, chủ sở hữu dịch vụ theo dõi. |
| Checkout p95 tăng 10 lần, nhiều khách bỏ tác vụ nhưng 5xx thấp. | Latency vượt deadline nghiệp vụ; tác động đến chuyển đổi. | Có thể cần declare/escalate, IC và Technical Lead điều phối. |
| Ingress cao, goodput giảm, queue tăng và timeout lan rộng. | Tác động đa dịch vụ, nguy cơ retry storm và hậu quả dữ liệu. | Huy động Incident Command, chia workstream dependency/queue/business. |
| Chỉ một số giao dịch phát sinh thanh toán trùng. | Rủi ro dữ liệu/tiền có thể nghiêm trọng dù error rate thấp. | Kích hoạt phản ứng chuyên trách theo ngưỡng rủi ro. |
| Alert 5xx tăng do test nhưng không có tác động production. | False positive, nguồn nhãn/test traffic. | Ghi triage, không declare giả nếu không đủ ngưỡng. |

**Vai trò trong incident hiệu năng:**

- **Incident Commander (IC):** xác định ưu tiên giảm tác động, phân vai, cập nhật severity, quyết định chuyển Monitoring/Resolved dựa trên bằng chứng và duy trì nhịp truyền thông.
- **Technical Lead:** đặt giả thuyết, tìm nút cổ chai qua trace/metrics, thiết kế biện pháp và chứng minh hiệu quả kỹ thuật.
- **On-call/SME:** thực thi kiểm tra hoặc thay đổi trong quyền hạn; chuyên gia database/network/queue/vendor hỗ trợ theo nhánh.
- **Communications Lead:** diễn đạt điều người dùng đang trải qua, mức chắc chắn và lần cập nhật tiếp, không hứa ETA khi chưa có căn cứ.
- **Scribe:** ghi thời điểm tín hiệu suy giảm, alert, quyết định, action, kết quả, nguồn và các mốc thay đổi.

Một incident có thể phát nhiều alert latency, throughput và error rate. Chúng thường cần được **liên kết vào một hồ sơ incident** nếu cùng đợt ảnh hưởng; nhưng phải giữ khả năng triage độc lập khi chứng cứ cho thấy hai sự cố khác nhau.

## 12. Mitigation: chọn hành động dựa trên triệu chứng và kiểm chứng lại cả ba mặt

| Hướng can thiệp | Có thể giúp | Rủi ro phải kiểm tra | Bằng chứng thành công |
|---|---|---|---|
| **Rollback deploy/config/feature flag** | Gỡ thay đổi làm latency/error tăng. | Schema/data compatibility, request đang chạy, vùng khác. | Goodput tăng, error và latency giảm, dữ liệu đúng. |
| **Giới hạn retry/backoff/jitter** | Giảm tải tự khuếch đại lên dependency. | Có thể làm một số request không được thử lại kịp deadline. | Attempt rate giảm mà logical success tăng, không tạo giao dịch trùng. |
| **Circuit breaker và graceful degradation** | Cắt phụ thuộc lỗi, giữ chức năng cốt lõi. | Fail fast làm tỷ lệ lỗi tăng; tính năng phụ bị suy giảm. | Chức năng ưu tiên vẫn hoàn tất, tác động còn lại được công bố. |
| **Load shedding/rate limit** | Bảo vệ capacity và giảm queueing cho yêu cầu được nhận. | Khách bị từ chối, phải minh bạch 429/503 và fairness. | Goodput/đúng hạn của traffic ưu tiên tăng, rejection được kiểm soát. |
| **Scale capacity** | Giảm nghẽn nếu bottleneck thực tại tầng có thể scale. | Tăng connection tới DB/vendor hoặc chi phí, có thể làm bottleneck tệ hơn. | Cải thiện hàng đợi, p95 và goodput; downstream ổn định. |
| **Chuyển lưu lượng/đổi tuyến** | Né vùng hoặc dependency hỏng. | Vùng dự phòng không đủ capacity, consistency và trạng thái phiên. | Kết quả nghiệp vụ đạt ở mọi vùng liên quan, không sinh lỗi thứ cấp. |
| **Tạm dừng batch/điều tiết queue** | Ưu tiên giao dịch thời gian thực, giảm áp lực nền. | Backlog kéo dài; công việc theo hạn có thể trễ. | Interactive latency/goodput cải thiện và backlog có kế hoạch xử lý. |

Mỗi quyết định giảm thiểu phải có **giả thuyết, scope, owner, người phê duyệt nếu cần, cách đảo ngược, chỉ số kỳ vọng và mốc kiểm chứng**. Kết quả phải được quan sát **sau hành động**; một lệnh rollback chạy thành công chưa chứng minh tác động đã kết thúc.

### Tránh tối ưu một chỉ số bằng cách làm hỏng chỉ số khác

Ví dụ bật circuit breaker khiến p95 trên những request hoàn tất từ 2 giây giảm xuống 100 ms, nhưng 30% người dùng bị từ chối. Không nên tuyên bố “performance restored”. Phải nêu rõ **latency đã cải thiện trên nhóm được phục vụ, nhưng availability/goodput còn suy giảm** và có kế hoạch khôi phục phần bị từ chối.

## 13. Tình huống xuyên suốt: checkout chậm, ít giao dịch hoàn tất và nhiều lỗi

Giả định dịch vụ checkout gọi payment-gateway và đẩy tác vụ xác nhận đơn sang order-worker. Bình thường ingress khoảng 100 req/s, goodput khoảng 99,8 giao dịch tương ứng/s và p95 request thành công khoảng 250 ms. Một điều chỉnh cấu hình retry trong thời gian cao điểm làm tải attempt tăng mạnh. Đây là **kịch bản giả định**, không phải dữ liệu của một hệ thống thật.

### 13.1. Timeline vận hành

| Mốc (UTC+07:00) | Quan sát hoặc quyết định | Kết luận phù hợp tại thời điểm đó |
|---|---|---|
| **09:00** | Bật policy retry mới trên payment-gateway. | Change event, **chưa xác nhận là nguyên nhân**. |
| **09:02** | p95 checkout tăng mạnh; logical checkout success bắt đầu giảm. | Tác động có thể bắt đầu, cần kiểm tra nguồn và phạm vi. |
| **09:04** | Ingress attempts tăng 160/s, completion còn khoảng 90/s, goodput 81/s; timeout và queue age tăng. | Có dấu hiệu overload/retry; không mặc định tất cả chênh lệch là queue. |
| **09:05** | Trong cửa sổ quan sát, error rate trên request đã kết thúc tới 10%; p95 success 2.400 ms. | Độ trễ tăng, throughput hoàn tất giảm, lỗi tăng **đồng thời**. |
| **09:07** | Alert customer success rate và latency kích hoạt, on-call nhận biết. | DETECTED theo quy ước của tổ chức. |
| **09:10** | IC declare SEV2 sau khi xác minh checkout vùng A bị ảnh hưởng; phân vai. | Mở Incident Command, nhịp cập nhật và kênh chính. |
| **09:14** | Trace cho thấy retry attempt tăng và nhiều span chờ payment-gateway. | Giả thuyết: retry mới khuếch đại timeout; cần đối chiếu thêm. |
| **09:18** | IC duyệt giới hạn retry và hoàn tác policy mới, có đường lui và kiểm tra giao dịch đang xử lý. | MITIGATING; chưa được khẳng định phục hồi. |
| **09:22** | p95 giảm còn khoảng 380 ms, error rate còn 0,5%, completion 110/s, goodput 109,45/s; queue age còn cao nhưng đang giảm. | Biện pháp có hiệu quả; phải theo dõi queue và dữ liệu. |
| **09:30** | E2E checkout đạt ở các phân đoạn đã biết, queue nằm trong kiểm soát; IC vào Monitoring. | Mở cửa sổ 20 phút và kiểm tra dữ liệu theo service policy. |
| **09:40** | Không thấy tái phát; kiểm tra nhóm ít traffic và đối soát tiếp tục đạt. | MONITORING; chưa công bố Resolved. |
| **09:50** | Đủ 20 phút liên tục, goodput/lỗi/latency đạt ngưỡng, tồn đọng được xử lý, giao dịch đối soát đúng. | IC xác nhận RECOVERED/RESOLVED. |
| **09:55** | Communications Lead phát thông báo phục hồi cho khách hàng. | Mốc thông báo khác với mốc hồi phục. |
| **10:05** | Đóng điều phối, giao kiểm thử retry và cập nhật runbook/postmortem. | CLOSED; follow-up vẫn được theo dõi. |

### 13.2. Vì sao ba biểu đồ có thể biến đổi khác nhau?

Ở 09:04, offered attempts tăng một phần vì **retry**, không nhất thiết vì số người mua tăng 60%. Khi dependency phản hồi chậm, thời gian chờ và in-flight tăng, làm p95 lớn hơn. Một số request timeout, làm error rate tăng; số request hoàn tất giảm khiến completion throughput thấp hơn; nhiều attempt cuối cùng không tạo thêm giao dịch, khiến goodput giảm mạnh.

Khi đội giới hạn retry và rollback, tổng attempt rate giảm so với lúc incident nhưng **goodput tăng**; đây là một tín hiệu tích cực hơn việc chỉ thấy RPS ingress giảm. Tuy vậy, queue còn tồn và giao dịch cần đối soát, nên đến 09:22 đội **chưa được nói dịch vụ đã phục hồi hoàn toàn**.

### 13.3. Phân biệt thời gian và mẫu số

Trong kịch bản này:

- **Mốc tác động giả định:** 09:02; **phát hiện:** 09:07 → detection delay **5 phút**.
- **Công bố incident:** 09:10 → từ phát hiện đến declare **3 phút**.
- **Bắt đầu thay đổi giảm thiểu:** 09:18; **nhìn thấy cải thiện:** 09:22. Hai mốc khác nhau.
- **Bắt đầu Monitoring:** 09:30; **xác nhận phục hồi:** 09:50 → **20 phút kiểm chứng**.
- **Tác động bắt đầu tới phục hồi xác nhận:** 09:02–09:50 = **48 phút**, theo quy ước của ví dụ. Không dùng 10:05 là impact end chỉ vì ticket đóng lúc đó.

Các số trên là **khoảng thời gian của một incident**. MTTD hoặc MTTR là những chỉ số **trung bình trên một tập** với định nghĩa nhất quán, không phải cách gọi đúng cho số đơn lẻ.

## 14. Chuyển từ Mitigating sang Monitoring: ba chỉ số không đủ nếu thiếu nghiệp vụ

Một đội có thể chuyển sang Monitoring khi tác động được kiểm soát **đủ để bắt đầu xác minh**, nhưng Monitoring chưa đồng nghĩa Resolved.

### Điều kiện đề xuất vào Monitoring

- p95/p99 trên luồng quan trọng đã giảm đến dải có thể chấp nhận **và có mẫu đủ đại diện**.
- Goodput và tỷ lệ giao dịch hoàn tất đúng hạn đã phục hồi đáng kể; không còn xu hướng hoàn thành công việc thấp kéo dài so với nhu cầu hợp lệ.
- Error rate, timeout và rejected requests đã giảm, có kiểm tra ở **client, gateway và app** khi phù hợp.
- Backlog/oldest message age không tiếp tục mất kiểm soát; có owner và phương án xử lý tác động tồn đọng.
- Có **monitoring plan**: từng chỉ số, phân đoạn, thời lượng, người theo dõi, mốc cập nhật và đường quay lại ứng phó.

Nếu success rate cao trên tổng dữ liệu nhưng một phương thức thanh toán vẫn thất bại toàn bộ, phải giữ phạm vi ảnh hưởng đó trong quyết định. Không gộp thành “mọi người dùng đã khỏe”.

### Guard để xác nhận Resolved

| Nhóm | Bằng chứng cần xác nhận | Điều cần tránh |
|---|---|---|
| **Latency** | p95/đuôi latency phù hợp SLO trên đúng luồng, vùng và loại request. | Chỉ xem latency của request thành công rồi bỏ các timeout. |
| **Throughput/goodput** | Logical operations thành công đáp ứng nhu cầu hợp lệ, không còn kẹt queue/in-flight bất thường. | Dùng ingress RPS tăng để chứng minh khỏe. |
| **Error rate** | Lỗi được phân loại đầy đủ, đúng mẫu số và giảm qua cửa sổ quan sát. | Coi HTTP 200 là thành công nghiệp vụ tuyệt đối. |
| **Business outcome** | Checkout E2E, đơn và thanh toán đối soát đúng; không trùng/mất dữ liệu. | API xanh nhưng đơn chưa được xác nhận. |
| **Phạm vi** | Các tenant, vùng, phiên bản, phương thức từng bị ảnh hưởng đã kiểm tra. | Dùng số trung bình che một phân đoạn nhỏ nhưng trọng yếu. |
| **Độ ổn định** | Đủ cửa sổ liên tục theo runbook hoặc chu kỳ nghiệp vụ đại diện. | Tuyên bố phục hồi sau một điểm dữ liệu xanh. |
| **Quyết định** | Technical Lead/nghiệp vụ xác nhận cần thiết, IC ghi timestamp và evidence. | Chỉ có bot đánh resolved khi alert tự hết firing. |

Nếu lỗi tái phát trong cửa sổ theo dõi, quay lại ứng phó và **khởi động lại phép xác minh theo policy**. Không cộng những phút ổn định trước và sau một đợt tái phát vào một cửa sổ yêu cầu liên tục.

## 15. Truyền thông hiệu năng: mô tả tác động người dùng, không chỉ biểu đồ

Khách hàng không nhất thiết cần biết p95 hay CPU; họ cần hiểu **tác vụ nào chậm, thất bại hoặc chưa hoàn tất**, phạm vi đã biết và khi nào được cập nhật tiếp.

### 15.1. Thông báo ban đầu

> **09:12 — Đang điều tra.** Một phần người dùng tại vùng A đang gặp tình trạng thanh toán chậm hoặc thất bại. Đội kỹ thuật đang xác minh phạm vi và kiểm tra các thành phần phụ thuộc. Chúng tôi chưa xác nhận nguyên nhân; cập nhật tiếp lúc 09:25.

### 15.2. Thông báo đang giảm thiểu

> **09:22 — Đang giảm tác động.** Chúng tôi đã áp dụng điều chỉnh cấu hình và ghi nhận tỷ lệ giao dịch thất bại cũng như thời gian phản hồi đã giảm. Một số giao dịch trước đó vẫn cần được kiểm tra và xử lý; chúng tôi tiếp tục theo dõi và cập nhật lúc 09:35.

### 15.3. Thông báo Monitoring

> **09:31 — Đang theo dõi.** Luồng thanh toán mới đang hoạt động ổn định hơn tại vùng A. Đội ngũ đang kiểm tra hoàn tất giao dịch, hàng đợi và đối soát để xác nhận khôi phục đầy đủ. Cập nhật tiếp lúc 09:50.

### 15.4. Thông báo Resolved

> **09:55 — Đã xác nhận phục hồi.** Dịch vụ thanh toán vùng A được xác minh phục hồi lúc 09:50 sau khi chúng tôi điều chỉnh cấu hình và hoàn tất kiểm tra giao dịch đầu-cuối, các tác vụ tồn đọng và dữ liệu liên quan. Chúng tôi tiếp tục phân tích nguyên nhân để phòng ngừa tái phát.

**Thông điệp phải tương ứng với mức chắc chắn.** “Đang điều tra” không nên khẳng định nguyên nhân, “đang giảm thiểu” không đồng nghĩa đã thành công, và “đang theo dõi” không được diễn đạt như đã giải quyết hoàn toàn.

## 16. Postmortem: học từ quan hệ giữa latency, throughput và error rate

Báo cáo sau sự cố không nên chỉ liệt kê “CPU 90%, p95 2.400 ms”. Cần giải thích **vì sao người dùng bị ảnh hưởng, sự cố được phát hiện thế nào, những hệ thống bảo vệ nào hoạt động hoặc thiếu, và sửa gì để giảm tác động lần sau**.

### Những câu hỏi không đổ lỗi

1. **Tác động người dùng:** bao nhiêu logical checkout không hoàn thành hoặc chậm hơn deadline? Có dữ liệu chưa được đối soát không?
2. **Tín hiệu đầu tiên:** latency, goodput hay error rate thay đổi trước theo dữ liệu nào? Có chênh lệch giữa event time, alert time và lúc được chú ý?
3. **Cơ chế:** retry, timeouts, queueing, capacity, pool hoặc dependency tương tác ra sao? Có feedback loop không?
4. **Công cụ giám sát:** histogram có loại timeout, dashboard có nhầm ingress RPS thành goodput, có nhìn theo tenant và route không?
5. **Biện pháp:** rollback, limit retry, route shift hoặc load shedding đã cải thiện **metric nào** và có tác động phụ nào?
6. **Quyết định:** người trực biết gì tại thời điểm đó; runbook có nêu ngưỡng và quyền hành động rõ không?
7. **Recovery:** có kiểm tra backlog, giao dịch đầu-cuối và độ ổn định đủ lâu không; có phạm vi bị bỏ sót không?
8. **Cải tiến:** cần tăng coverage SLI, test retry storm, giới hạn concurrency, kiểm tra rollback hoặc diễn tập tình huống nào?

Nếu thay đổi retry policy góp phần gây overload, phân tích phải xem **thiết kế guard triển khai, giới hạn retry, canary và telemetry**. Không dừng ở kết luận “kỹ sư cấu hình sai”; điều quan trọng là thay đổi hệ thống để thao tác hợp lệ có rào chắn và dễ phát hiện sai lệch.

### Action items minh họa

| Phát hiện | Thay đổi cụ thể | Owner minh họa | Kiểm chứng |
|---|---|---|---|
| Ingress RPS tăng do retry nhưng dashboard xem là tăng nhu cầu. | Tách **logical operations**, attempt ingress, completion và goodput trên dashboard. | Observability owner | Diễn tập retry storm cho thấy goodput giảm dù RPS attempt tăng. |
| Client timeout không được tính vào error SLI. | Bổ sung tín hiệu client/edge timeouts, định nghĩa failure outcome chung. | Checkout/SRE | Test request timeout không trả HTTP response vẫn được đếm thất bại theo SLO. |
| Canaries không phát hiện retry khuếch đại dependency. | Giới hạn retry budget, backoff/jitter, test timeout dependency trước rollout. | Payment owner | Test tải và lỗi dependency không tạo retry storm. |
| Resolved khi 5xx xanh nhưng queue chưa xử lý. | Bổ sung oldest message age, E2E và reconciliation vào recovery checklist. | Service/data owner | Game day API xanh nhưng queue còn lỗi phải chặn Resolved. |
| Dashboard p95 của pod bị lấy trung bình. | Dùng histogram bucket tương thích để tính percentile ở phạm vi cần đo. | Monitoring owner | Kết quả p95 tổng được đối chiếu với dữ liệu phân bố mẫu. |
| Một vùng ít traffic không xuất hiện trên dashboard tổng. | Bổ sung synthetic theo vùng/tenant quan trọng và yêu cầu sample coverage. | Reliability owner | Diễn tập lỗi vùng ít mẫu vẫn được phát hiện/escalate. |

Các hành động cần có **người chịu trách nhiệm thực**, deadline, mức ưu tiên và tiêu chí nghiệm thu trong công cụ quản lý công việc. Việc postmortem hoàn thành không có nghĩa action items đã kiểm chứng xong.

## 17. Runbook ngắn để triage sự cố hiệu năng

~~~text
1. XÁC MINH: Metric còn thu thập? Samples, window và labels có đáng tin?
2. TÁC ĐỘNG: Luồng người dùng nào chậm / không hoàn tất / sai dữ liệu?
3. ĐO CÙNG CỬA SỔ:
   - p95/p99 client + app, timeout và in-flight
   - offered / accepted / completed / successful throughput
   - error ratio với tử số, mẫu số, status/outcome rõ
   - queue lag, retry, dead-letter và reconciliation
4. KHOANH VÙNG: Route, tenant, vùng, phiên bản, dependency, thay đổi gần đây.
5. PHÂN CẤP: Áp dụng tiêu chí severity và declare nếu cần.
6. ĐIỀU PHỐI: IC, Technical Lead, Comms, Scribe, next update.
7. GIẢM THIỂU: Hypothesis, action owner, approver, rollback, kỳ vọng.
8. KIỂM CHỨNG: Theo dõi cả latency, goodput, error rate, nghiệp vụ.
9. MONITORING: Cửa sổ ổn định, owner, phân đoạn, backlog và dữ liệu.
10. RESOLVED/CLOSED: Quyết định có evidence, truyền thông, bàn giao.
11. HẬU KIỂM: Postmortem không đổ lỗi, action item, thử nghiệm và runbook.
~~~

### Checklist trước khi xác nhận đã phục hồi

- [ ] Latency được đo ở **đúng điểm** và có đủ số mẫu, không chỉ lấy p95 request thành công.
- [ ] Offered/accepted/completed/goodput được phân biệt; **không còn dòng công việc bị nghẽn ngoài kiểm soát**.
- [ ] Error rate có tử số/mẫu số nhất quán, tính đến client timeout, 429 và lỗi nghiệp vụ theo policy.
- [ ] Đã kiểm tra queue, retry, dead-letter, giao dịch trùng, sai dữ liệu và thời gian xử lý end-to-end.
- [ ] Đã xét đầy đủ vùng, tenant, route, phiên bản và nhóm người dùng từng bị ảnh hưởng.
- [ ] Có cửa sổ ổn định phù hợp, người theo dõi và kế hoạch quay lại RESPONDING nếu tái phát.
- [ ] IC và người có chuyên môn đã xác nhận evidence; mốc recovered khác thời điểm thông báo/Closed.
- [ ] Việc còn tồn có owner, ưu tiên và đánh giá rủi ro; không dùng ticket follow-up để che tác động vẫn đang diễn ra.

## 18. Bài tập tự kiểm tra và đáp án

### Bài 1 — Latency tăng nhưng lỗi không tăng

Checkout p95 tăng từ 200 ms lên 2.000 ms, completion throughput vẫn gần 100 req/s và error rate giữ 0,2%. Có thể nói không có sự cố không?

**Đáp án:** **Không.** Đây có thể là sự cố hiệu năng ảnh hưởng trải nghiệm và deadline nghiệp vụ dù request cuối cùng thành công. Kiểm tra client latency, timeout, phân bố p95/p99, số mẫu, dependency/queue; đánh severity theo tác động người dùng, không dựa duy nhất vào error rate.

### Bài 2 — Tính tỷ lệ lỗi đúng mẫu số

Trong một cửa sổ, app đã kết thúc 500 request, gồm 25 response 5xx; còn 120 request đang in-flight chưa có kết quả. Tỷ lệ 5xx trên **request đã kết thúc** là bao nhiêu? Có thể kết luận đây là tỷ lệ thất bại cuối cùng của toàn bộ request không?

**Đáp án:** **25/500 = 5%** trên request đã kết thúc. **Không thể** kết luận tỷ lệ thất bại của toàn bộ request vì 120 request còn đang xử lý, có thể thành công, timeout hoặc bị hủy; cũng cần client/edge và kết quả nghiệp vụ.

### Bài 3 — Offered load tăng, goodput giảm

Lúc bình thường offered load 100 req/s, goodput 99 req/s; khi incident offered load 180 req/s nhưng goodput còn 60 req/s, retry attempt tăng. Hệ thống đã mạnh hơn vì RPS tăng?

**Đáp án:** **Không.** Offered load biểu thị nhu cầu/attempt đến biên, có thể tăng vì retry; goodput mới đo kết quả hữu ích. Cần đo completed throughput, error, timeout, queue, logical transaction IDs và retry để xác định cơ chế quá tải.

### Bài 4 — Fail fast trông như nhanh hơn

Sau khi circuit breaker mở, HTTP p95 của tất cả response hoàn tất giảm từ 1,5 s xuống 100 ms, nhưng 40% response là 503. Đã phục hồi chưa?

**Đáp án:** **Chưa.** Response lỗi có thể trả rất nhanh. Phải xem **success/goodput, trải nghiệm client, outcome nghiệp vụ**; p95 giảm trong trường hợp này có thể chỉ do fail fast.

### Bài 5 — Tính goodput và error rate

Trong một giây trung bình, checkout hoàn tất 90 request: 81 thành công đúng nghiệp vụ, 9 thất bại; offered load 160 req/s. Tính goodput, throughput hoàn tất và error rate trên request đã kết thúc.

**Đáp án:** Goodput **81 req/s**, completion throughput **90 req/s**, completed error rate **9/90 = 10%**. Không kết luận 70 req/s còn lại đều nằm trong queue khi chưa biết accepted/rejected/cancelled/retry.

### Bài 6 — Cửa sổ không đủ mẫu

Dịch vụ xử lý một job mỗi giờ, trong 5 phút gần đây không có request, error rate dashboard hiển thị 0% và p95 không có giá trị. Có thể nói dịch vụ khỏe?

**Đáp án:** **Không.** Mẫu số bằng 0 là thiếu dữ liệu, không phải bằng chứng thành công. Cần synthetic test, trạng thái lịch chạy batch, kết quả job gần nhất, queue age hoặc kiểm tra qua một chu kỳ nghiệp vụ.

### Bài 7 — Tranh luận về nguyên nhân

CPU tăng đồng thời với p95 sau một deploy; một kỹ sư nói chắc chắn CPU cao là root cause. Có đủ căn cứ chưa?

**Đáp án:** **Chưa.** Đây có thể là tương quan. CPU tăng có thể là hệ quả của retry hoặc GC; latency tăng có thể đến từ dependency. Cần traces, queue/in-flight, trạng thái pool, thay đổi cấu hình và so sánh điều kiện trước/sau, ghi giả thuyết với confidence.

### Bài 8 — Phục hồi 5xx nhưng backlog còn cao

Sau rollback, 5xx về nền và p95 thành công dưới ngưỡng. Hàng đợi đơn chưa xác nhận vẫn tăng và nhiều khách chưa nhận kết quả thanh toán. Có thể đánh RESOLVED?

**Đáp án:** **Không.** Hệ thống còn tác động nghiệp vụ đang diễn ra. Phải xử lý queue/dữ liệu hoặc giảm ảnh hưởng đến ngưỡng kiểm soát, xác nhận end-to-end và chỉ chuyển Monitoring/Resolved theo guard đã định.

### Bài 9 — Tính thời lượng và mốc khác nhau

Một incident bắt đầu ảnh hưởng lúc 09:02, detect 09:07, declare 09:10, phục hồi được xác nhận 09:50, public update lúc 09:55 và Closed lúc 10:05. Tính detection delay và thời gian từ impact start tới recovered.

**Đáp án:** Detection delay **5 phút**; thời gian từ ảnh hưởng đến phục hồi **48 phút**. Thông báo và Closed là các mốc quy trình khác, không tự cộng vào downtime nếu người dùng đã phục hồi.

### Bài 10 — Alert theo số lượng request

Một alert chỉ nổ khi error rate lớn hơn 5%. Một tenant có 3 giao dịch trong 5 phút, cả 3 thất bại, nhưng tổng checkout toàn vùng vẫn có 20.000 request khỏe. Điều gì có thể bị bỏ sót?

**Đáp án:** Tác động **100% đối với tenant ít lưu lượng** có thể bị che trong aggregate. Cần phân đoạn, kiểm tra mẫu số, synthetic/test nghiệp vụ và áp dụng tiêu chí severity theo loại khách hàng hoặc rủi ro; không chỉ dựa trên error rate trung bình.

## 19. Tóm tắt

**Độ trễ tăng** nghĩa là một request/giao dịch mất nhiều thời gian hơn; **thông lượng giảm** nghĩa là hệ thống hoàn thành được ít công việc hơn trong một đơn vị thời gian; **tỷ lệ lỗi tăng** nghĩa là tỷ trọng thất bại tăng trên **một mẫu số đã định nghĩa**. Ba triệu chứng thường liên quan qua queueing, saturation, timeout và retry, nhưng **không có quy luật bắt buộc rằng chúng luôn cùng tăng hoặc cùng giảm**.

Để quản lý một sự cố hiệu năng đáng tin cậy, hãy quan sát **người dùng + latency distribution + offered/completed/goodput + lỗi theo outcome + queue/data**, phân biệt giả thuyết với bằng chứng, dùng Incident Command để điều phối khi tác động đạt ngưỡng, và kiểm tra toàn bộ tiêu chí phục hồi thay vì chỉ một đường biểu đồ xanh. Kết thúc incident bằng truyền thông đúng phạm vi, postmortem không đổ lỗi và những thay đổi runbook, cảnh báo, kiểm thử/diễn tập có thể kiểm chứng.
