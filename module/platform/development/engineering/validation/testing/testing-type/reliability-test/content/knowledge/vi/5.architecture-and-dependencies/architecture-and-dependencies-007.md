# Lan truyền sự cố qua chuỗi dependency

## Mục tiêu bài học

Trong hệ thống phân tán, một thành phần gặp lỗi có thể làm suy giảm nhiều thành phần khác đang phụ thuộc vào nó. Một dịch vụ ban đầu chỉ phản hồi chậm có thể khiến caller giữ kết nối lâu hơn, retry tăng, worker và hàng đợi bị chiếm dụng, rồi làm các chức năng không liên quan cũng mất khả năng phục vụ. Hiện tượng lỗi lan từ một điểm qua chuỗi phụ thuộc này được gọi là *cascading failure* (sự cố dây chuyền).

Kiểm thử độ tin cậy cần xác định đường lan truyền, điều kiện khuếch đại và cơ chế cô lập để chứng minh một lỗi cục bộ không biến thành sự cố diện rộng. Sau bài học, bạn có thể:

- Giải thích cách sự cố truyền qua chuỗi dependency đồng bộ và bất đồng bộ.
- Nhận diện các yếu tố khuếch đại như retry storm, timeout không phù hợp, cạn pool, hàng đợi không giới hạn và dependency dùng chung.
- Phân tích critical path, fan-out, dependency gián tiếp và miền lỗi chung.
- Thiết kế kiểm thử fault injection để quan sát phạm vi ảnh hưởng và hiệu quả của cơ chế bảo vệ.
- Đánh giá timeout, deadline, circuit breaker, bulkhead, backpressure, load shedding và fallback.
- Xác minh phục hồi bằng SLI/SLO, backlog, tính nhất quán dữ liệu, RTO và RPO.

## 1. Cascading failure là gì?

Cascading failure xảy ra khi lỗi hoặc suy giảm tại một thành phần gây ra lỗi ở các thành phần phụ thuộc, rồi các lỗi thứ cấp tiếp tục lan rộng. Thành phần đầu tiên có thể chỉ chậm hoặc lỗi một phần; các thành phần phía trên và bên cạnh dần cạn tài nguyên hoặc không còn hoàn thành được công việc.

Ví dụ đơn giản:

1. Inventory Service bắt đầu phản hồi chậm do truy vấn cơ sở dữ liệu bị nghẽn.
2. Order Service phải chờ Inventory Service lâu hơn, khiến request đang xử lý chiếm worker và connection lâu hơn.
3. Caller hết thời gian chờ và gửi lại request; Order Service nhận thêm tải trong khi các request cũ vẫn có thể tiếp tục chạy.
4. Worker pool và connection pool dần đầy, hàng đợi request tăng.
5. Order Service phản hồi chậm hoặc từ chối request, dù chính nó không có lỗi ban đầu.
6. Gateway và các dịch vụ khác cũng retry hoặc timeout, làm sự cố lan rộng hơn.

Điểm quan trọng là triệu chứng ở thành phần bị ảnh hưởng có thể khác nguyên nhân khởi phát. Dashboard của Order Service có thể cho thấy CPU, số worker và timeout tăng, trong khi nguyên nhân nằm ở Inventory Service hoặc database phía sau nó.

### 1.1. Phân biệt lỗi cục bộ và lỗi dây chuyền

| Đặc điểm | Lỗi cục bộ | Lỗi dây chuyền |
|---|---|---|
| Phạm vi | Chủ yếu giới hạn ở một thành phần hoặc chức năng | Lan sang caller, dependency khác hoặc nhiều luồng nghiệp vụ |
| Diễn biến | Không làm các thành phần khác suy giảm đáng kể | Mức lỗi và tải có thể tăng theo thời gian |
| Dấu hiệu | Một dependency có error rate cao | Nhiều dịch vụ đồng thời tăng latency, timeout hoặc queue depth |
| Tài nguyên | Thành phần khác vẫn còn capacity | Pool, worker, thread, connection hoặc queue ở nhiều tầng bị chiếm dụng |
| Phản ứng mong đợi | Phát hiện và phục hồi thành phần lỗi | Cô lập lỗi, giới hạn tải và bảo vệ các chức năng còn khỏe |

Một sự cố có thể lan truyền mà không phải mọi thành phần đều ngừng hoàn toàn. Một số chức năng vẫn hoạt động nhưng p99 tăng mạnh, tác vụ nền chậm hoặc một nhóm tenant không thể hoàn tất giao dịch.

### 1.2. Quan hệ giữa fault, error và failure

- **Fault:** nguyên nhân khởi phát, ví dụ database quá tải, packet loss hoặc cấu hình timeout sai.
- **Error:** trạng thái sai bên trong, ví dụ pool cạn, queue tăng không kiểm soát hoặc replica bị tụt dữ liệu.
- **Failure:** hành vi quan sát được không đáp ứng hợp đồng, ví dụ request timeout, dữ liệu không đồng bộ hoặc giao dịch không hoàn tất.

Một fault có thể tạo ra nhiều error và failure ở các tầng khác nhau. Khi phân tích sự cố dây chuyền, cần lần theo chuỗi này thay vì chỉ sửa thành phần đang phát ra nhiều cảnh báo nhất.

## 2. Đọc đường lan truyền trên bản đồ dependency

Để hiểu sự cố có thể đi đến đâu, hãy bắt đầu từ sơ đồ thành phần, đường gọi và luồng dữ liệu. Với mỗi cạnh trong sơ đồ, ghi rõ hướng gọi, giao thức, timeout, retry, giới hạn đồng thời và hành vi khi dependency không sẵn sàng.

### 2.1. Chuỗi dependency tuần tự

```mermaid
flowchart LR
    U[Client] --> G[API Gateway]
    G --> O[Order Service]
    O --> I[Inventory Service]
    I --> D[(Inventory DB)]
    O --> P[Payment Service]
    P --> PG[Payment Provider]
```

Trong một luồng tuần tự, mỗi lời gọi có thể kéo dài tổng thời gian xử lý. Nếu Order Service gọi Inventory rồi mới gọi Payment, thời gian đầu-cuối gần bằng tổng thời gian các bước cùng overhead. Nếu một bước gần hết deadline, các bước sau có thể không còn đủ thời gian để hoàn tất.

### 2.2. Fan-out và fan-in

Một request có thể gọi nhiều dependency song song rồi đợi tổng hợp kết quả. Nếu tất cả nhánh đều bắt buộc, nhánh chậm nhất có thể quyết định thời gian phản hồi. Nếu một nhánh lỗi, toàn bộ request có thể thất bại dù các nhánh còn lại đã hoàn tất.

```mermaid
flowchart TD
    A[Dashboard API] --> B[Profile Service]
    A --> C[Balance Service]
    A --> D[Transaction Service]
    B --> E[Aggregate response]
    C --> E
    D --> E
```

Khi lập bản đồ fan-out, xác định nhánh nào bắt buộc, nhánh nào có thể bỏ qua hoặc dùng dữ liệu cache, thời gian chờ tối đa và cách hủy các nhánh còn chạy khi caller đã hết deadline.

### 2.3. Dependency dùng chung

Một thành phần có thể phục vụ nhiều dịch vụ. Nếu database, identity provider, DNS, broker hoặc gateway dùng chung gặp sự cố, nhiều luồng nghiệp vụ có thể bị ảnh hưởng cùng lúc.

Ví dụ, Order Service và Billing Service có thể độc lập ở tầng ứng dụng nhưng cùng gọi một Identity Provider để lấy token. Khi Identity Provider chậm, cả hai dịch vụ cùng tăng timeout. Đây là một miền phụ thuộc chung cần được thể hiện trên bản đồ.

### 2.4. Chu trình dependency

Nếu A gọi B, B gọi C và C lại gọi A, một sự cố có thể tạo vòng chờ, retry hoặc khóa tài nguyên. Chu trình dependency làm khó xác định thứ tự phục hồi và có thể tạo deadlock ở tầng ứng dụng. Hãy kiểm tra các cạnh gọi ngược, callback, event phản hồi và cơ chế retry có thể tạo vòng lặp.

## 3. Các cơ chế khuếch đại sự cố

### 3.1. Độ trễ tăng làm số request đang xử lý tăng

Khi request đến nhanh hơn khả năng hoàn tất, số request đồng thời sẽ tăng. Định luật Little mô tả quan hệ ở trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó:

- `L` là số công việc trung bình đang ở trong hệ thống.
- `λ` là tốc độ công việc đến (request/giây).
- `W` là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống nhận 200 request/giây và thời gian xử lý trung bình là 0,2 giây, số request đang xử lý trung bình xấp xỉ 40. Nếu thời gian xử lý tăng lên 2 giây mà tốc độ đến vẫn giữ nguyên, con số này tăng lên khoảng 400. Nếu worker hoặc connection pool chỉ đủ cho 150 request đồng thời, hệ thống sẽ bắt đầu xếp hàng, từ chối hoặc timeout.

Đây là mô hình trực quan trong điều kiện giả định ổn định. Khi hệ thống quá tải kéo dài, tốc độ đến lớn hơn tốc độ hoàn tất thì hàng đợi tiếp tục tăng và giả định trạng thái ổn định không còn đúng.

### 3.2. Retry storm và khuếch đại tải

Retry có thể giúp vượt qua lỗi tạm thời, nhưng khi nhiều caller retry đồng thời, dependency đang yếu sẽ nhận thêm request đúng lúc cần giảm tải.

Ví dụ, 1.000 request ban đầu cùng timeout và mỗi caller thử lại 3 lần có thể tạo ra tối đa 3.000 attempt bổ sung nếu tất cả lần thử đều được gửi. Trong thực tế, số lần gửi phụ thuộc chính sách retry, thời điểm lỗi và việc caller có hủy thao tác hay không.

Các yếu tố làm retry nguy hiểm:

- Không giới hạn số lần thử hoặc tổng thời gian retry.
- Retry ngay lập tức, không có backoff và jitter.
- Nhiều tầng cùng retry, khiến số attempt tăng theo từng tầng.
- Retry thao tác ghi không idempotent, gây giao dịch trùng.
- Retry cả lỗi không thể phục hồi như dữ liệu đầu vào sai hoặc quyền truy cập bị từ chối.

Nên có số lần thử tối đa, exponential backoff, jitter, deadline tổng, retry budget và quy tắc chỉ retry lỗi có khả năng phục hồi. Với thao tác ghi, cần idempotency key hoặc cơ chế tra cứu kết quả trước khi thực hiện lại.

### 3.3. Timeout không hủy công việc ở phía server

Timeout ở caller chỉ giới hạn thời gian caller chờ. Nếu cancellation không được truyền xuống, server hoặc dependency vẫn có thể tiếp tục xử lý sau khi caller đã bỏ cuộc. Điều này tạo công việc mồ côi, giữ tài nguyên và có thể commit dữ liệu sau khi người dùng đã gửi lại thao tác.

Hãy truyền deadline hoặc cancellation signal qua các tầng, kiểm tra trạng thái hủy ở những điểm an toàn và xác định kết quả của thao tác nếu timeout xảy ra gần thời điểm commit.

### 3.4. Cạn tài nguyên và hàng đợi tăng không giới hạn

Một dependency chậm có thể làm caller giữ connection, thread, worker hoặc semaphore lâu hơn. Khi pool đầy, các request mới không thể bắt đầu dù CPU vẫn chưa đạt 100%.

Hàng đợi không giới hạn che giấu quá tải trong một thời gian: hệ thống vẫn nhận request nhưng thời gian chờ và bộ nhớ tăng dần. Khi queue đầy hoặc process hết bộ nhớ, nhiều chức năng có thể cùng thất bại.

Các chỉ số cần theo dõi:

- Số request đang xử lý và thời gian giữ tài nguyên.
- Connection pool/worker pool utilization và số lần chờ lấy connection.
- Queue depth, tuổi của phần tử cũ nhất và tốc độ enqueue/dequeue.
- Bộ nhớ, file descriptor, thread count và số connection đang mở.
- Throughput hoàn tất so với tốc độ tiếp nhận.

### 3.5. Dependency dùng chung và lỗi đồng thời

Một dependency chung có thể làm nhiều dịch vụ suy giảm cùng lúc. Nếu mỗi dịch vụ tự retry, tổng tải dồn vào dependency càng lớn. Đây là lý do cần đánh giá lỗi theo đồ thị dependency và miền lỗi, không chỉ theo từng service độc lập.

## 4. Độ sâu chuỗi gọi và ngân sách thời gian

### 4.1. Deadline đầu-cuối

Một hành trình có deadline tổng, còn từng lời gọi có timeout riêng. Timeout của các bước phải nằm trong ngân sách thời gian còn lại. Nếu mỗi tầng tự đặt timeout dài hơn deadline của caller, request có thể tiếp tục chạy dù kết quả đã không còn hữu ích.

Ví dụ, nếu deadline đầu-cuối là 2 giây, bước xác thực dùng 200 ms và bước tồn kho dùng 1 giây, phần còn lại dành cho ghi dữ liệu và trả phản hồi chỉ còn 800 ms, chưa tính overhead. Cần phân bổ ngân sách dựa trên phân bố latency và mức quan trọng của từng bước.

Với lời gọi tuần tự, tổng latency gần bằng tổng thời gian từng bước. Với các lời gọi song song, thời gian chờ thường phụ thuộc nhánh chậm nhất cộng overhead. Các nhánh không bắt buộc có thể dùng timeout ngắn hơn hoặc fallback để tránh kéo dài toàn bộ request.

### 4.2. Availability đầu-cuối

Nếu một chức năng yêu cầu tất cả dependency bắt buộc hoạt động, availability đầu-cuối có thể thấp hơn availability của từng thành phần. Trong trường hợp các dependency độc lập và tất cả đều bắt buộc, xác suất hoàn tất có thể được ước lượng bằng tích các xác suất sẵn sàng:

\[
A_{e2e} \approx \prod_{i=1}^{n} A_i
\]

Ví dụ, ba dependency bắt buộc, mỗi dependency có availability 99,9%, cho ước lượng:

\[
0.999^3 \approx 99.7003\%
\]

Đây chỉ là ước lượng khi các lỗi độc lập và định nghĩa thành công nhất quán. Trong thực tế, lỗi có thể tương quan vì dùng chung vùng, mạng, DNS, credential hoặc nền tảng. Khi có dependency tùy chọn, fallback hoặc xử lý bất đồng bộ, không thể áp dụng công thức tích một cách máy móc.

## 5. Cơ chế ngăn sự cố lan truyền

Không có một cơ chế duy nhất giải quyết mọi loại lỗi. Cần kết hợp nhiều lớp bảo vệ và kiểm thử hành vi của chúng khi dependency suy giảm.

### 5.1. Timeout và deadline propagation

- Đặt timeout cho từng lời gọi theo yêu cầu và phân bố latency thực tế.
- Truyền deadline còn lại xuống dependency để các tầng dưới biết thời gian còn được phép xử lý.
- Hủy công việc không còn cần thiết nếu cancellation an toàn.
- Không đặt timeout quá dài khiến tài nguyên bị giữ vô hạn hoặc quá ngắn làm request hợp lệ bị loại.

### 5.2. Circuit breaker

Circuit breaker theo dõi lỗi hoặc timeout và tạm ngừng gọi dependency khi vượt ngưỡng. Các trạng thái phổ biến:

- **Closed:** cho phép request đi qua và theo dõi kết quả.
- **Open:** chặn lời gọi trong một khoảng thời gian, trả lỗi nhanh hoặc kích hoạt fallback.
- **Half-open:** cho phép một số request thử để xác minh dependency đã phục hồi.

Kiểm thử cần xác minh ngưỡng mở mạch, thời gian giữ trạng thái open, số request half-open, hành vi khi dependency tiếp tục lỗi và điều kiện đóng mạch. Circuit breaker không sửa dependency; nó giúp ngăn caller tiếp tục làm tăng tải và bảo vệ tài nguyên.

### 5.3. Bulkhead

Bulkhead chia pool kết nối, worker hoặc giới hạn đồng thời theo dependency hay nhóm chức năng. Khi một dependency chậm, nó chỉ chiếm phần tài nguyên đã cấp cho nó, để các luồng khác còn capacity.

Ví dụ, Search Service và Checkout Service có pool riêng khi gọi Recommendation Service. Nếu Recommendation chậm, luồng Checkout không bị chiếm hết connection của Search hoặc ngược lại.

Kiểm thử cần chứng minh giới hạn đồng thời hoạt động, pool không chia sẻ ngoài dự kiến và luồng độc lập vẫn đạt mục tiêu khi một nhánh bị fault.

### 5.4. Backpressure và hàng đợi có giới hạn

Backpressure làm chậm hoặc từ chối đầu vào khi tốc độ nhận vượt khả năng xử lý. Hàng đợi cần giới hạn dung lượng và có chính sách khi đầy: từ chối, áp dụng quota, ghi vào storage bền vững hoặc chuyển sang luồng xử lý khác nếu nghiệp vụ cho phép.

Không nên chỉ tăng queue size để che giấu thiếu capacity. Cần theo dõi tuổi backlog và tốc độ xử lý; nếu tốc độ đến vẫn lớn hơn tốc độ hoàn tất, queue sẽ tiếp tục tăng dù giới hạn cao.

### 5.5. Load shedding và ưu tiên chức năng

Load shedding từ chối có chủ đích một phần tải khi hệ thống gần quá giới hạn để giữ các chức năng quan trọng. Có thể ưu tiên request theo nghiệp vụ, tenant, loại thao tác hoặc deadline.

Chính sách cần minh bạch và đo được: loại request nào bị từ chối, tỷ lệ bao nhiêu, phản hồi nào được trả về và người gọi có retry hay không. Nếu từ chối sớm nhưng caller retry ngay, hệ thống vẫn có thể bị khuếch đại tải.

### 5.6. Fallback và graceful degradation

Fallback cho phép một chức năng tiếp tục ở mức hạn chế khi dependency không sẵn sàng. Ví dụ, trang tổng quan có thể dùng dữ liệu cache gần nhất cho một widget tùy chọn.

Fallback phải phù hợp với tính chất dữ liệu:

- Hiển thị thời điểm cập nhật và giới hạn độ mới của dữ liệu.
- Không dùng cache cũ cho thao tác cần số dư hoặc tồn kho mới nhất nếu nghiệp vụ không cho phép.
- Không xác nhận giao dịch ghi khi chưa có commit bền vững.
- Ghi nhận rõ trạng thái suy giảm để telemetry và người dùng có thể nhận biết.

## 6. Thiết kế kiểm thử sự cố dây chuyền

Mỗi bài kiểm thử cần bắt đầu từ một giả thuyết có thể đo, chọn điểm gây lỗi và xác định đường lan truyền dự kiến. Không nên chỉ gây lỗi rồi quan sát dashboard tổng thể.

### 6.1. Chuẩn bị bản đồ và baseline

1. Chọn một chức năng quan trọng và vẽ dependency đến các thành phần bắt buộc.
2. Ghi timeout, deadline, retry, pool, queue, circuit breaker và fallback trên từng cạnh.
3. Xác định điểm gây lỗi, blast radius và các luồng cần tiếp tục hoạt động.
4. Chạy tải nền đại diện và ghi baseline cho availability, latency, throughput, pool và queue.
5. Kiểm tra log, metric, trace và correlation ID có đủ để lần theo request qua các tầng.

### 6.2. Chọn fault theo từng cấp độ

| Cấp độ | Fault injection | Mục đích |
|---|---|---|
| 1. Suy giảm nhẹ | Tăng latency hoặc lỗi một tỷ lệ nhỏ request của một dependency | Kiểm tra timeout và retry |
| 2. Suy giảm kéo dài | Giữ dependency chậm đủ lâu để queue và pool chịu áp lực | Kiểm tra backpressure và bulkhead |
| 3. Mất khả năng phục vụ | Làm dependency không phản hồi hoặc dừng một instance | Kiểm tra circuit breaker và failover |
| 4. Lỗi kết hợp | Tải cao cùng lúc với một dependency chậm hoặc một replica bị dừng | Kiểm tra tương tác và giới hạn blast radius |
| 5. Phục hồi | Gỡ fault nhưng để backlog và trạng thái dở dang tồn tại | Kiểm tra drain, consistency và phục hồi ổn định |

Chỉ chuyển sang cấp độ tiếp theo khi cấp hiện tại đã có kết quả và dữ liệu được đối soát. Mức độ phải phù hợp với môi trường thử nghiệm và điều kiện dừng đã phê duyệt.

### 6.3. Ví dụ: Inventory Service chậm làm Order Service suy giảm

Giả sử Order Service gọi Inventory Service đồng bộ trước khi tạo đơn. Nhóm muốn xác minh circuit breaker và bulkhead có ngăn sự cố lan rộng không.

**Giả thuyết:** Khi Inventory Service tăng latency, Order Service có thể từ chối có kiểm soát các thao tác cần tồn kho; các luồng độc lập vẫn hoạt động; worker pool không cạn; không có đơn trùng hoặc trạng thái tồn kho sai.

**Kịch bản:**

1. Chạy tải nền ổn định và ghi p95/p99, request rate, worker pool, connection pool, queue depth và error rate.
2. Tăng latency của Inventory Service trong phạm vi tenant thử nghiệm.
3. Quan sát thời điểm Order Service timeout, số retry và trạng thái circuit breaker.
4. Gửi thêm request đến luồng không phụ thuộc Inventory để kiểm tra bulkhead.
5. Giữ fault đủ lâu để xác minh queue không tăng vượt giới hạn và load shedding hoạt động nếu được cấu hình.
6. Gỡ fault, theo dõi circuit breaker half-open/closed và tốc độ xử lý backlog.
7. Đối soát operation ID để xác định request timeout nào đã commit, chưa commit hoặc được retry.

**Tiêu chí đạt minh họa:** circuit breaker mở theo ngưỡng; pool của luồng độc lập còn capacity; retry không vượt ngân sách; request bị từ chối có kiểm soát; không có đơn trùng hoặc dữ liệu tồn kho sai; chức năng đầu-cuối và backlog trở lại trạng thái ổn định trong giới hạn SLO/RTO đã thống nhất.

## 7. Quan sát và xác định nguyên nhân gốc

Khi nhiều dịch vụ cùng lỗi, cần xác định thành phần nào khởi phát và thành phần nào chỉ bị ảnh hưởng. Kết hợp ba loại telemetry:

- **Metric:** cho biết xu hướng và mức độ như error rate, p95/p99, throughput, concurrency, queue depth, pool utilization và retry rate.
- **Log:** ghi sự kiện, trạng thái circuit breaker, timeout, cancellation, lỗi kết nối và operation ID.
- **Distributed trace:** nối các span theo request để thấy dependency nào chậm, nhánh nào retry và thời gian bị tiêu tốn ở đâu.

Nên ghi timestamp đồng bộ và correlation ID xuyên suốt. Khi không có trace ở dependency ngoài, ghi rõ ranh giới quan sát được và dùng thời gian gọi, mã lỗi, request ID hoặc telemetry phía caller để khoanh vùng.

### 7.1. Chỉ số cảnh báo sớm

| Chỉ số | Dấu hiệu cảnh báo | Câu hỏi điều tra |
|---|---|---|
| p95/p99 latency | Tăng trước khi error rate tăng | Dependency nào đang chiếm thời gian? |
| In-flight requests | Tăng liên tục | Request có bị giữ ở một dependency chậm không? |
| Pool utilization | Tiệm cận giới hạn | Pool nào cạn và do luồng nào chiếm? |
| Queue depth/age | Tăng nhanh hoặc message cũ nhất ngày càng già | Tốc độ đến có vượt tốc độ xử lý? |
| Retry rate | Tăng đồng thời ở nhiều tầng | Có retry lồng nhau hoặc retry đồng bộ không? |
| Circuit breaker state | Nhiều breaker mở cùng lúc | Có dependency chung hoặc lỗi gốc ở tầng dưới? |
| Error rate theo phân đoạn | Một vùng/tenant/endpoint tăng bất thường | Lỗi có bị che trong tỷ lệ toàn cục không? |

### 7.2. Phân biệt nguyên nhân gốc và triệu chứng

Không nên kết luận Order Service là nguyên nhân chỉ vì nó có nhiều timeout. Hãy lần theo trace và timestamp:

1. Request bắt đầu chậm ở span nào?
2. Dependency đó có cùng lúc tăng latency hoặc error không?
3. Các caller khác của dependency có triệu chứng tương tự không?
4. Pool hoặc queue nào bắt đầu đầy trước?
5. Retry có làm lưu lượng đến dependency tăng thêm không?
6. Sau khi dependency hồi phục, thành phần nào vẫn còn backlog hoặc trạng thái lỗi?

Một dependency dùng chung có thể là nguyên nhân gốc dù nhiều dịch vụ phía trên cùng phát cảnh báo.

## 8. Đánh giá mức độ lan truyền bằng SLI/SLO

Theo dõi riêng từng góc nhìn để không bỏ sót suy giảm:

- **Availability:** tỷ lệ request nghiệp vụ hợp lệ thành công và thời lượng chức năng không khả dụng.
- **Latency:** p50/p95/p99 của request đầu-cuối và từng dependency.
- **Throughput:** tốc độ hoàn tất, không chỉ tốc độ nhận request.
- **Saturation:** pool, worker, CPU, bộ nhớ, connection và queue.
- **Correctness/consistency:** số thao tác mất, trùng, sai thứ tự hoặc chưa hội tụ.

SLO cần gắn với chức năng và cửa sổ đo cụ thể. Ví dụ, Order API có thể đạt availability theo request nhưng vẫn vi phạm latency SLO hoặc consistency SLO. Một phản hồi 2xx không đủ nếu thao tác chưa commit hoặc dữ liệu downstream không hội tụ theo giới hạn đã cam kết.

Khi lỗi dây chuyền xảy ra, error budget có thể cạn nhanh vì nhiều endpoint cùng bị ảnh hưởng. Hãy phân đoạn SLI theo luồng nghiệp vụ và dependency để xác định chức năng nào bị tác động nặng nhất.

## 9. Xác minh phục hồi sau khi gỡ lỗi

Sự cố dây chuyền có thể tiếp tục ảnh hưởng sau khi fault ban đầu đã kết thúc. Dependency đã hồi phục nhưng caller vẫn có thể có backlog, connection bị kẹt, circuit breaker còn open hoặc dữ liệu chưa đồng bộ.

### 9.1. Kiểm tra theo thứ tự

1. Xác nhận fault đã được gỡ tại đúng điểm gây lỗi.
2. Xác minh dependency trả lời ổn định, không chỉ một probe đơn lẻ.
3. Kiểm tra circuit breaker chuyển qua half-open và đóng lại theo chính sách.
4. Xác minh connection pool và worker pool giải phóng tài nguyên.
5. Theo dõi tốc độ drain queue và tuổi message cũ nhất.
6. Kiểm tra request đang xử lý dở dang và các thao tác đã timeout ở caller.
7. Đối soát bản ghi, event, sequence, idempotency key và trạng thái giữa các hệ thống.
8. Chạy giao dịch đầu-cuối để xác nhận chức năng trở lại ổn định.

### 9.2. RTO và RPO

- **RTO (Recovery Time Objective):** thời gian tối đa nghiệp vụ chấp nhận để chức năng được khôi phục.
- **RPO (Recovery Point Objective):** khoảng thời gian dữ liệu tối đa có thể bị mất, tính theo điểm dữ liệu có thể khôi phục.

Đo RTO từ mốc bắt đầu sự cố đã thống nhất đến khi giao dịch đầu-cuối đạt trạng thái ổn định. Không dừng đồng hồ khi dependency vừa phản hồi hoặc tiến trình vừa khởi động. Đo RPO bằng timestamp hoặc sequence của dữ liệu cuối cùng được khôi phục đầy đủ và hợp lệ so với mốc tham chiếu.

### 9.3. Kiểm tra dữ liệu và backlog

Với luồng bất đồng bộ, đối chiếu số sự kiện được phát, nhận, xử lý và ack. Kiểm tra message dead-letter, retry và replay. Với dữ liệu giao dịch, dùng operation ID, khóa duy nhất, transaction log hoặc checksum để tìm bản ghi thiếu/trùng. Nếu có eventual consistency, đo thời gian hội tụ và so sánh với giới hạn đã định.

## 10. Điều kiện dừng và giới hạn an toàn

Một bài kiểm thử sự cố dây chuyền phải có ngưỡng dừng rõ ràng trước khi gây lỗi. Dừng hoặc gỡ fault khi:

- Error rate, latency hoặc queue depth vượt ngưỡng an toàn đã phê duyệt.
- Pool hoặc tài nguyên tiến gần giới hạn có thể gây sập môi trường.
- Có dấu hiệu mất dữ liệu, xử lý trùng không thể đối soát hoặc split brain.
- Fault lan ra ngoài tenant, vùng, instance hoặc dependency đã chọn.
- Telemetry quan trọng mất khiến nhóm không thể xác định tác động.
- Hệ thống không phục hồi trong thời gian tối đa đã định.

Trước khi chạy, xác định người chịu trách nhiệm, cơ chế dừng khẩn cấp, cách gỡ fault và quy trình khôi phục. Chỉ thực hiện trong môi trường và phạm vi được phép; không mở rộng fault khi kết quả hiện tại đã vượt tiêu chí dừng.

## 11. Mẫu ghi nhận kịch bản và kết quả

```text
Tên kịch bản:
Chức năng và SLO liên quan:
Sơ đồ/đường dependency:
Dependency nghi ngờ là điểm khởi phát:
Fault được đưa vào:
Phạm vi và blast radius:
Tải nền:
Timeout/deadline/retry policy:
Pool/queue limit:
Circuit breaker/bulkhead/backpressure/fallback:
Thời điểm fault bắt đầu và có hiệu lực:
Metric trước, trong và sau fault:
Đường lan truyền quan sát được:
Nguyên nhân gốc và triệu chứng thứ cấp:
Điều kiện dừng có xảy ra không:
Thời điểm phục hồi ổn định:
Backlog và dữ liệu đã đối soát:
RTO/RPO đo được:
Kết quả so với SLI/SLO:
Log, metric, trace và operation ID:
Rủi ro còn lại:
```

## 12. Những sai lầm thường gặp

- **Chỉ gây lỗi ở một service rồi xem error rate:** không theo dõi đường lan truyền sang caller và dependency khác.
- **Chỉ theo dõi CPU:** bỏ sót cạn connection, worker, thread hoặc queue.
- **Retry ở nhiều tầng mà không có ngân sách chung:** làm tăng số attempt và tải tại dependency yếu.
- **Timeout không truyền xuống:** caller đã bỏ cuộc nhưng server vẫn tiếp tục giữ tài nguyên hoặc commit muộn.
- **Dùng queue không giới hạn:** trì hoãn biểu hiện quá tải và tạo backlog khó phục hồi.
- **Chỉ kiểm tra circuit breaker mở:** không kiểm tra half-open, phục hồi và tải sau khi đóng mạch.
- **Coi fallback luôn an toàn:** dữ liệu cache cũ có thể làm sai quyết định nghiệp vụ.
- **Chỉ kiểm tra thành phần đầu tiên hồi phục:** bỏ qua queue, dữ liệu lệch và caller còn giữ trạng thái lỗi.
- **Không phân đoạn telemetry:** sự cố ở một tenant hoặc vùng bị che bởi số liệu toàn hệ thống.

## 13. Checklist hoàn thành

- [ ] Đã xác định đường dependency và critical path của chức năng quan trọng.
- [ ] Đã đánh dấu dependency dùng chung, chu trình gọi và miền lỗi chung.
- [ ] Đã nhận diện retry storm, timeout mismatch, pool exhaustion và queue buildup.
- [ ] Đã ghi timeout, deadline, retry budget và hành vi cancellation.
- [ ] Đã kiểm thử circuit breaker, bulkhead, backpressure, load shedding hoặc fallback khi có áp dụng.
- [ ] Đã theo dõi availability, latency, throughput, saturation và correctness/consistency.
- [ ] Đã xác định nguyên nhân khởi phát và các triệu chứng thứ cấp bằng trace/log/metric.
- [ ] Đã kiểm tra queue drain, trạng thái request dở dang và dữ liệu sau khi gỡ fault.
- [ ] Đã đo RTO/RPO theo mốc rõ ràng và xác minh giao dịch đầu-cuối.
- [ ] Đã ghi lại điều kiện dừng, phạm vi thử nghiệm và bằng chứng có thể tái lập.

Sự cố dây chuyền thường hình thành khi một lỗi cục bộ kết hợp với thời gian chờ dài, retry không kiểm soát, tài nguyên dùng chung hoặc hàng đợi không giới hạn. Lập bản đồ dependency, kiểm tra cơ chế cô lập và theo dõi phục hồi đến cấp dữ liệu giúp nhóm chứng minh hệ thống có thể giữ các chức năng quan trọng hoạt động khi một thành phần gặp sự cố.
