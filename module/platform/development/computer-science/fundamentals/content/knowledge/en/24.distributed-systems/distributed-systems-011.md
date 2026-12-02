# Khi nào nên giữ kiến trúc một máy hoặc một khối ứng dụng

Một nhóm ba lập trình viên xây dựng nền tảng học tập. Sản phẩm cần đăng ký tài khoản, đọc bài, nộp bài tập, chấm điểm và hiển thị tiến độ. Trong cuộc họp thiết kế, một người đề xuất chia thành sáu microservices ngay từ tuần đầu: `identity-service`, `courses-service`, `progress-service`, `grading-service`, `notification-service` và `analytics-service`. Người khác đề xuất bắt đầu bằng **một ứng dụng có các mô-đun rõ ràng**, chạy trên một máy chủ phù hợp, sử dụng một cơ sở dữ liệu giao dịch, rồi phân tách khi có bằng chứng cần thiết.

Lựa chọn thứ hai không nhất thiết lạc hậu. Trong nhiều trường hợp, đó là cách **giảm số ranh giới có thể lỗi, giữ các bất biến nghiệp vụ dễ kiểm soát và tăng tốc độ học từ người dùng**. Tuy nhiên, một máy không đáp ứng được mọi nhu cầu: giới hạn tài nguyên, yêu cầu sẵn sàng qua nhiều miền lỗi, chủ quyền dữ liệu, phân phối địa lý hoặc nhu cầu mở rộng độc lập có thể đòi hỏi phân tán.

Bài học này trả lời câu hỏi **“Khi nào nên giữ kiến trúc một máy hoặc một khối ứng dụng?”** bằng tiêu chí có thể kiểm chứng thay vì bằng xu hướng công nghệ. Trong chương **Hệ thống phân tán** thuộc mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, chúng ta kết nối tư duy thuật toán, đo độ phức tạp, tổ chức mô-đun, quản lý bộ nhớ, hệ điều hành, mạng và cơ sở dữ liệu để hiểu **chi phí thực của một ranh giới phân tán**.

Một nguyên tắc cần ghi nhớ:

> **Không có nghĩa vụ phải phân tán hệ thống chỉ vì ứng dụng có nhiều chức năng. Hãy phân tán khi lợi ích được xác định lớn hơn chi phí đồng bộ, vận hành và phục hồi.**

Sau bài học, bạn có thể:

1. Phân biệt **một máy**, **một process**, **monolith**, **modular monolith**, **nhiều replica** và **microservices**.
2. Giải thích vì sao một lời gọi trong process khác về độ trễ, lỗi, bảo mật và tính nhất quán so với **RPC qua mạng**.
3. Đánh giá nhu cầu bằng **throughput, latency, độ sử dụng CPU/RAM/I/O, dung lượng dữ liệu, SLA/SLO, RPO/RTO và ngân sách**.
4. Vận dụng **Little's law, Amdahl's law, mô hình xếp hàng và chi phí RPC** đúng trong phạm vi giả thiết.
5. Phân tích lợi thế của **transaction cục bộ, lập trình đơn giản, kiểm thử, gỡ lỗi và triển khai nguyên khối**.
6. Nhận diện khi một máy/monolith trở thành **nút thắt, miền lỗi quá lớn hoặc ranh giới quyền sở hữu không còn phù hợp**.
7. Thiết kế **modular monolith có khả năng tách dần**, mà không dựng trước một mạng microservices giả.
8. Lập kế hoạch **đo đạc → tối ưu → mở rộng dọc → nhân bản → phân tách có mục tiêu**, với khả năng quay lại.

## 1. Trước hết, câu hỏi thiết kế thực sự là gì?

Thảo luận về monolith và distributed thường lẫn ba quyết định khác nhau:

- **Cấu trúc mã nguồn:** chức năng được tổ chức thành các mô-đun, package và giao diện nào?
- **Đơn vị triển khai:** một artifact/process, hay nhiều dịch vụ triển khai độc lập?
- **Vị trí chạy và sở hữu trạng thái:** một máy/một DB, nhiều máy/replica, hay nhiều miền dữ liệu độc lập?

Ba quyết định này **có liên quan nhưng không đồng nhất**.

### 1.1. Một ứng dụng lớn nhưng tổ chức tốt

~~~text
learning-platform application
  |
  +-- identity/
  +-- courses/
  +-- enrollment/
  +-- grading/
  +-- progress/
  +-- notifications/
  |
  +-- one deployable artifact
  +-- one primary transactional database
~~~

Các mô-đun có thể có API nội bộ, test riêng và quy tắc phụ thuộc rõ ràng. Chúng vẫn có thể được **biên dịch, phát hành và vận hành như một khối**.

### 1.2. Một hệ thống có ít chức năng nhưng phân tán

~~~text
API process -> Network -> Remote database
                         |
                         +-> Object storage
~~~

Ngay cả nếu API chỉ có một endpoint, nó đã có **một số phụ thuộc phân tán**: DB có thể mất kết nối, retry có thể tạo kết quả chưa biết, latency khác gọi hàm cục bộ.

Vì vậy “monolith không dùng mạng” là sai. Nhiều monolith thực tế gọi DB, email, object storage, CDN hoặc dịch vụ thanh toán bên ngoài.

### 1.3. Quyết định nên được phát biểu có thể kiểm chứng

Thay vì:

> “Microservices hiện đại hơn nên phải dùng.”

Hãy hỏi:

> “Với tải hiện tại và tải dự báo, một deployable và một cụm dữ liệu giao dịch có đáp ứng SLO không? Chi phí nào xuất hiện khi chia chức năng, và rủi ro nào thực sự giảm?”

Không nên chọn số lượng service theo số menu của sản phẩm hoặc số bảng trong CSDL.

## 2. “Một máy”, “một khối” và “phân tán” là những trục độc lập

### 2.1. Một máy (*single machine*)

Một máy vật lý hoặc máy ảo có CPU, RAM, lưu trữ, mạng và hệ điều hành. Trên đó có thể chạy:

- Một process ứng dụng.
- Nhiều process ứng dụng.
- Web server, worker, cache và DB cùng máy.
- Nhiều container, mỗi container một tiến trình.

Chạy **nhiều process trên cùng một máy** không tự mang lại khả năng chịu lỗi khi **cả máy mất điện**.

### 2.2. Monolith

Một **monolith** là cách tổ chức/triển khai mà nhiều chức năng ứng dụng được đóng gói và phát hành như một **đơn vị chính**. Nó có thể là:

- **Monolith lộn xộn:** mọi module sửa chung data/code không có ranh giới.
- **Modular monolith:** cùng deployable nhưng có các mô-đun với interface và quyền sở hữu rõ.

Tên “monolith” **không tự chứng minh code tệ**, cũng như tên “microservice” không tự chứng minh code có module tốt.

### 2.3. Nhiều replica của cùng một monolith

~~~text
               Load balancer
                /         \
               v           v
        Monolith A     Monolith B
                \         /
                 v       v
               Shared DB
~~~

Đây là một ứng dụng **được triển khai thành nhiều bản sao**, có tính phân tán ở vận hành, nhưng vẫn là **một codebase/deployable monolith**. Nó có thể hỗ trợ cân bằng tải, thay thế một node lỗi, rolling deployment theo điều kiện.

### 2.4. Microservices

~~~text
Client
  |
  v
Gateway
  |-----> Identity service ---> Identity store
  |-----> Courses service ----> Courses store
  |-----> Grading service ----> Grading store
  |              |
  |              +----event/message----> Progress service
~~~

Các service có thể có **đơn vị triển khai, hợp đồng API và quyền sở hữu dữ liệu độc lập**. Ưu điểm độc lập đi kèm chi phí **mạng, hợp đồng, tích hợp và tính nhất quán giữa dịch vụ**.

### 2.5. Bảng hai trục

| Cấu trúc ứng dụng | Triển khai | Có thể hay gặp? | Điều cần chú ý |
| --- | --- | --- | --- |
| Một codebase đơn giản | Một máy | Có | Chia sẻ miền lỗi của máy |
| Modular monolith | Một máy | Có | Modular boundaries và khả năng bảo trì |
| Modular monolith | Nhiều replica | Có | Session/state, DB, deployment coordination |
| Nhiều service | Cùng một máy | Có trong dev/edge | Vẫn có IPC/process failures nhưng chung host failure |
| Nhiều service | Nhiều máy | Có | Network partitions, discovery, tracing, coordination |
| Một service backend | DB do provider quản lý | Có | Hệ tổng thể vẫn có phụ thuộc phân tán |

**Kết luận:** muốn quyết định đúng, đừng buộc phải chọn “single machine hoặc microservices” như hai cực duy nhất. Có **nhiều bước trung gian**.

## 3. Một ranh giới mạng bổ sung những vấn đề gì?

Một lời gọi hàm trong process:

~~~python
score = grading.grade(submission)
~~~

và một lời gọi RPC/HTTP:

~~~text
POST https://grading.internal/api/grade
~~~

có thể cùng phục vụ ý nghĩa “chấm bài”, nhưng **khác về mô hình lỗi**.

### 3.1. Gọi hàm cục bộ

Một lời gọi nội bộ có thể:

- Truyền tham chiếu hoặc đối tượng theo giao diện ngôn ngữ.
- Dùng chung process memory.
- Trả kết quả hoặc ném exception theo ngữ nghĩa runtime.
- Được debug trong cùng call stack.
- Tham gia cùng transaction/locking context nếu thiết kế cho phép.

Nhưng gọi hàm cục bộ không miễn nhiễm với **bug, deadlock, hết bộ nhớ hoặc lỗi tài nguyên**.

### 3.2. Gọi qua mạng

Lời gọi từ service A tới B có thêm:

- Encoding/serialization.
- Authentication/authorization giữa service.
- DNS/service discovery/endpoint routing.
- Connect timeout, TLS, connection pool.
- Network latency, packet loss, retransmission.
- Server B chậm, hỏng hoặc mất kết nối.
- Retry/circuit breaker/backpressure.
- Version compatibility giữa API A và B.
- Trace phân tán.

Một kết nối timeout **không đồng nghĩa** request chắc chắn chưa được xử lý. Đặc biệt với **side effect** như thanh toán hoặc ghi điểm, ứng dụng cần **idempotency và reconciliation**.

### 3.3. Lỗi một phần (*partial failure*)

Trong một process, khi process chết, những biến trong process đều mất cùng nhau (ngoại trừ dữ liệu bền vững đã ghi). Trong hệ nhiều service:

~~~text
Service A: đang hoạt động
Service B: đang hoạt động
Network A<->B: bị chia cắt
Database: hoạt động
~~~

A không biết B có thực hiện yêu cầu không, dù B vẫn chạy. **Một số thành phần có thể thành công trong lúc thành phần khác thất bại**.

### 3.4. Phân tán còn kéo theo dữ liệu khác thời điểm

Nếu identity và enrollment có CSDL riêng, một thay đổi quyền đăng ký ở identity không nhất thiết xuất hiện ngay bên enrollment. Cần chọn **độ nhất quán, thứ tự event và phạm vi giao dịch**.

### 3.5. Ranh giới có lợi khi nào?

Một RPC không chỉ là chi phí. Nó có thể mang lại:

- Khả năng mở rộng tài nguyên của một workload riêng.
- Failure isolation nếu được **cấu hình và kiểm thử thật**.
- Deploy/release độc lập cho nhóm chịu trách nhiệm.
- Tách vùng trust hoặc yêu cầu pháp lý.
- Vị trí dữ liệu/compute gần nguồn dữ liệu hay người dùng.

Những lợi ích này cần **đủ lớn để trả cho chi phí**.

## 4. Đi từ yêu cầu đến giả thuyết, không đi từ “kiến trúc đẹp”

Trước khi thiết kế topology, thu thập yêu cầu **có con số và phạm vi**.

### 4.1. Yêu cầu chức năng

Ví dụ nền tảng học tập:

- Đăng ký/đăng nhập.
- Đọc bài.
- Nộp bài và chấm.
- Hiển thị lịch sử, tiến độ và huy hiệu.
- Gửi thông báo.

Các chức năng này **không tự đòi hỏi** mỗi chức năng là một service.

### 4.2. Yêu cầu phi chức năng

| Câu hỏi | Ví dụ cần đo/định nghĩa |
| --- | --- |
| Lưu lượng hiện tại | 20 requests/s trung bình, 150 requests/s đỉnh |
| Độ trễ | p95 GET lesson dưới 200 ms theo nơi đo |
| Dung lượng | 100 GB dữ liệu học viên, tăng 5 GB/tháng |
| Tính sẵn sàng | Mục tiêu 99.9% trong cửa sổ đo rõ |
| RPO/RTO | Mất tối đa 15 phút dữ liệu, phục hồi trong 2 giờ |
| Ngân sách | Trần chi phí hạ tầng và nhân sự vận hành |
| Nhân lực | 3 kỹ sư phát triển, 0 chuyên gia SRE toàn thời gian |
| Địa lý | Một khu vực phục vụ hay nhiều châu lục? |
| Chính sách dữ liệu | Có yêu cầu lưu riêng theo quốc gia/tenant? |

Tất cả con số trong bảng là **giả định minh họa**, không phải benchmark hay yêu cầu thực của một đơn vị.

### 4.3. Một yêu cầu cần có điều kiện đo

“Hệ thống phải nhanh” chưa đủ. Cần:

~~~text
Trong cửa sổ 7 ngày, với tải dự kiến,
95% GET /courses/{id} hoàn thành trong 200 ms
tại điểm đo từ client ở khu vực phục vụ,
không tính thời gian render UI.
~~~

Nếu không định nghĩa **điểm đo, traffic mix, percentile và cửa sổ**, rất khó xác định monolith có thất bại hay không.

### 4.4. Lập giả thuyết có thể kiểm chứng

~~~text
H0: Một deployable + DB hiện tại đáp ứng SLO
    dưới 2x traffic dự kiến.

Thử nghiệm:
  - load test theo phân phối request thực
  - profiler CPU/DB/query
  - đo p50/p95/p99 và error rate
  - thử restart/failover

Quyết định:
  giữ kiến trúc nếu đạt yêu cầu,
  tối ưu hoặc tách đúng điểm nghẽn nếu không.
~~~

**Đưa ra bằng chứng trước khi thêm distributed state** thường rẻ hơn phát triển một hệ phức tạp rồi mới tìm lý do để dùng nó.

## 5. Quy mô cần đo: người dùng không bằng request/giây

Một hệ có một triệu tài khoản đã đăng ký có thể chỉ có vài trăm người sử dụng đồng thời. Một hệ có 5.000 người dùng nhưng tất cả nộp bài lúc đúng 23:59 có thể có một **đỉnh tải sắc**.

### 5.1. Những con số cần tách

- Registered users: tổng tài khoản.
- Daily/monthly active users: hoạt động theo kỳ.
- Concurrent sessions: số phiên đang dùng.
- Active requests: số yêu cầu đang xử lý.
- Request rate \( \lambda \): requests/second.
- CPU demand mỗi request.
- Database transactions/second.
- Độ dài hàng đợi.
- Khối lượng byte/s qua mạng, đĩa.

**Không suy từ số lượng tài khoản ra số máy** nếu chưa biết mẫu sử dụng.

### 5.2. Peak load không thể thay bằng average

Giả sử:

~~~text
Trung bình:  25 requests/s
Đỉnh:       400 requests/s trong 3 phút
~~~

Nếu thiết kế chỉ theo mức 25 requests/s, hệ có thể sập đúng lúc nộp bài đồng loạt. Ngược lại, nếu chỉ có đỉnh hiếm và workload chấp nhận queue, một hàng đợi bền vững có thể giúp xử lý mà không cần 20 microservices.

### 5.3. Nhận diện tài nguyên bão hòa

| Tài nguyên | Dấu hiệu | Hướng kiểm tra trước khi phân tán |
| --- | --- | --- |
| CPU | Process dùng nhiều lõi, queue tăng | Profiler, thuật toán, batch, parallelism |
| RAM | OOM, GC/paging, cache miss | Memory profile, dữ liệu giữ lâu, leak |
| Disk IOPS | Write/read latency cao | Index, I/O pattern, storage tier |
| Disk throughput | Backup hoặc dữ liệu lớn chiếm băng thông | Batch, compression, partition I/O |
| DB connections | Pool exhaustion, lock wait | Pool sizing, slow queries, transaction scope |
| Network | RTT hoặc link throughput cao | Tránh N+1, cache, CDN, payload size |
| External API | Rate limit/timeout của provider | Backoff, queue, caching, hợp đồng |

Chia service **không tăng tổng tốc độ disk** nếu tất cả vẫn dùng một DB đang bão hòa.

### 5.4. Đo tải thực tế bằng phân phối

Một bài load test tốt cần xem:

- Request đọc/ghi tỷ lệ bao nhiêu?
- Payload lớn đến đâu?
- Có đỉnh theo giờ/đợt thi không?
- Tỷ lệ cache hit?
- Một người dùng tạo bao nhiêu request phụ?
- Có transaction kéo dài hoặc job chấm rất nặng?

Mẫu tải **quyết định bottleneck**, không chỉ thông số CPU tối đa.

## 6. Mô hình độ trễ: thêm hop là thêm chi phí

Giả sử một API đọc tiến độ cần ba thành phần logic: enrollment, grading và progress.

### 6.1. Trong một monolith

~~~text
HTTP request
    |
    v
progress handler
    |-- function call: enrollment.check()
    |-- function call: grading.summary()
    |-- DB query / computation
    v
HTTP response
~~~

Nếu các lời gọi có chung process và DB context phù hợp, không cần ba lần **RPC serialize/deserialize** chỉ để trao đổi giữa logic nội bộ.

### 6.2. Trong một chuỗi service đồng bộ

~~~text
HTTP request
    |
    v
Progress service
    |
    +--RPC--> Enrollment service
                 |
                 +--RPC--> Grading service
                              |
                              +--RPC--> Data service
~~~

Một request bị ràng buộc bởi nhiều hop tuần tự. Nếu một dependency chậm, toàn bộ request có thể chậm.

### 6.3. Công thức gần đúng

Với \(k\) bước tuần tự, tổng độ trễ:

\[
T_{\mathrm{total}} \approx
\sum_{i=1}^{k} \left(
T_{\mathrm{service},i}
+T_{\mathrm{network},i}
+T_{\mathrm{queue},i}
\right).
\]

Giả sử thêm ba RPC tuần tự, mỗi RPC có 3 ms network+serialization và 4 ms xử lý ở service đích, phần chi phí thêm theo giả định:

\[
3(3+4)=21\ \mathrm{ms}.
\]

Con số minh họa **không phải benchmark mạng chung**: có môi trường RTT cục bộ thấp hơn và môi trường liên vùng cao hơn rất nhiều.

### 6.4. Parallel RPC có thực sự miễn phí?

Nếu ba request **độc lập**, có thể chạy song song:

\[
T_{\mathrm{parallel}} \approx
\max(T_1,T_2,T_3)+T_{\mathrm{coordination}}.
\]

Nhưng:

- Không thể song song hóa bước cần kết quả trước.
- Fan-out nhiều nhánh làm xác suất gặp một nhánh chậm tăng.
- Có thêm tài nguyên bị chiếm và giới hạn của downstream.
- Cần xử lý partial failure.

### 6.5. p99 quan trọng hơn “mỗi RPC trung bình 3 ms”

Nếu một trong năm dependency đôi khi mất 2 giây vì GC/queue, request fan-out có thể bị chi phối bởi **slowest dependency**. Tối ưu mean không đủ; cần đo **tail latency và timeout budget**.

### 6.6. Một N+1 RPC anti-pattern

~~~python
# Giả mã: mỗi học viên tạo một RPC riêng.
for learner in learners:
    progress = progress_service.get_progress(learner.id)
    render_row(learner, progress)
~~~

Nếu có \(n=500\) học viên, code có thể tạo 500 network calls. Nên xem:

- Batch endpoint.
- Query join/tổng hợp có kiểm soát.
- Cache/projection.
- Chuyển logic về cùng data locality.

**Phân tán không sửa bài toán N+1**, thậm chí dễ làm nó tốn kém hơn.

## 7. Mô hình hàng đợi: tải gần năng lực phục vụ rất dễ gây chậm

Một server có năng lực phục vụ trung bình \(\mu\) request/s và nhận \(\lambda\) request/s. Trong mô hình hàng đợi đơn giản **M/M/1** (arrival Poisson, service exponential, một server, giả định ổn định):

\[
\rho=\frac{\lambda}{\mu},\qquad \rho<1
\]

là hệ số sử dụng, và thời gian trung bình trong hệ:

\[
W=\frac{1}{\mu-\lambda}.
\]

### 7.1. Một ví dụ định lượng

Giả sử \(\mu=100\) request/s:

| \(\lambda\) | \(\rho\) | \(W\) theo M/M/1 |
| ---: | ---: | ---: |
| 20 req/s | 20% | 12.5 ms |
| 60 req/s | 60% | 25 ms |
| 80 req/s | 80% | 50 ms |
| 90 req/s | 90% | 100 ms |
| 95 req/s | 95% | 200 ms |
| 99 req/s | 99% | 1000 ms |

Khi tải tiến sát năng lực, **độ trễ có thể tăng phi tuyến** do xếp hàng.

### 7.2. Đây không phải công thức đo mọi web server

Web server thật có nhiều worker, I/O bất đồng bộ, thời gian service không exponential, batch/caching và rate limit. M/M/1 chỉ cho **trực giác**: đừng thiết kế chạy gần 100% công suất liên tục rồi kỳ vọng p99 ổn định.

### 7.3. Hệ đơn máy vẫn có nhiều cách tăng năng lực

Trước khi chia service:

- Giảm CPU time từng request.
- Tối ưu truy vấn chậm và index.
- Cải thiện cache hit.
- Đặt concurrency limit hợp lý.
- Dùng worker process/thread/event loop phù hợp.
- Batch công việc và tách job không cần trả ngay.
- Nâng RAM/CPU/storage.

Nếu điểm nghẽn là **một DB lock tranh chấp**, thêm microservices gọi cùng bảng có thể khiến hàng đợi lớn hơn.

### 7.4. Little's law và concurrency

Ở hệ ổn định, với cùng phạm vi đo:

\[
L=\lambda W
\]

trong đó \(L\) là số request trung bình đang trong hệ, \(\lambda\) là throughput hoàn tất, \(W\) là thời gian trung bình trong hệ.

Ví dụ 50 req/s và mỗi request ở trong hệ trung bình 0.2 s:

\[
L=50\times0.2=10
\]

request đang xử lý/chờ theo trung bình.

**Little's law không chứng minh request nào cũng chờ 0.2 s**, và không áp dụng máy móc khi hệ không ổn định hoặc đo \(\lambda,L,W\) trên các phạm vi khác nhau.

## 8. Amdahl's law: thêm lõi cũng có giới hạn

Một hệ không cần microservices mới có thể dùng **đa lõi**. Process có thể chạy worker processes, threads hoặc thuật toán song song. Nhưng không phải mọi phần việc đều song song hóa.

Nếu tỷ lệ phần việc **không thể song song** là \(s\), phần còn lại \(1-s\) có thể chia cho \(p\) bộ xử lý, mô hình Amdahl:

\[
S(p)=\frac{1}{s+\frac{1-s}{p}}.
\]

### 8.1. Ví dụ

Nếu \(s=0.2\) và \(p=8\):

\[
S(8)=\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx3.33.
\]

Với workload cố định, dù số lõi tiến tới rất lớn:

\[
\lim_{p\to\infty}S(p)=\frac1s=5.
\]

### 8.2. Phân tán không làm biến mất phần tuần tự

Nếu 20% thời gian đang chờ một lock/transaction tuần tự, chia thành 10 service **không tự loại phần chờ đó**. Thậm chí các lời gọi mạng có thể thêm thời gian.

### 8.3. Khi nào vẫn cần nhiều máy?

Nếu sau khi tối ưu và dùng tối đa tài nguyên đơn máy phù hợp, throughput/dung lượng vẫn thiếu, nhiều máy có thể cần thiết:

- Map/reduce những bài toán dữ liệu độc lập.
- Phục vụ lượng request vượt khả năng một host.
- Lưu dataset lớn hơn khả năng một node.
- Phân tán theo địa lý hoặc miền lỗi.

Nhưng bài toán cần có **cách phân vùng công việc và trạng thái**; không chỉ nhân bản process và hy vọng mọi thứ tự cân bằng.

## 9. Một máy có nhiều tài nguyên, không chỉ một CPU

Nhiều quyết định mở rộng sai vì chỉ xem CPU mà bỏ qua **RAM, page cache, storage và network**.

### 9.1. RAM

Một máy có RAM đủ lớn có thể giữ nhiều working set trong memory, giảm disk reads và **network cache misses**. Chia state thành nhiều service có thể nhân đôi object cache, làm tăng tổng memory footprint.

### 9.2. Ổ đĩa và I/O

Một DB được index tốt trên SSD có thể xử lý nhiều workload hiệu quả. Nhưng khi:

- IOPS quá cao.
- Dung lượng vượt giới hạn node.
- Backup window kéo dài.
- Write amplification hoặc lock contention nghiêm trọng.

cần cân nhắc storage scale, partition, read replica hoặc DB phân tán theo yêu cầu cụ thể.

### 9.3. Network

Một máy không hề “không có network”: client và remote DB vẫn dùng mạng. Tuy vậy, **giao tiếp giữa các module nội bộ** có thể tránh serialization và thêm RPC so với kiến trúc tách service.

### 9.4. GPU và workload tính toán chuyên biệt

Chấm bài có mô hình ML hoặc xử lý video có thể cần GPU. Một giải pháp khả thi là **một worker tính toán riêng** thay vì phân chia toàn bộ ứng dụng thành hàng chục microservices.

### 9.5. Chi phí tài nguyên khi tách dịch vụ

Mỗi service thường cần:

- Base runtime/process memory.
- Connection pool.
- Metrics/logging agent.
- TLS/config/secret handling.
- Health checks và deployment artifacts.

Nếu có \(m\) service và overhead cố định trung bình \(h\) RAM mỗi service, memory overhead xấp xỉ:

\[
M_{\mathrm{overhead}}\approx m h,
\]

trước khi tính workload thực và cơ chế chia sẻ. Công thức là **ước lượng**, không phải mọi process đều có h cố định.

### 9.6. Một nút thắt không thể giải quyết bằng cách nhân mọi thứ

Nếu DB ghi tuần tự theo một tài nguyên nóng, thêm application instances có thể tạo nhiều **concurrent writers tranh cùng khóa**. Cần xác định ranh giới dữ liệu, transaction, sharding hoặc thiết kế thuật toán, không đẩy phần tắc nghẽn xuống DB bằng cách tăng số process vô hạn.

## 10. Transaction cục bộ là một lợi thế lớn

Một nền tảng học tập có quy tắc:

> Khi học viên nộp bài hợp lệ, hệ thống phải ghi **bài nộp**, cập nhật **trạng thái attempt**, và tạo **receipt** cùng một quyết định nghiệp vụ.

### 10.1. Một CSDL có transaction phù hợp

Trong kiến trúc đơn giản, có thể tổ chức:

~~~sql
BEGIN;

INSERT INTO submissions (attempt_id, learner_id, answers_ref)
VALUES (:attempt_id, :learner_id, :answers_ref);

UPDATE attempts
SET state = 'SUBMITTED'
WHERE attempt_id = :attempt_id
  AND state = 'OPEN';

INSERT INTO receipts (attempt_id, receipt_id)
VALUES (:attempt_id, :receipt_id);

COMMIT;
~~~

**Đây là phác thảo nghiệp vụ**, không phải một transaction production hoàn chỉnh: cần kiểm tra số hàng cập nhật, quyền, unique constraint, concurrency control và điều kiện rollback khi attempt không ở trạng thái OPEN.

Tuy vậy, nếu cả ba bảng thuộc cùng DB transaction, có thể nhờ DBMS bảo vệ **atomicity** theo hợp đồng. Một process và CSDL giao dịch giúp phạm vi bất biến dễ nêu hơn.

### 10.2. Nếu tách ba service với ba database

~~~text
Submissions service -> DB A
Attempts service ----> DB B
Receipts service ----> DB C
~~~

Giờ có thể xảy ra:

~~~text
DB A commit SUCCESS
DB B update FAIL / timeout
DB C chưa nhận request
~~~

Không có một transaction DB cục bộ đơn giản bao trùm ba nguồn. Cần chọn:

- Protocol điều phối/transaction phân tán nếu phù hợp và được hỗ trợ.
- Saga với trạng thái và bước bù.
- Event-driven workflow và idempotency.
- Thiết kế lại bất biến để không đòi đồng bộ từng thao tác.

Mỗi lựa chọn có thêm chi phí và trạng thái lỗi.

### 10.3. Bảo vệ invariant tại nguồn dữ liệu

Ví dụ một khóa học có một chỗ cuối. Hai request đồng thời đăng ký. Invariant:

\[
\text{enrolled\_count}\le\text{capacity}.
\]

Nếu cùng một DB, có thể dùng **transaction, conditional update, unique constraint và isolation phù hợp** để bảo vệ. Nếu tách số chỗ và đăng ký qua hai hệ dữ liệu, mô hình consistency và failure recovery phức tạp hơn.

### 10.4. “Ở cùng process” chưa chắc atomic

Nếu một monolith dùng:

~~~python
seat_count -= 1
send_payment_request()
write_json_file()
~~~

ba bước không tự có transaction chung. Monolith giảm **một số ranh giới mạng**, nhưng không biến mọi side effect trở thành nguyên tử.

### 10.5. Mục tiêu là transaction boundary phù hợp

Hãy hỏi:

- Hai dữ liệu nào cần luôn nhất quán ngay sau commit?
- Những thay đổi nào có thể xử lý bất đồng bộ?
- Những bước ngoài DB có cần outbox/idempotency không?
- Có thể **đổi ranh giới nghiệp vụ** để tránh transaction cross-service không?

Không nên tách một workflow cần update atomically chỉ vì các bảng có tên khác nhau.

## 11. “Kết quả chưa biết” làm retry phức tạp

Khi service A gọi B qua mạng, một lỗi timeout có thể xảy ra **trước hoặc sau khi B commit**.

~~~text
Service A                 Service B
    |                         |
    |-------- POST ---------->|
    |                         +--> DB COMMIT
    |                         |
    |<------- X response -----|
    |
    +--> TIMEOUT
~~~

### 11.1. Timeout không chứng minh “B chưa chạy”

Nếu A retry một POST tạo đăng ký mà không dùng operation ID/idempotency, B có thể thực hiện **hai lần**.

### 11.2. Mỗi ranh giới làm tăng số nơi phải có hợp đồng

Trong monolith có thể có một transaction và một API client→server. Sau khi tách service:

~~~text
Client -> Gateway -> Enrollment -> Payment -> Progress
~~~

mỗi hop có thể có:

- Timeout.
- Retry.
- Trạng thái unknown.
- Idempotency key cần truyền.
- Observability ID.
- Chính sách backpressure.

Không có nghĩa **mọi call sẽ lỗi**, nhưng số đường lỗi cần thiết kế tăng đáng kể.

### 11.3. Retry storm

Nếu mỗi tầng retry tối đa ba attempts, một chuỗi ba tầng có thể tạo tới:

\[
3^3=27
\]

lời gọi ở tầng sâu trong kịch bản nhân retry lồng nhau. Đây là **cận ví dụ có giả thiết**, không phải một quy luật cho mọi RPC.

### 11.4. Một monolith cũng có timeout

Đọc DB qua mạng, gửi email, gọi payment provider hoặc phục vụ request từ browser vẫn cần timeout/retry/idempotency. Lợi thế của việc **không phân tán các module nội bộ khi chưa cần** là giảm **số hop và số điểm kết quả chưa biết**, không xóa hết lỗi phân tán.

### 11.5. Khi tách, cần nguyên tắc end-to-end

Một TCP ACK xác nhận byte theo TCP, không xác nhận học viên đã được đăng ký. Một HTTP 202 có thể chỉ xác nhận request đã được tiếp nhận. Một operation quan trọng nên có:

~~~text
business_operation_id
idempotency key
durable state/receipt
status query
bounded retry/deadline
reconciliation
~~~

Những thứ ấy phải được thiết kế khi chuyển một thao tác nội bộ thành giao tiếp qua mạng.

## 12. Consistency và CAP: đừng dùng khẩu hiệu thay thiết kế

Một lý do giữ một DB giao dịch là **bất biến liên bảng** có thể dễ kiểm soát hơn. Phân tán dữ liệu đặt ra câu hỏi về replica, consistency và availability khi mạng chia cắt.

### 12.1. Ví dụ thay đổi quyền truy cập

Học viên được cấp quyền xem bài lúc 10:00. Nếu service Identity cập nhật trước, còn service Courses nhận event sau 3 giây, hai nơi có thể thấy **trạng thái khác nhau** trong khoảng đó.

Điều này có thể:

- Chấp nhận được với số lần xem nội dung.
- Không chấp nhận được với yêu cầu thu hồi quyền truy cập nhạy cảm tức thì.

Quyết định dựa vào **bất biến nghiệp vụ**, không phải “eventual consistency tốt/xấu” chung chung.

### 12.2. Linearizability

Một thao tác có tính **linearizable** nếu các lời gọi trông như có một **điểm xảy ra nguyên tử** và tôn trọng thứ tự thời gian thực của những thao tác không chồng lấn. Đây là một dạng consistency mạnh ở mức thao tác, không đồng nghĩa tự động với mọi mô hình transaction.

### 12.3. Serializability

**Serializability** nói về tương đương với một lịch chạy transaction tuần tự theo tiêu chí của hệ thống. Nó không mặc định bảo đảm cùng thứ tự real-time như **strict serializability**.

Giữ local transaction scope có thể giúp đặt mục tiêu phù hợp, nhưng vẫn phải **cấu hình isolation và bảo vệ invariant đúng**.

### 12.4. CAP ở đúng ngữ cảnh

Trong mô hình hệ lưu trữ dữ liệu phân tán chịu **network partition**, CAP bàn về giới hạn không thể đồng thời đáp ứng:

- **Consistency** theo nghĩa mạnh kiểu single-copy/linearizable trong mô hình được phát biểu.
- **Availability** theo nghĩa các yêu cầu tới node không lỗi phải nhận phản hồi hợp lệ.
- **Partition tolerance** trong điều kiện mất kết nối giữa các nhóm node.

Nó **không có nghĩa** “mọi ứng dụng phải chọn đúng hai trong ba thuộc tính mỗi ngày”, hoặc “C trong CAP là mọi loại ACID consistency”.

### 12.5. Một ví dụ partition

~~~text
Partition A                 Partition B
   Replica 1      X           Replica 2
      |                           |
   Client A                    Client B
~~~

Nếu hai bên đều chấp nhận writes như một nguồn duy nhất trong lúc không liên lạc, có thể mất tính nhất quán mạnh. Nếu yêu cầu sự nhất quán ấy, một bên có thể phải **từ chối/đợi**, giảm availability của một số request trong partition.

### 12.6. Một máy không miễn nhiễm với lỗi

Single-node system có thể dừng hoàn toàn khi máy hỏng. Nhưng nó tránh bài toán **hai nhóm replica phân tán cùng nghĩ mình có quyền commit**. Đây là tradeoff: **đơn giản hóa đồng thuận** đổi lấy một miền lỗi tập trung hơn.

### 12.7. Đừng tự dựng consensus chỉ để phục vụ vài yêu cầu

Nếu một DB giao dịch đơn giản đáp ứng khả năng chịu lỗi và RPO/RTO, tự triển khai Raft/quorum state cho một ứng dụng nhỏ là chi phí/rủi ro lớn. Nếu thực sự cần consensus, nên sử dụng **thành phần đã được kiểm chứng và vận hành đúng**, không tạo “leader” bằng một biến Boolean trong hai process.

## 13. Availability: một máy là một failure domain

Lợi thế của một máy là ít thành phần; nhược điểm là máy ấy có thể trở thành **single point of failure (SPOF)**.

### 13.1. Một node bị mất điện

~~~text
Users ---> One app host ---> Local DB
               X
            host down
~~~

Nếu tất cả phụ thuộc vào cùng host, mất host có thể khiến toàn ứng dụng không phục vụ.

### 13.2. Availability SLO

Giả sử mục tiêu availability \(A=99.9\%\) trong một năm 365 ngày:

\[
\text{unavailable budget}
=(1-A)\cdot365\cdot24\cdot60.
\]

Với \(A=0.999\):

\[
=0.001\cdot525600=525.6\ \text{phút/năm},
\]

tương đương khoảng **8 giờ 45 phút 36 giây** theo cách tính đơn giản. Một SLA thực có thể loại trừ thời gian bảo trì hoặc quy định riêng về cửa sổ và cách đo; ví dụ trên chỉ minh họa quan hệ phần trăm–thời gian.

### 13.3. Nhiều replica có giúp không?

Hai replica ứng dụng ở **hai host** cùng load balancer có thể giúp một host lỗi mà vẫn phục vụ. Nhưng nếu cùng phụ thuộc:

~~~text
Database single node
Shared network switch
DNS provider
Identity service
~~~

thì những thành phần chung đó vẫn có thể làm hệ thống ngừng hoạt động.

### 13.4. Availability bằng tích các phụ thuộc?

Trong mô hình đơn giản các phụ thuộc nối tiếp **độc lập** với availability \(A_i\), xác suất tất cả cùng sẵn sàng xấp xỉ:

\[
A_{\mathrm{system}}=\prod_i A_i.
\]

Nếu ba dependency độc lập đều 99.9%:

\[
0.999^3\approx99.7003\%.
\]

Nhưng các sự cố thực tế có thể **tương quan**, và các đường dự phòng có thể xử lý lỗi một phần; không được lấy phép nhân này làm dự báo chính xác khi chưa kiểm tra topology.

### 13.5. Redundancy có chi phí

Replication cần:

- Health checks và chuyển tuyến.
- State/session management.
- Database failover hoặc shared storage.
- Consistency khi nhiều node ghi.
- Monitoring và diễn tập failover.

Chạy hai instance không tự tạo **RPO=0 hoặc zero downtime**.

### 13.6. Một máy + backup đôi khi đủ

Với một công cụ nội bộ được phép ngừng 2 giờ khi host hỏng và có RPO/RTO đã được diễn tập, một deployment đơn máy cùng backup độc lập có thể đáp ứng yêu cầu với ít chi phí hơn nhiều node luôn chạy.

### 13.7. Khi yêu cầu HA thực sự bắt buộc

Nếu không thể ngừng vận hành khi mất một host, cần xem:

- Ít nhất hai miền lỗi độc lập phù hợp.
- Failover kế hoạch.
- State replication và xử lý writes.
- Dependency chung.
- Test bằng việc **chủ động cắt một node/đường mạng**.

**Mục tiêu availability phải được thiết kế toàn đường đi**, không chỉ tăng số service.

## 14. Backup và disaster recovery không đồng nghĩa high availability

Một hệ monolith đơn máy có thể có chiến lược backup tốt và RTO vài giờ; một hệ microservices nhiều node có thể phục vụ khi node hỏng, nhưng vẫn **mất dữ liệu do xóa nhầm lan qua replica**.

### 14.1. Ba câu hỏi riêng

| Mục tiêu | Câu hỏi |
| --- | --- |
| High availability | Dịch vụ có tiếp tục khi thành phần lỗi không? |
| Recovery Point Objective (RPO) | Có thể mất tối đa bao nhiêu dữ liệu theo thời gian? |
| Recovery Time Objective (RTO) | Phục hồi chức năng mất bao lâu? |

Không lựa chọn monolith/microservices nào tự định nghĩa câu trả lời.

### 14.2. Một máy vẫn có phương án phục hồi

~~~text
App + DB primary on Host A
           |
           +-- encrypted backups in separate failure domain
           +-- archived transaction logs if needed
           +-- tested restore runbook to Host B
~~~

Nếu Host A hỏng, có thể dựng lại Host B theo quy trình. Điều đó **khác với automatic failover không gián đoạn**.

### 14.3. Một cluster vẫn cần backup

Nếu lệnh xóa nhầm dữ liệu đã commit và được replicate, mọi replica có thể cùng mất bản ghi. Cần backup lịch sử/PITR để phục hồi trước thao tác lỗi.

### 14.4. Thiết kế theo từng failure mode

| Failure mode | Biện pháp thường cân nhắc |
| --- | --- |
| Process crash | Supervisor/restart, durable state |
| Host failure | Replica trên host khác hoặc restore từ backup |
| Disk failure | RAID/redundancy phù hợp + backup độc lập |
| Region outage | Đa vùng/DR tùy RTO |
| Delete nhầm | PITR/versioned backup |
| Credential compromise | Immutable/offline backup, least privilege |
| Corruption phần mềm | Retention nhiều mốc + kiểm tra phục hồi |

RAID không phải backup. Replica cũng không thay bản lịch sử không bị thay đổi.

### 14.5. Khi một máy là lựa chọn chấp nhận được

Nếu doanh nghiệp **chấp nhận downtime** và có quy trình khôi phục đáp ứng mục tiêu, một máy **không phải quyết định sai**. Không nên tạo cluster HA phức tạp khi chưa có yêu cầu, người vận hành và bài thử chứng minh lợi ích.

## 15. Chi phí vận hành của hệ phân tán

Người phát triển thường ước tính **chi phí viết API**, nhưng đánh giá thấp chi phí **giữ nhiều service hoạt động cùng nhau**.

### 15.1. Những hệ thống hỗ trợ tối thiểu

Với nhiều services, thường cần:

- Build pipeline và artifact versioning.
- Deployment orchestration.
- Service discovery/routing.
- Secrets/config management.
- TLS/service identity giữa các thành phần.
- Metrics, centralized logs và distributed tracing.
- Monitoring/alerting và trực xử lý sự cố.
- Schema/API version compatibility.
- Resource quotas, autoscaling, backpressure.
- Incident runbooks, retries/circuit breakers.

Không phải mọi mục đều bắt buộc phải do đội tự xây; nền tảng quản lý sẵn có có thể giảm gánh nặng, nhưng **vẫn có hợp đồng, chi phí và failure modes**.

### 15.2. Một service mới là một mục vận hành

Mỗi service có:

- Một runtime cần patch/update.
- Quyền truy cập cần giới hạn.
- Resource/cost allocation.
- SLO và alert thresholds.
- Khả năng crash, timeout, memory leak.
- Quan hệ phụ thuộc với service khác.

Số lượng cặp service giao tiếp trong một mạng **kết nối tùy ý** có thể tăng theo \(O(n^2)\). Đây không phải kết luận rằng mọi hệ có \(n\) service đều có đúng \(n(n-1)/2\) kết nối: kiến trúc tốt giảm dependency graph và hạn chế coupling.

### 15.3. Observability

Trong monolith, một request có thể được truy theo một call stack và một trace nội bộ. Khi đi qua nhiều service:

~~~text
request_id -> gateway
              -> enrollment-service
              -> payment-service
              -> event-bus
              -> progress-worker
~~~

phải truyền **trace/operation ID** xuyên các hop, tôn trọng privacy và đối chiếu log có độ trễ/time skew.

### 15.4. Vấn đề phiên bản

Nếu service A triển khai bản mới trước B, hợp đồng phải cho phép **A mới nói chuyện với B cũ** trong thời gian rollout. Thay một method Python trong cùng deployable có thể ít tình trạng version skew hơn, dù monolith vẫn cần schema migrations có chiến lược đúng.

### 15.5. Không có đội vận hành nghĩa là rủi ro cao hơn

Một nhóm nhỏ có thể vẫn vận hành microservices nếu có nền tảng phù hợp và chuyên môn, nhưng cần tính thời gian:

- Tìm hiểu incident.
- Rotate cert/secret.
- Vá lỗi bảo mật.
- On-call.
- Phục hồi dependency.
- Test deployment giữa các phiên bản.

Chi phí ấy là **thời gian không dành cho cải thiện sản phẩm**.

### 15.6. Đừng so hạ tầng theo giá VM đơn thuần

Giá ba container có thể thấp, nhưng **total cost of ownership (TCO)** gồm nhân công, alert noise, vận hành, downtime và chi phí phát triển chậm do integration.

## 16. Quy mô đội ngũ và khả năng triển khai độc lập

Một lý do hợp lý để tách service là nhiều nhóm có **nhịp triển khai, trách nhiệm và mục tiêu kỹ thuật khác nhau**.

### 16.1. Với một nhóm nhỏ

Nếu một nhóm ba người cùng sửa identity, courses và progress, chia thành nhiều service có thể làm:

- Thay một feature cần mở nhiều repository.
- Chạy nhiều môi trường test.
- Thay API liên tục.
- Debug qua nhiều log/network boundaries.

Mỗi thay đổi nội bộ giờ trở thành **vấn đề hợp đồng phiên bản** nếu service deploy độc lập.

### 16.2. Với nhiều nhóm lớn

Nếu có ba nhóm độc lập:

- Nhóm A sở hữu thanh toán và tuân thủ.
- Nhóm B xây chấm bài cần compute riêng.
- Nhóm C sở hữu nội dung và tìm kiếm.

thì ranh giới service có thể giúp **deploy, phân quyền và mở rộng** độc lập nếu domain boundaries ổn định.

### 16.3. Team boundaries nên theo nghiệp vụ

Tách:

~~~text
Controller service
Business-logic service
Repository service
~~~

có thể tạo nhiều hop cho một workflow đơn giản mà không tạo **quyền sở hữu capability** rõ.

Một ranh giới theo nghiệp vụ như `billing` với dữ liệu và hợp đồng riêng thường dễ có lý do hơn, nếu đúng yêu cầu.

### 16.4. Independent deployment không chỉ là có nhiều Dockerfiles

Nếu deploy `progress-service` bắt buộc cùng lúc deploy `courses-service` và chạy schema migration tương thích chặt, hai service **chưa thực sự độc lập** về nhịp phát hành.

Muốn hưởng lợi ích độc lập cần:

- Backward/forward-compatible APIs.
- Contract testing.
- Data ownership đúng.
- Rollout/rollback độc lập.
- Kiểm soát dependency.

### 16.5. Monolith cũng có thể giảm xung đột nhóm

Một **modular monolith** có boundaries bằng package/module interface, code ownership, lint/test và architecture rules. Các nhóm vẫn có thể phát triển song song, dù cùng phối hợp phát hành artifact.

Khi nỗi đau phối hợp thật sự trở thành bottleneck, mới cân nhắc **đổi đơn vị triển khai**.

## 17. Security: ít ranh giới hơn không có nghĩa bảo mật tự động

Một monolith thường có **ít kết nối service-to-service** hơn, nhưng đồng thời một lỗi compromise process có thể có quyền truy cập tới nhiều mô-đun và bảng.

### 17.1. Lợi thế bảo mật khi ít service

- Ít endpoints nội bộ bị phơi bày.
- Ít certificates/secrets giữa service cần vận hành.
- Ít đường network policy cần quản lý.
- Ít loại image/runtime cần cập nhật.

### 17.2. Rủi ro của monolith có quyền quá rộng

Nếu process có một DB credential với quyền đọc/ghi toàn bộ bảng, lỗ hổng ở tính năng upload có thể làm lộ nhiều dữ liệu. **Modular boundary trong mã không phải sandbox bảo mật của OS**.

### 17.3. Khi cần ranh giới bảo mật mạnh

Những nhu cầu có thể biện minh cho process/service tách biệt:

- Xử lý payment/PII theo yêu cầu tuân thủ.
- Chạy code người dùng không tin cậy.
- Cần sandbox, quyền OS hoặc network policy khác.
- Độc lập credential và audit.
- Giới hạn blast radius của thành phần có nguy cơ cao.

### 17.4. Tách service không tự bảo mật

Nếu mọi service dùng cùng một admin key, cùng network mở toàn bộ cổng và không có auth giữa chúng, việc chia process có thể chỉ tạo **nhiều điểm tấn công hơn**.

### 17.5. Chiến lược trung gian

Giữ các module nghiệp vụ thông thường trong monolith, nhưng tách **worker thực thi mã không tin cậy** thành process/container sandbox có quyền hạn tối thiểu. Không cần biến toàn bộ hệ thành microservices chỉ để cô lập một workload đặc biệt.

### 17.6. Principle of least privilege vẫn áp dụng

Dù một hay nhiều service, áp dụng:

- Auth và authorization theo request.
- DB roles phù hợp.
- Secret management.
- Validation ở ranh giới trust.
- Audit trail.
- Network policy và egress control khi cần.

**Kiến trúc topology không thay cho mô hình đe dọa.**

## 18. Lợi thế về lập trình, kiểm thử và thay đổi yêu cầu

Trong giai đoạn khám phá sản phẩm, mô hình dữ liệu và hành vi có thể thay đổi hàng tuần. Một ranh giới microservice được đặt quá sớm có thể biến mỗi thay đổi nhỏ thành **versioned API migration**.

### 18.1. Refactor trong cùng codebase

Giả sử tính năng “tiến độ bài học” cần thêm khái niệm **hoàn thành một phần**:

~~~text
Old:
  Lesson.completed: bool

New:
  Lesson.progress: 0..100
  Lesson.status: NOT_STARTED | IN_PROGRESS | COMPLETED
~~~

Trong modular monolith, nhiều hàm/giao diện nội bộ có thể được đổi trong **cùng một refactor có test bao phủ** và cùng release. Với hệ phân tán, thay đổi có thể đòi **schema evolution, dual read/write, contract version và rollout nhiều lần**.

### 18.2. Một đường gọi dễ quan sát hơn

~~~text
HTTP handler
  -> enrollment service object
  -> progress domain policy
  -> repository
  -> transaction
~~~

Call stack cục bộ giúp debug dễ hơn một mạng nhiều service, nhất là với nhóm nhỏ. Tuy nhiên, monolith lộn xộn với global state vẫn rất khó hiểu; **cấu trúc module** mới là yếu tố then chốt.

### 18.3. Integration test

Một test có thể dựng:

- Ứng dụng.
- DB test.
- Một fake payment adapter.

Sau đó kiểm toàn bộ workflow bằng một transaction/fixture. Với microservices, cần thêm test **phiên bản API, timeout, retry, message order và deployment skew**.

### 18.4. Không cần đưa mọi logic vào một hàm

Giữ một deployable **không có nghĩa**:

~~~python
def handle_everything(request):
    # Một hàm 2000 dòng cho mọi nghiệp vụ.
    ...
~~~

Một modular monolith có thể tuân thủ **single responsibility, information hiding, dependency inversion và testability** như bất kỳ kiến trúc tốt nào.

### 18.5. Đơn giản không đồng nghĩa không có kỷ luật

Nếu không có boundary, cùng một bảng bị sửa từ 30 nơi, sự phụ thuộc sẽ tăng dù hệ ở một máy. Cần:

- Ownership cho module.
- Public API và private implementation.
- Domain invariants.
- Lint/architecture tests.
- Migrations có quy trình.
- Test unit/integration.

**Giữ monolith tốt** thường là việc xây các ranh giới code mạnh **trước khi** tạo ranh giới mạng.

## 19. Modular monolith: một artifact, nhiều mô-đun có hợp đồng

**Modular monolith** là lựa chọn trung gian đặc biệt quan trọng: ứng dụng vẫn được phát hành như một khối, nhưng các module không được truy cập tùy tiện vào dữ liệu nội bộ của nhau.

### 19.1. Sơ đồ phụ thuộc

~~~text
                   HTTP / CLI / Jobs
                          |
                          v
                   Application layer
                          |
             +------------+-------------+
             |            |             |
             v            v             v
          Courses      Enrollment     Grading
             |            |             |
             +------------+-------------+
                          |
                          v
                     Shared kernel
               (chỉ phần thực sự chung)

          Repository interfaces/adapters
                          |
                          v
                    Transactional DB
~~~

Sơ đồ là một cách tổ chức, **không phải lệnh phải có một shared kernel lớn**. Phần dùng chung quá lớn có thể làm mọi module phụ thuộc chặt trở lại.

### 19.2. Module ownership

Ví dụ:

~~~text
courses/
  api.py
  domain.py
  repository.py
  _internal/

enrollment/
  api.py
  policy.py
  repository.py
  _internal/

grading/
  api.py
  policy.py
  repository.py
  _internal/
~~~

Mỗi module công bố interface trong `api.py`. Module khác không tự import `_internal` hoặc trực tiếp sửa dữ liệu mà nó không sở hữu.

### 19.3. Ví dụ giao diện Python bằng Protocol

~~~python
from typing import Protocol


class EnrollmentReadPort(Protocol):
    def is_enrolled(self, learner_id: str, course_id: str) -> bool:
        ...


class CourseAccessPolicy:
    def __init__(self, enrollment: EnrollmentReadPort) -> None:
        self.enrollment = enrollment

    def can_access(self, learner_id: str, course_id: str) -> bool:
        return self.enrollment.is_enrolled(learner_id, course_id)
~~~

Đây là ví dụ **interface nội bộ**. Nếu sau này enrollment được tách thành service, có thể tạo một adapter RPC thực hiện cùng ý nghĩa hợp đồng, nhưng phải thêm **timeout/error semantics** mới. Không phải chỉ thay một dòng constructor mà mọi hành vi phân tán tự đúng.

### 19.4. Chỉ expose năng lực cần thiết

Nếu module Courses chỉ cần hỏi “người học có quyền truy cập không?”, đừng expose toàn bộ bảng enrollment và phương thức sửa tùy ý. Một interface nhỏ giảm khả năng coupling và là **điểm phân tách có thể lựa chọn sau này**.

### 19.5. Đường phụ thuộc không có chu trình

Một sơ đồ tốt cố giữ:

~~~text
web -> application -> domain -> port
                                  ^
                                  |
                            persistence adapter
~~~

Nếu Courses import Enrollment, Enrollment import Grading, Grading import Courses, ranh giới module thiếu rõ. Giảm vòng phụ thuộc bằng **chuyển policy vào đúng owner, dùng event nội bộ hoặc extract interface nhỏ**, không phải mặc định biến mỗi vòng import thành HTTP call.

### 19.6. Test ở cấp module

~~~python
class FakeEnrollment:
    def is_enrolled(self, learner_id: str, course_id: str) -> bool:
        return learner_id == "L42" and course_id == "CS101"


policy = CourseAccessPolicy(FakeEnrollment())
assert policy.can_access("L42", "CS101")
assert not policy.can_access("L43", "CS101")
~~~

Test này không cần một mạng service chỉ để kiểm tra quy tắc quyền. Ở production, policy còn cần xử lý **thu hồi quyền, dữ liệu bất biến, nguồn có thẩm quyền** theo hợp đồng thực.

### 19.7. Khi modular monolith vẫn là giải pháp lâu dài

Nếu business domains có quan hệ gần, cùng nhịp release, cùng transaction scope, và tải nằm trong năng lực hạ tầng, kiến trúc này có thể **tiếp tục nhiều năm**. Không có quy luật “đến mốc người dùng N thì nhất thiết phải tách”.

## 20. Cơ sở dữ liệu trong modular monolith: chia quyền sở hữu mà không chia DB sớm

Một DB chung có thể giúp transaction đơn giản, nhưng nó cũng có nguy cơ **mọi module sửa mọi bảng**.

### 20.1. Đặt ownership cho schema/bảng

~~~text
Courses module owns:
  courses, lessons

Enrollment module owns:
  enrollments, seats

Grading module owns:
  submissions, scores
~~~

Việc “sở hữu” ở đây là **quy ước mã và chính sách truy cập**, không bắt buộc mỗi module phải có một máy DB riêng.

### 20.2. Cấm ghi trực tiếp qua boundary

Nếu Courses muốn cấp quyền:

~~~text
Courses -> EnrollmentAPI.grant_access(...)
~~~

thay vì:

~~~text
Courses -> UPDATE enrollments SET ...
~~~

cho dù cả hai module cùng một DB, interface giúp **cô lập invariant**.

### 20.3. Có nên cấm mọi join liên module?

Không có quy tắc tuyệt đối. Một báo cáo tổng hợp có thể dùng SQL join/readonly view để đạt hiệu năng và tính nhất quán theo snapshot. Nhưng cần:

- Biết bảng nào thuộc module nào.
- Không đưa logic sửa nghiệp vụ vào một query rải rác.
- Xem xét chi phí migration nếu sau này tách DB.
- Dùng reporting model hoặc materialized view khi phù hợp.

Nếu áp dụng “mỗi module tuyệt đối không bao giờ biết dữ liệu module khác” một cách cực đoan, có thể tạo **N+1 calls/khó báo cáo** mà chưa có lợi ích thực tế.

### 20.4. Một transaction xuyên module trong cùng DB

Trong monolith, một application service có thể điều phối thay đổi của hai module trong **cùng DB transaction** khi invariant thực sự đòi hỏi. Điều này thuận lợi nhưng cũng chỉ ra hai module **có coupling giao dịch**.

Trước khi tách, cần quyết định **ai sở hữu invariant** hoặc có thể chuyển sang eventual consistency hay không.

### 20.5. Migration schema

Khi đổi từ `completed BOOLEAN` sang `status ENUM`, nên dùng cách:

1. Add field mới tương thích.
2. Backfill có kiểm soát.
3. Code chuyển dần sang field mới.
4. Kiểm bất biến và quan sát.
5. Remove field cũ sau khi không còn dependency.

Đây là tư duy **expand–migrate–contract**, có ích ngay cả với monolith và càng quan trọng khi có nhiều version chạy đồng thời.

### 20.6. Một DB chung không phải vô hạn

Nếu database bão hòa vì CPU, locking, I/O hoặc kích thước, vẫn cần:

- Tối ưu query/index.
- Cân đối isolation/transaction duration.
- Read replicas nếu read-heavy và chấp nhận consistency.
- Partitioning hoặc sharding khi cần.
- Loại workload analytics khỏi đường giao dịch nếu phù hợp.

**Không nhân thêm application services để giả vờ DB đã được scale.**

## 21. Background job không đòi hỏi microservices toàn hệ

Một số tác vụ không cần hoàn thành trước response của người dùng:

- Gửi email thông báo.
- Tạo thumbnail.
- Chấm một bài nặng.
- Tính báo cáo tổng hợp.
- Rebuild search index.

Có thể tổ chức **worker chạy nền** mà vẫn giữ business code trong cùng repo/artifact hoặc một nhóm package.

### 21.1. Một ứng dụng, hai loại process

~~~text
                +----------------------+
Web requests -> | Application codebase |
                +----------------------+
                         |
                 +-------+--------+
                 |                |
              Web worker      Job worker
                 |                |
                 +-------+--------+
                         |
                      Database
~~~

Các process có thể chạy cùng host trong giai đoạn đầu hoặc khác host khi cần, nhưng vẫn chia sẻ **một vòng release code** nếu thiết kế như vậy.

### 21.2. Tránh giữ job quan trọng chỉ trong RAM

~~~python
# Phản mẫu nếu job phải sống sót sau process crash.
pending_jobs.append(("grade", submission_id))
~~~

Khi process restart, danh sách RAM mất. Nếu xử lý job bền vững, cần queue/table/outbox có bảo đảm phù hợp và worker có **idempotency**.

### 21.3. Trạng thái job

~~~text
QUEUED -> RUNNING -> COMPLETED
    |        |
    |        +--> RETRYABLE_FAILURE -> QUEUED
    |
    +--> CANCELLED (theo business rules)
~~~

Một worker crash sau khi commit điểm nhưng trước ack có thể khiến job được nhận lại. Phải **khử trùng theo ID bài nộp**, kể cả khi worker cùng codebase.

### 21.4. Lợi thế của async job

Nếu thao tác chấm mất 20 giây, browser không nhất thiết phải chờ một request HTTP 20 giây:

~~~text
POST /submissions -> 202 Accepted + operation_id
Worker grades asynchronously
GET /operations/{id} -> COMPLETED / PENDING
~~~

Đây là API giả định. Cần xác định khi nào job được nhận **bền vững**, tránh trả 202 trước khi công việc có thể phục hồi.

### 21.5. Tách workload thay vì tách mọi domain

Nếu job chấm cần GPU, có thể đặt **worker grading** trên máy GPU, trong khi API và các module khác vẫn một monolith. Đó là giải pháp **tách đúng điểm nghẽn**, không cần microservices cho identity, lessons và progress.

### 21.6. Lưu ý triển khai chung

Nếu web và worker dùng chung codebase nhưng khác process, vẫn có:

- Version compatibility giữa job payload và worker.
- Retry/redelivery.
- Queue latency.
- Lifecycle của worker.

“Cùng repo” không xóa những vấn đề ấy; chỉ giúp quản lý source/release chung dễ hơn.

## 22. Cache, CDN và dữ liệu đọc: mở rộng mà không tách toàn bộ nghiệp vụ

Nhiều hệ thống có phần lớn lưu lượng là **đọc nội dung**. Đây thường là cơ hội tối ưu lớn trước khi chia microservices.

### 22.1. Cache ở các lớp khác nhau

~~~text
Browser cache
    |
    v
CDN / edge cache
    |
    v
App process cache
    |
    v
Database
~~~

Không phải mọi request đều phải đi tới DB. Bài học tĩnh, hình ảnh và tài liệu có thể phù hợp với **cache/CDN** theo policy.

### 22.2. Cache hit giảm tải

Nếu có 1.000 request/s và 90% request được cache phục vụ trước khi đến origin, trong mô hình giản lược:

\[
\lambda_{\mathrm{origin}}=1000(1-0.9)=100\ \mathrm{req/s}.
\]

Đây là quan hệ toán học theo giả thiết cache hit trên đúng tập request; không tự tính thêm invalidation, refresh và traffic nội bộ.

### 22.3. Nhưng cache có thể sai

Điểm số, quyền truy cập và trạng thái thanh toán cần chính sách:

- TTL.
- Invalidation.
- Tên phiên bản.
- Per-user/tenant isolation.
- Consistency freshness.

Đặt cache cho dữ liệu nhạy cảm mà không kiểm soát key/quyền có thể **lộ dữ liệu giữa người dùng**.

### 22.4. Không dùng cache làm source of truth

Một cache mất khi restart không nên là nơi duy nhất lưu **điểm thi đã commit**. Bản có thẩm quyền cần durable storage và quy tắc phục hồi.

### 22.5. Read replica

Nếu DB đọc là bottleneck, có thể bổ sung read replica theo DBMS. Nhưng:

- Dữ liệu có thể trễ.
- Read-your-writes không luôn được bảo đảm.
- Replica có thể nhận lỗi logic đã commit.
- Phải có backup độc lập.

**Thêm read replica** vẫn có yếu tố phân tán nhưng không yêu cầu chia ứng dụng thành microservices.

## 23. Mở rộng dọc, nhiều process và nhiều replica của monolith

Thay vì chuyển ngay sang distributed domain services, có một “thang mở rộng” hợp lý.

### 23.1. Bậc 1 — Tối ưu phần đang chậm

Đo profiler, SQL query plan, memory allocation, connection pool, cache behavior. Một index đúng có thể cải thiện query nhiều hơn việc tách một service.

### 23.2. Bậc 2 — Mở rộng dọc

**Vertical scaling** là nâng tài nguyên cho một máy/node: CPU, RAM, storage hoặc I/O tier. Ưu điểm có thể:

- Không thay đổi business APIs.
- Giữ transaction boundary.
- Dễ triển khai và gỡ lỗi.

Giới hạn:

- Trần cấu hình của máy.
- Chi phí không tuyến tính.
- Có thể phải downtime khi nâng cấu hình.
- Vẫn một failure domain nếu không có replica/failover.

### 23.3. Bậc 3 — Tăng mức đồng thời trong host

Nhiều web workers, thread hoặc async I/O có thể tận dụng đa lõi và che độ trễ I/O. Nhưng **state trong RAM giữa process không tự chia sẻ**; session/counter quan trọng phải có nguồn chung phù hợp.

### 23.4. Bậc 4 — Nhân bản monolith

~~~text
                     Load balancer
                    /             \
                   v               v
               App Node A       App Node B
                    \             /
                     v           v
                        DB
~~~

Lợi ích:

- Tăng năng lực HTTP nếu app tier là bottleneck.
- Cho phép một node hỏng mà còn node khác trong giả thiết.
- Triển khai rolling/canary theo chiến lược.

Chi phí:

- Session management.
- Shared caches/stores.
- Idempotency giữa instances.
- Health checks và load balancing.
- DB có thể thành bottleneck.

### 23.5. Stateless app tier

Để dễ nhân bản, giảm phụ thuộc vào **state duy nhất trong RAM của một instance**. Dùng:

- Signed session/token thích hợp, hoặc state store chung theo policy.
- Stable operation ID.
- Durable queues.
- DB cho nghiệp vụ và nguồn trạng thái có thẩm quyền.

“Stateless” không có nghĩa app **không dùng database**, mà là mỗi instance có thể thay thế nhau mà không mất trạng thái phiên/operation cần được giữ.

### 23.6. Bậc 5 — Tách workload đặc biệt

Ví dụ:

- Search index/query trên hệ chuyên dụng.
- GPU grading worker.
- Analytics batch store.
- Media transcoding.

Tách từng **nút thắt có bằng chứng** thường dễ kiểm soát hơn tách mọi chức năng trong một lần.

### 23.7. Bậc 6 — Tách bounded context độc lập

Chỉ khi có nhu cầu vận hành/đội ngũ/dữ liệu rõ ràng mới xét tách nhiều domain services. Cần đo lại **latency, consistency và tổng chi phí** sau mỗi bước.

### 23.8. Thang không bắt buộc đi theo đúng thứ tự

Nếu yêu cầu luật pháp buộc dữ liệu ở hai khu vực, hoặc cần sandbox mã không tin cậy ngay từ ngày đầu, có thể tách một số thành phần **trước khi đạt giới hạn CPU**. Đây là **khung suy nghĩ**, không phải quy tắc cứng.

## 24. Tổng chi phí sở hữu: bài toán kinh tế kỹ thuật

Quyết định kiến trúc không chỉ là tổng chi phí server; phải xem **thời gian xây dựng, số người vận hành, ảnh hưởng khi lỗi và cơ hội kinh doanh bị bỏ lỡ**.

### 24.1. Mô hình TCO

Một mô hình đơn giản:

\[
C_{\mathrm{total}}
=C_{\mathrm{infra}}
+C_{\mathrm{operations}}
+C_{\mathrm{development}}
+C_{\mathrm{incidents}}
+C_{\mathrm{migration}}.
\]

Các số hạng có thể tính trong một quý/năm:

- \(C_{\mathrm{infra}}\): compute, DB, storage, bandwidth, queue.
- \(C_{\mathrm{operations}}\): công bảo trì, on-call, đào tạo, bảo mật.
- \(C_{\mathrm{development}}\): tích hợp, contract tests, CI/CD, feature changes.
- \(C_{\mathrm{incidents}}\): downtime và công phục hồi, theo mô hình rủi ro.
- \(C_{\mathrm{migration}}\): một lần hoặc phân bổ cho nhiều năm.

### 24.2. So sánh hai phương án giả định

| Chi phí mỗi tháng | Monolith có module | Nhiều domain services |
| --- | ---: | ---: |
| App compute | 200 đơn vị | 300 đơn vị |
| DB/storage | 300 | 400 |
| Networking, tracing, queue bổ sung | 50 | 250 |
| Vận hành kỹ thuật | 400 | 1.000 |
| **Tổng ví dụ** | **950** | **1.950** |

Đơn vị tùy chọn, **số minh họa hoàn toàn giả định**, chưa đưa các khoản phát triển và incident vào. Bảng không chứng minh monolith luôn rẻ: hệ lớn có thể tiết kiệm đáng kể khi **chỉ autoscale một service nóng**.

### 24.3. Khi tách service có thể tiết kiệm

Giả sử chấm bài cần GPU đắt, phần đọc bài chỉ cần CPU nhỏ:

~~~text
All-in-one monolith instances:
  mọi instance đều phải mang GPU?

Separated grading worker:
  API instances: CPU
  Grading pool: GPU only when needed
~~~

Tách workload có thể giảm chi phí **nếu thực tế workload và platform buộc resource đồng vị** trong phương án đầu. Nhưng vẫn có thể có một codebase với worker pool GPU riêng; **tách tài nguyên không đòi tách mọi domain và ownership dữ liệu**.

### 24.4. Chi phí của rủi ro

Một mô hình kỳ vọng:

\[
E[C_{\mathrm{incident}}]
=\sum_i P_i\cdot L_i
\]

với \(P_i\) là xác suất sự cố loại \(i\) theo kỳ và \(L_i\) là tổn thất ước lượng. Cần hiểu con số ước lượng có độ bất định cao và sự cố **có thể tương quan**.

### 24.5. Đừng tối ưu theo tổng máy nhỏ nhất

Một hệ giá hạ tầng thấp nhưng không ai biết restore có thể gây rủi ro lớn. Một hệ microservices mạnh trên giấy nhưng quá nhiều alert cũng có thể làm nhóm bỏ qua tín hiệu quan trọng. TCO nên bao gồm **tính đáng tin và khả năng đội ngũ vận hành thực sự**.

### 24.6. Giá trị của khả năng đổi quyết định

Một modular monolith rõ boundaries thường tạo **option value**: ta có thể đợi tới khi biết rõ domain nào thật sự nóng hoặc cần độc lập, rồi tách nó sau. Không phải mọi lựa chọn sớm đều tạo lợi ích nếu sản phẩm còn thay đổi.

## 25. Những dấu hiệu nên tiếp tục giữ một máy hoặc một khối

Đây là danh sách các **điều kiện hỗ trợ quyết định**, không phải điều kiện cần và đủ theo toán học.

### 25.1. Sản phẩm mới và mô hình nghiệp vụ còn đổi nhanh

Nếu nhóm đang kiểm chứng ý tưởng, tập trung vào **phát hành và học từ phản hồi** quan trọng hơn độc lập deployment cho những domain chưa ổn định.

### 25.2. Tải vẫn dưới năng lực có dự phòng

Nếu load test thực tế cho thấy:

- Latency và error rate đạt SLO.
- CPU/RAM/DB còn headroom thích hợp.
- Backup/restore đáp ứng RPO/RTO.
- Đỉnh tải có thể xử lý bằng queue/cache.

thì chưa có lý do về capacity buộc phân tán domain services.

### 25.3. Các nghiệp vụ cần transaction liên bảng

Nếu enrolment, capacity và receipt liên quan chặt trong một transaction, giữ một DB và ranh giới application đơn giản có thể giảm đáng kể rủi ro **partial commit**.

### 25.4. Một nhóm nhỏ sở hữu toàn bộ hệ

Không có nhiều release schedules độc lập, nên tách service có thể chỉ tạo thêm deployment và contract churn.

### 25.5. Dữ liệu và giao tiếp có quan hệ chặt

Nếu một request thường cần join nhiều domain và nhất quán ngay, tách DB theo tên module dễ gây **distributed joins, API fan-out và lag**.

### 25.6. Mục tiêu phục hồi cho phép đơn máy

Nếu mất một host được phép gây gián đoạn có giới hạn, có backup/DR drill đáp ứng, single machine có thể hợp lý về availability. Điều này cần được **chấp thuận từ yêu cầu nghiệp vụ**, không chỉ do team thích đơn giản.

### 25.7. Chưa có vận hành phân tán trưởng thành

Nếu chưa có quan sát request xuyên dịch vụ, testing lỗi mạng hoặc quy trình trực xử lý sự cố, tăng số service có thể làm **giảm reliability thực tế**.

### 25.8. Chỉ một chức năng có tải riêng

Ví dụ chỉ grading cần GPU: tách worker grading là đủ ở giai đoạn này. Không có lý do tự nhiên phải tách identity, courses, enrolment và notifications ngay.

### 25.9. Không có yêu cầu geographical/data sovereignty

Nếu dữ liệu được phép tập trung, latency tới một vùng đáp ứng SLO, không cần phân vùng theo pháp lý và không có yêu cầu offline multi-site, một vùng/một primary có thể đủ theo kịch bản.

### 25.10. Đội đã có mô-đun hóa hiệu quả

Nếu thay một tính năng chỉ sửa code của module chủ và ít làm vỡ module khác, các **lợi ích bảo trì** mà microservices hứa hẹn đã đạt được một phần mà không cần thêm mạng.

## 26. Những tín hiệu cần cân nhắc phân tán hoặc tách dịch vụ

Không có một mốc duy nhất như “100.000 user” để bật microservices. Các tín hiệu đáng chú ý:

### 26.1. Tải vượt khả năng máy phù hợp sau tối ưu

Profiler, load test, capacity planning cho thấy một host không còn đáp ứng **latency/throughput/cost SLO** dù đã tối ưu phần hợp lý.

### 26.2. Dữ liệu vượt phạm vi một DB/node

Dataset lớn hơn năng lực storage/IOPS hoặc write throughput của một node; cần partition/sharding, phân chia dữ liệu hoặc kho lưu trữ chuyên biệt.

Đây là **quyết định dữ liệu phân tán**, không nhất thiết đồng thời phải chia mọi application module.

### 26.3. SLO availability cao hơn một host đáp ứng

Yêu cầu tiếp tục phục vụ khi **host/AZ/region** lỗi có thể buộc triển khai dự phòng trong miền lỗi khác. Có thể đạt bằng **nhiều monolith replicas và HA DB**, không bắt buộc microservices.

### 26.4. Workload quá khác nhau

Search, video processing, AI inference, transactional checkout có những **resource/latency patterns khác**. Tách worker/compute pool có thể cho autoscale và isolation hiệu quả.

### 26.5. Khả năng tách sự cố thực sự cần thiết

Nếu một thành phần không tin cậy/ngốn CPU có thể làm crash toàn process, **process isolation/resource quotas** có thể là yêu cầu. Cần test rằng failure ở một thành phần **không làm ngừng** những chức năng trọng yếu.

### 26.6. Nhiều đội sở hữu domain ổn định

Các nhóm cần tự triển khai, có hợp đồng rõ và quy trình thay đổi độc lập; thay đổi của một domain làm cả monolith release trở thành bottleneck thường xuyên.

### 26.7. Ranh giới pháp lý/bảo mật

Yêu cầu dữ liệu phải ở những vùng, hệ thống hay mức quyền khác nhau có thể đòi hỏi ranh giới cứng hơn module code.

### 26.8. Hệ có nhiều nơi cần hoạt động độc lập khi mạng mất

Ví dụ cơ sở giáo dục ở nhiều địa điểm phải cho phép học offline, sau đó đồng bộ. Đây là **yêu cầu phân tán thực sự**, cần xung đột dữ liệu/merge protocol, không thể giải quyết chỉ bằng đặt app một máy trung tâm.

### 26.9. Phân tích thay đổi thường xuyên kéo theo coupling

Nếu hai domain đã ổn định nhưng vẫn phải liên tục phát hành chung do shared code/config và ownership khác nhau, có thể xem **extract** một bounded context. Trước đó hãy kiểm xem có thể xử lý bằng module boundary trong cùng deployable hay không.

### 26.10. Tín hiệu phải dẫn tới giải pháp vừa đủ

| Tín hiệu | Giải pháp đầu tiên nên xem | Không tự suy ra |
| --- | --- | --- |
| CPU app tăng | Profile, tăng worker/CPU, replica | Chia 20 microservices |
| DB query chậm | Index, schema, query plan | Tách DB cho từng endpoint |
| API chấm ảnh hưởng đọc bài | Worker pool và resource isolation | Phân tán mọi business domain |
| Host lỗi làm downtime | Replica, failover, DR | Service-per-table |
| Nhiều nhóm deploy xung đột | Modular boundaries, release process | Microservice ngay |
| Data residency theo vùng | Regional data design | Một global DB vô điều kiện |
| Write throughput vượt một node | Partition/sharding/appropriate store | Chuyển mọi logic sang RPC |

### 26.11. Khi quyết định tách, viết rõ giả thuyết

Ví dụ:

~~~text
Tách Grading worker sang GPU pool sẽ:
  - giảm p95 latency API đọc bài dưới 200 ms
  - giảm chi phí GPU khi tải thấp
  - không làm mất/nhân đôi job khi worker crash
  - giữ nguyên quyền truy cập và nguồn dữ liệu điểm

Chấp nhận thêm:
  - queue và job versioning
  - retry, idempotency, dead-letter
  - monitoring backlog
~~~

Một quyết định như vậy **có thể kiểm bằng benchmark và fault test**.

## 27. Phản mẫu: một khối quá chặt và phân tán quá sớm

Không nên biến “giữ monolith” thành cái cớ không thiết kế:

### 27.1. Ball of mud

~~~text
courses imports progress
progress imports billing
billing imports courses
mọi module cùng ghi users table
~~~

Đây là dấu hiệu **coupling code và dữ liệu**, không phải bằng chứng phải thêm network. Cần chỉnh boundary và ownership trước.

### 27.2. Distributed monolith

Một hệ có 15 services nhưng:

- Mọi feature phải deploy đồng thời.
- Các service đọc/ghi cùng bảng tùy ý.
- Có chuỗi RPC đồng bộ dài.
- Các service dùng chung một model package luôn phải update.

thì đã có **chi phí phân tán** mà chưa đạt **lợi ích độc lập**.

### 27.3. Microservice per table

~~~text
users table -> users service
courses table -> courses service
lessons table -> lessons service
submissions table -> submissions service
~~~

Nếu mỗi workflow cần join qua bốn services, thiết kế có thể gây **chatty network** và khó transaction. Chia theo **business capability/bounded context và dữ liệu được sở hữu** mới là một hướng đáng xem, không phải một bảng = một service.

### 27.4. Shared database không có ownership

Các services triển khai độc lập nhưng cùng trực tiếp sửa một schema không có hợp đồng. Một thay đổi migration từ service A có thể làm service B lỗi bất ngờ. Nếu muốn ownership độc lập, cần **thiết kế quyền sở hữu dữ liệu và API**, không chỉ Dockerfiles riêng.

### 27.5. Sử dụng event cho mọi lời gọi

Một thao tác cần đọc kết quả tức thì và có invariant chặt không nhất thiết thích hợp với eventual consistency. Dùng event “vì hiện đại” có thể làm tăng độ khó debugging và correctness.

### 27.6. Đồng bộ hóa mọi thứ qua RPC

Tách một module nhưng giữ mọi lời gọi nội bộ nguyên trạng theo HTTP có thể tạo **N+1, fan-out và timeout chain**. Trước khi tách, cần thiết kế API **coarse-grained** theo nghiệp vụ.

### 27.7. Một host cho tất cả “microservices” để có HA

Chạy 12 container trên cùng một host không giải quyết mất host. Chúng vẫn chung failure domain; có thể còn nhiều nơi lỗi process khác nhau.

### 27.8. Kube-first mà không có yêu cầu

Container orchestration có thể rất hữu ích ở quy mô phù hợp. Nhưng xây đầy đủ service mesh, autoscaling và tracing khi chỉ có một deployment nhỏ có thể làm **thời gian vận hành tăng** mà chưa cải thiện mục tiêu kinh doanh. Chọn công nghệ dựa trên yêu cầu cụ thể.

### 27.9. “Monolith không bao giờ scale”

Monolith có thể scale dọc, tăng worker, cache/CDN, nhân bản app tier và dùng DB phù hợp. Giới hạn chỉ hiện ra ở **workload và deployment cụ thể**, không phải tên kiến trúc.

### 27.10. “Microservices tự tăng availability”

Nếu thêm các dependency nối tiếp không có fallback và failover, availability end-to-end có thể **giảm**. Cần xác định blast radius và fault isolation bằng thử nghiệm, không bằng sơ đồ.

## 28. Lộ trình tách dần: giữ khả năng quay lại

Khi bằng chứng chỉ ra một bounded context nên tách, quá trình an toàn thường **đi từng bước**, không phải rewrite toàn hệ.

### 28.1. Bước 1 — Dọn boundary trong code

Trước:

~~~text
Progress reads grading internal table
Enrollment edits grading status
Grading imports progress internals
~~~

Sau:

~~~text
Progress -> GradingReadPort
Enrollment -> GradingCommandPort
Grading owns its data/invariants
~~~

Đây là thay đổi **trong monolith**, chưa có network và có thể test đầy đủ.

### 28.2. Bước 2 — Đo dữ liệu trao đổi

Ghi lại:

- Các method và payload.
- Số calls/second, payload size.
- Các query cross-module.
- Những transaction xuyên boundary.
- Latency/error budgets.
- Ownership của invariant.

Nếu vẫn cần 1.000 calls/second với payload nhỏ tuần tự, cần thiết kế lại API trước khi thêm RPC.

### 28.3. Bước 3 — Chọn một capability có đầu vào/đầu ra rõ

Ví dụ worker chấm bài nhận:

~~~json
{
  "operation_id": "grade-317",
  "submission_id": "S-317",
  "grading_policy_version": "v4"
}
~~~

Job được xử lý có idempotency và tạo kết quả trong nguồn dữ liệu đúng hợp đồng. Tách workflow này thường dễ kiểm hơn tách một module trung tâm mà toàn hệ gọi mọi request.

### 28.4. Bước 4 — Strangler pattern

Đường cũ và đường mới có thể cùng tồn tại có kiểm soát:

~~~text
                       Router / feature flag
                       /                   \
                      v                     v
                Old grading          New grading worker
~~~

Chạy song song có thể hỗ trợ **shadow read/compare** cho các phép toán thuần hoặc read-only. Với **writes/side effects**, không được gửi hai bản production tạo hai kết quả chỉ để đối chiếu; cần shadow mode không gây side effect hoặc kiểm thử dữ liệu giả.

### 28.5. Bước 5 — Hợp đồng và tương thích

Thiết kế:

- Versioned schema/payload.
- Timeout và retry.
- Idempotency/operation IDs.
- Auth/service identity.
- Consistency semantics.
- Backward compatibility.
- Observability.
- Contract tests.

### 28.6. Bước 6 — Migrate dữ liệu cẩn thận

Nếu cần tách DB:

1. Xác định nguồn có thẩm quyền.
2. Snapshot/backfill dữ liệu theo mốc.
3. CDC/outbox cho các cập nhật mới theo quy tắc.
4. Đối soát số lượng/hash/invariants.
5. Chuyển quyền ghi có kiểm soát.
6. Có rollback plan nhưng **không giả định rollback dễ sau khi đã phát sinh writes trên hai phía**.

Một giai đoạn **dual write** không nguyên tử dễ gây lệch, nên cần protocol và cơ chế reconciliation.

### 28.7. Bước 7 — Canary và quan sát

Chuyển một phần traffic theo điều kiện, đo:

- Correctness/invariant violations.
- p95/p99.
- Error rate.
- Queue backlog.
- Retry/duplicate counts.
- Cost và incident burden.

Nếu mục tiêu không đạt, nên **có điều kiện rollback hoặc dừng mở rộng**, không tiếp tục chỉ vì đã đầu tư.

### 28.8. Bước 8 — Dọn code cũ khi đã đủ bằng chứng

Chỉ xóa đường cũ sau khi:

- Không còn callers.
- Dữ liệu được đối soát.
- Retention/restore path đúng.
- Service mới đáp ứng SLO và on-call readiness.
- Không có side effect cũ cần tiếp tục xử lý.

### 28.9. Khả năng quay lại là một yêu cầu kỹ thuật

Một phân tách không có rollback/data reconciliation thường rủi ro. Hãy giới hạn phạm vi chuyển đổi để **nếu thử nghiệm không đạt, có thể khôi phục hành vi mà không làm mất dữ liệu hợp lệ**.

## 29. Case study A: nền tảng học tập ở giai đoạn ra mắt

Một nhóm phát triển sản phẩm học lập trình cho 15 trường thử nghiệm. Đây là ví dụ **giả định** để thực hành ra quyết định, không phải dữ liệu của một công ty thật.

### 29.1. Yêu cầu

~~~text
Users registered:          12,000
Peak concurrent learners:  600
Peak requests/s:           120
App p95 target:            300 ms (các API đọc chính)
Submissions/day:           7,000
Dataset DB:                80 GB
Team:                      4 developers
Availability objective:    99.5% theo cửa sổ đo được định nghĩa
RPO:                       <= 30 phút
RTO:                       <= 3 giờ
~~~

Những con số chỉ tạo **bối cảnh bài tập**. Không suy ra một máy bất kỳ chắc chắn xử lý được 120 req/s: kết quả phụ thuộc code, query, máy, payload và điều kiện tải.

### 29.2. Đề xuất ban đầu

~~~text
                  Browser / mobile
                         |
                         v
                    Web server
                         |
                         v
                Modular monolith
        +-----------+-----------+--------+
        |           |           |        |
     Identity    Courses   Enrollment  Grading
        |           |           |        |
        +-----------+-----------+--------+
                         |
                         v
                 Transactional DB
                         |
                         +----> Backup + log archive
                         |
                  Background job queue
                         |
                         v
                   Grading worker
~~~

Nếu worker chạy cùng host, vẫn một failure domain về host. Nếu queue/DB ở dịch vụ quản lý riêng, **hệ tổng thể đã có phụ thuộc phân tán**, dù domain logic chủ yếu nằm trong modular monolith.

### 29.3. Tại sao chưa tách sáu microservices?

Đội chỉ có bốn người, business rules còn thay đổi, enrollment và progress có quan hệ dữ liệu chặt. Sáu services có thể tạo:

- Nhiều API/version contracts.
- Nhiều unit deployments.
- Chạy integration tests phức tạp hơn.
- Thêm RPC cho một trang học.
- Nhiều nguồn state cần phục hồi.

Chưa có bằng chứng các chi phí ấy được bù lại bằng năng lực độc lập.

### 29.4. Nhưng có những việc phải thiết kế ngay

Ngay cả monolith nhỏ cũng cần:

- Module boundary và code ownership.
- DB constraints/transactions.
- Bảo vệ session/permission.
- Backup thử restore.
- Timeout/retry cho provider ngoài.
- Queue/job idempotency nếu có job bền vững.
- Metrics và load test.

**Giữ đơn giản không đồng nghĩa chấp nhận thiếu tính đúng hoặc thiếu phục hồi.**

### 29.5. Một bài đo thực nghiệm

Giả sử load test theo workload đã mô phỏng cho kết quả:

| Mức tải | p95 API đọc | Error rate | CPU app | DB CPU |
| --- | ---: | ---: | ---: | ---: |
| 60 req/s | 80 ms | 0.0% | 18% | 15% |
| 120 req/s | 125 ms | 0.0% | 37% | 28% |
| 240 req/s | 220 ms | 0.1% | 70% | 53% |
| 360 req/s | 510 ms | 1.8% | 95% | 69% |

**Các số liệu này được dựng cho bài học**, không phải kết quả benchmark thực. Nếu target p95 dưới 300 ms ở 120 req/s và headroom dự kiến 2x, hệ này **có cơ sở** để giữ modular monolith trong ngắn hạn; nhưng cần test đỉnh nộp bài, dependency errors và định nghĩa load mix.

### 29.6. Quyết định về chấm bài

Job chấm bài có thể làm CPU tăng đột biến. Thay vì tách mọi domain, dùng:

- Durable job queue/outbox.
- Worker riêng có concurrency limit.
- Trạng thái `QUEUED/RUNNING/COMPLETED`.
- Idempotency theo submission ID.

Nếu sau này cần GPU, chỉ di chuyển worker sang host GPU, giữ cùng domain contract.

### 29.7. Quyết định về availability

Mục tiêu availability 99.5% không tự cho phép bỏ qua sự cố. Cần:

- Single-host failure runbook.
- Backup độc lập có test.
- RPO/RTO chứng minh bằng diễn tập.
- Giám sát và restart automation.

Nếu ứng dụng buộc phải phục vụ **ngay cả khi một host hỏng**, bước kế tiếp có thể là thêm **replica app tier + DB failover phù hợp**, không nhất thiết tách microservices.

### 29.8. Kết luận case A

**Quyết định có căn cứ:** modular monolith, database transaction, worker nền bền vững, backup/observability và kiểm tra giới hạn theo tải thực. Không thêm network boundaries cho các chức năng chưa có nhu cầu độc lập.

## 30. Case study B: cùng sản phẩm, khi tăng trưởng

Ba năm sau, tình hình giả định đã khác:

~~~text
Registered learners:       3,000,000
Peak requests/s:           9,000
Peak grading jobs/s:       500
Media uploaded/day:        8 TB
Regions served:            3
Engineering teams:         12
Strict score correctness:  required
Availability target:       cao hơn giai đoạn A
~~~

**Không tự suy ra từ số này rằng mọi module phải trở thành service**. Ta phân tích từng bottleneck và yêu cầu.

### 30.1. Dấu hiệu thứ nhất: traffic đọc bài cao

Nếu phần lớn request đọc nội dung tĩnh:

~~~text
Browser -> CDN -> static lesson/media
            |
            +-> Origin on cache miss
~~~

Một CDN/versioned static content có thể giảm đáng kể origin load **mà không chia Courses domain thành nhiều microservices**.

### 30.2. Dấu hiệu thứ hai: grading cần GPU và batch

Grading có thể được tách thành pool chuyên dụng:

~~~text
API monolith -> durable queue -> GPU grading workers
      |                              |
      +----------- DB/state --------+
~~~

Ở đây đã có phân tán một workload, với yêu cầu **job ID, retry, idempotency, ordering và model version**. Tuy nhiên identity, courses và enrollment vẫn có thể cùng deployable.

### 30.3. Dấu hiệu thứ ba: database ghi quá tải

Nếu 9.000 req/s nhưng chỉ một phần nhỏ ghi, query/index/cache có thể vẫn đủ. Nếu write throughput/bottleneck thật sự vượt một node, cần:

- Phân tích transaction nóng.
- Kiểm tra partition keys.
- Read/write separation khi hợp đồng cho phép.
- Chọn DB/storage hỗ trợ scale theo nhu cầu.
- Đánh giá cross-partition transaction cost.

**Tách application code mà giữ đúng một DB đang nghẽn** sẽ không giải quyết gốc vấn đề.

### 30.4. Dấu hiệu thứ tư: đội ngũ và release cycles

Nhóm thanh toán có compliance, release và security controls khác nhóm nội dung. Nếu bounded context ổn định và cần quyền sở hữu độc lập, có thể tách **Billing** thành service với datastore và protocol phù hợp.

Nhưng việc tách Billing cần:

- Stable operation/payment IDs.
- Idempotency và reconciliation.
- Source of truth.
- Auth/audit.
- Trạng thái saga nếu workflow xuyên DB.

Không nên tách billing chỉ vì “mỗi nhóm cần một tên service”.

### 30.5. Dấu hiệu thứ năm: nhiều khu vực địa lý

Nếu người dùng trải ở ba vùng có RTT lớn và yêu cầu data residency:

- Static content có thể cache gần người dùng.
- API đọc có thể cần regional replicas.
- Personal data có thể phải lưu theo vùng.
- Một số operations có thể cần global coordination.

Đây là **bài toán phân tán thực sự**. Cần xác định dữ liệu nào **được phép eventual** và dữ liệu nào đòi **strong consistency**.

### 30.6. Nguy cơ khi cố giữ mọi thứ trên một máy

Nếu measured capacity cho thấy host duy nhất không đáp ứng đỉnh tải, backup quá lâu, không đủ HA và một nhóm cần release độc lập, cố giữ đúng **một host** có thể gây sự cố thường xuyên. “Đơn giản” không được biến thành **bỏ qua giới hạn vật lý**.

### 30.7. Quyết định không nhất thiết là “chuyển toàn bộ”

Một phương án:

~~~text
             Regional frontend / CDN
                       |
                       v
                Core modular monolith
                 /       |        \
                v        v         v
         Transactional  Search   Async Grading
            store        index    GPU worker pool
                 \
                  \--> Billing service (independent)
~~~

Topology thực phụ thuộc RPO/RTO và pháp lý; sơ đồ chỉ minh họa **kiến trúc lai**.

### 30.8. So sánh before/after có tiêu chí

| Chỉ tiêu | Trước khi tách | Mục tiêu sau tách | Cách kiểm |
| --- | --- | --- | --- |
| p95 đọc bài | Quá SLO lúc đỉnh | Đạt SLO | Load test/canary |
| Tải GPU | Làm nghẽn API | Cô lập grading | Saturation test |
| Mất job chấm | Chưa rõ | Không mất effect theo hợp đồng | Kill worker/replay test |
| Billing releases | Phụ thuộc core | Independent deployments | Contract/rollout test |
| RTO khi hỏng host | Quá dài | Đạt mục tiêu | DR drill |
| Chi phí | Baseline đo được | Chấp nhận tradeoff | TCO theo kỳ |

Không có test nào trong bảng được phép bỏ qua vì sơ đồ “trông có vẻ scalable”.

### 30.9. Kết luận case B

Khi nhu cầu đã khác, **một số phần nên phân tán**. Nhưng bước hợp lý thường là tách **điểm nóng hoặc bounded context rõ**, giữ phần còn lại đơn giản cho tới khi có tín hiệu mới. Quyết định có thể thay đổi theo thời gian mà không phủ định lựa chọn ban đầu.

## 31. Những trường hợp cần phân tán ngay từ đầu

Không nên giáo điều rằng “mọi sản phẩm phải monolith trước”. Một số bài toán có yêu cầu phân tán **ngay trong đặc tả**, dù người dùng chưa đông.

### 31.1. Hệ thống offline-first đa địa điểm

Ba trường học cần dùng ứng dụng ngay cả khi Internet tới trung tâm bị mất. Mỗi nơi phải có **bản dữ liệu local và khả năng xử lý offline**, rồi đồng bộ sau.

Phát sinh:

- Conflict resolution.
- Replication/causal ordering.
- Ownership của dữ liệu.
- Quy tắc merge và idempotency.
- Giới hạn stale data.

Không thể chỉ đặt một monolith trên server trung tâm để đáp ứng điều kiện **phải hoạt động khi mất đường truyền**.

### 31.2. Data sovereignty

Dữ liệu một nhóm người dùng bắt buộc lưu ở một khu vực, nhóm khác ở khu vực khác. Một DB trung tâm duy nhất không đáp ứng nếu chính sách thật sự yêu cầu phân vùng theo nơi lưu/điều khiển.

Tuy vậy có thể dùng **cùng một monolith codebase** được triển khai riêng theo vùng và quản lý dữ liệu vùng, thay vì phải chia mỗi chức năng thành microservice.

### 31.3. Quản lý thiết bị/edge computing

Một thiết bị cần xử lý cảm biến trong vài mili-giây, ngay khi mất kết nối cloud. Một phần tính toán phải ở **edge node**, còn cloud tập hợp/kết nối; đây là hệ phân tán do **data locality và tính độc lập khi offline**.

### 31.4. Nhu cầu riêng về quyền và sandbox

Ứng dụng nhận code người dùng để chạy kiểm thử. Tác vụ này không nên chạy trong cùng process và cùng quyền với API giữ mật khẩu và dữ liệu điểm.

Cần sandbox/process isolation với chính sách tài nguyên và mạng phù hợp. Nhưng nó có thể là **một worker riêng** chứ không phải toàn bộ domain thành microservices.

### 31.5. Yêu cầu chống mất một vùng

Nếu hệ phải chịu outage cả một region mà vẫn ghi dữ liệu với mục tiêu cụ thể, cần thiết kế **multi-region replication, quorum/failover hoặc mô hình chấp nhận ghi offline**. Đây là vấn đề khó, không thể giải quyết bằng một máy lớn.

### 31.6. Dữ liệu lớn hơn nhiều so với một node

Nếu workload yêu cầu xử lý hàng PB dữ liệu hoặc throughput vượt một host hợp lý, hệ lưu trữ/tính toán có thể phải **phân vùng và phối hợp nhiều node** ngay từ đầu. Tuy vậy phần business API phía trước vẫn có thể được tổ chức như monolith nhỏ.

### 31.7. Phân tán đúng lớp

Khi yêu cầu buộc phân tán, hãy hỏi **lớp nào phải phân tán**:

- Storage?
- Compute?
- Deployment?
- Trust boundary?
- Geographic locations?
- Ownership/team?

Đôi khi chỉ **một** trong các lớp ấy cần thay đổi.

## 32. Bảng quyết định kiến trúc và phương pháp chấm điểm

Để tránh tranh luận cảm tính, có thể lập một bảng **những bằng chứng ủng hộ từng hướng**.

### 32.1. Bảng tiêu chí

| Tiêu chí | Thường ủng hộ giữ một khối | Thường ủng hộ tách đúng thành phần |
| --- | --- | --- |
| Tải/CPU/RAM | Còn headroom rõ | Đã bão hòa sau tối ưu |
| Dữ liệu | Fits trong DB/node với RPO/RTO | Cần phân vùng/storage độc lập |
| Consistency | Nhiều invariant cần atomic transaction | Boundary có thể độc lập |
| Quy mô team | Một nhóm cùng release | Nhiều đội ownership ổn định |
| Availability | Được phép downtime phục hồi | Phải chịu node/region failure |
| Latency | RPC có thể chi phối | Compute gần dữ liệu/người dùng giảm latency |
| Security | Cùng trust domain có kiểm soát | Bắt buộc sandbox/permission isolation |
| Workload | Các tài nguyên tương tự nhau | GPU/batch/search có profile riêng |
| Operations | Năng lực vận hành hạn chế | Có công cụ/quy trình trực đầy đủ |
| Cost | Thêm service tăng TCO | Targeted scaling giảm TCO đo được |

### 32.2. Có nên cộng điểm?

Có thể định nghĩa điểm **hỗ trợ thảo luận**, ví dụ mỗi tiêu chí:

~~~text
0 = không có áp lực tách
1 = có dấu hiệu nhưng chưa kiểm chứng
2 = có bằng chứng đo được
3 = có yêu cầu bắt buộc
~~~

Sau đó ghi **bằng chứng, nguồn dữ liệu, người chịu trách nhiệm và kỳ đo**. Không nên cộng tất cả thành một con số rồi mặc định:

> “Tổng 12 điểm nên dùng microservices”.

Vì một yêu cầu pháp lý bắt buộc có thể quan trọng hơn mười tiêu chí hiệu năng không liên quan. **Decision matrix là công cụ đặt câu hỏi, không phải thuật toán ra quyết định tuyệt đối**.

### 32.3. Template Architecture Decision Record (ADR)

~~~text
Title: Keep core learning platform as modular monolith
Status: Proposed / Accepted / Superseded
Context:
  - measured peak load
  - team/ownership
  - consistency requirements
  - availability/DR objectives

Decision:
  - one deployable core
  - module APIs
  - transactional database
  - durable grading worker

Alternatives:
  - multiple domain services
  - multiple monolith replicas
  - managed queue/search service

Consequences:
  - simpler transactions
  - one release artifact for core
  - common failure domain until HA replicas

Revisit when:
  - p95/p99 or error budget violates SLO
  - compute/storage hits limit
  - independent team deployments become bottleneck
  - data locality/security boundary changes
~~~

Các ngưỡng cần điền bằng **số đo và yêu cầu thực**, không copy ví dụ như thông số production.

### 32.4. Điểm dừng và điều kiện đảo quyết định

Một ADR tốt ghi:

- Điều gì chứng minh kiến trúc đang không đáp ứng?
- Cách kiểm chứng phương án mới?
- Điều kiện rollback?
- Dữ liệu nào cần migrate và reconcile?
- Ai vận hành sau khi chuyển?

Chính điều kiện **xem xét lại** giúp quyết định ban đầu không biến thành nợ kỹ thuật không thể thay đổi.

## 33. Một quy trình kiểm chứng kiến trúc bằng thí nghiệm

Kiến trúc không chỉ được quyết định bằng sơ đồ. Cần **benchmark, load test, fault test và phản hồi vận hành** để biết lựa chọn có đạt điều kiện đề ra hay không.

### 33.1. Bắt đầu bằng một workload đại diện

Một workload có thể gồm:

~~~text
GET /lessons/{id}          70%
GET /progress/{learner}    15%
POST /submissions          10%
POST /enrollments           5%
~~~

Tỷ lệ minh họa; dữ liệu thật phải lấy từ **quan sát/đặc tả có thẩm quyền**. Chạy 100% GET mà không có writes sẽ che đi lock contention và transaction bottlenecks.

### 33.2. Xác định baseline

Ghi:

- Số request/s hoàn tất.
- p50/p95/p99 latency.
- HTTP errors, timeouts và retry counts.
- CPU/RAM/disk IOPS/DB locks.
- Queue size/age.
- DB connection pool utilization.
- Chi phí hạ tầng.

**Không đổi kiến trúc trước khi có baseline** nếu mục tiêu là chứng minh cải thiện hiệu năng/chi phí.

### 33.3. Warm-up và cache

Một benchmark chạy lần đầu có thể khác sau khi:

- JIT warm-up.
- Connection pool đầy đủ.
- OS page cache đã nóng.
- DB buffer cache đã nạp.
- Autoscaler đã phản ứng.

Cần nêu rõ **cold/warm conditions** và không chỉ chọn kết quả tốt nhất.

### 33.4. Open-loop và closed-loop load

Một load generator kiểu **closed-loop** chờ response rồi mới gửi tiếp. Khi server chậm, tốc độ phát request tự giảm, có thể che hiện tượng queue khi người dùng thật tiếp tục gửi theo lịch.

Một bài thử **open-loop** đặt arrival rate độc lập hơn với thời gian response và có thể bộc lộ khả năng overload. Cả hai có giá trị tùy mục tiêu; cần biết bài test của mình thuộc kiểu nào.

### 33.5. Thử đỉnh, không chỉ trung bình

~~~text
0-5 min:    100 req/s
5-8 min:    500 req/s
8-15 min:   150 req/s
~~~

Quan sát hệ có **hồi phục sau spike** không, hay queue backlog tiếp tục tăng dù traffic đã giảm.

### 33.6. Mô phỏng sự cố

Các ca fault test:

1. Kill web process.
2. Kill một replica trong cụm.
3. Làm DB chậm hoặc mất kết nối.
4. Làm job worker crash sau commit trước ack.
5. Drop response của RPC sau khi remote side effect đã xảy ra.
6. Giới hạn network bandwidth/đặt RTT cao.
7. Đưa một dependency vào trạng thái overload.
8. Thử phục hồi host từ backup trong môi trường cô lập.

Mục tiêu là kiểm tra **bất biến, error budget, recovery time và khả năng quan sát**, không chỉ “ứng dụng còn chạy”.

### 33.7. Nếu so sánh monolith và hai services

Đặt cùng:

- Hardware/cost baseline hoặc giải thích chênh lệch.
- Request distribution.
- Dataset.
- Chính sách cache.
- Mức bền vững và consistency.
- Thời gian warm-up.
- Error budget.

Nếu phương án microservices dùng RAM/CPU gấp ba còn monolith dùng một VM nhỏ, không thể chỉ so request/s mà không tính **chi phí và mức tài nguyên**.

### 33.8. Kiểm thử correctness song song với performance

Giả sử tăng số worker làm throughput từ 500 lên 1.000 req/s, nhưng **đăng ký vượt sức chứa** do race. Đây không phải cải thiện hợp lệ.

Những bất biến phải kiểm:

~~~text
enrolled_count <= course.capacity
one final submission per attempt version
payment effect idempotent per operation ID
no unauthorized cross-tenant data access
durable job not silently lost
~~~

### 33.9. Kiểm thử rollback

Nếu tách Grading, thử:

- Trả traffic về đường cũ.
- Không làm mất/nhân đôi job ở queue.
- Reconcile state.
- Không phá schema dùng chung.

Một phương án không có **đường quay về an toàn** phải được đánh giá rủi ro cao hơn.

### 33.10. Kết luận từ thí nghiệm

Kết quả nên viết:

~~~text
Baseline:
  p95 = 450 ms @ 300 req/s
  error rate = 2.0%

After DB index + cache tuning:
  p95 = 180 ms @ 300 req/s
  error rate = 0.1%

Decision:
  Keep modular monolith.
  Reassess when forecast traffic or SLO changes.
~~~

Tất cả số liệu chỉ minh họa cách **ghi quyết định dựa trên số đo**. Nếu tối ưu cục bộ đã đạt yêu cầu, phân tán để “chữa performance” không còn bằng chứng cấp thiết.

## 34. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Một máy có phải một process?

**Đề:** Một VM chạy hai web workers, một job worker và một DB process. Đây là “một process” hay “một máy”?

**Hướng dẫn giải:** **Một máy** nhưng **nhiều process**. Chúng chia sẻ failure domain ở cấp host, không chia sẻ RAM tùy ý như các thread cùng process.

### Bài 2 — Monolith có được chạy nhiều node?

**Đề:** Hai replica cùng chạy một ứng dụng và cùng truy cập DB. Codebase vẫn có thể là monolith không?

**Hướng dẫn giải:** Có. **Đơn vị logic/release** có thể là một monolith dù được nhân bản trên nhiều máy. Tuy nhiên triển khai đã có các yếu tố phân tán.

### Bài 3 — Modular monolith khác ball of mud

**Đề:** Hai hệ đều một deployable. Hệ A có module APIs và ownership; hệ B mọi module ghi mọi bảng. Hệ nào dễ bảo trì hơn theo giả thiết?

**Hướng dẫn giải:** A có boundaries rõ, giảm coupling và tạo lựa chọn tách sau này. Một deployable tự nó **không bảo đảm code tốt**.

### Bài 4 — Một ứng dụng dùng remote DB

**Đề:** API một process nhưng truy vấn DB managed ở máy khác. Có những lỗi phân tán nào?

**Hướng dẫn giải:** Network timeout, connection loss, DB failover, unknown commit outcome, retry và latency vẫn tồn tại. Monolith không có nghĩa hoàn toàn không dùng mạng.

### Bài 5 — Số chức năng và số service

**Đề:** Sản phẩm có tám menu. Có thể kết luận phải có tám services không?

**Hướng dẫn giải:** Không. Số menu không xác định bounded contexts, workload, team ownership hoặc transaction boundary.

### Bài 6 — Người dùng và tải

**Đề:** Một hệ có một triệu tài khoản nhưng chỉ 40 req/s lúc đỉnh. Một hệ khác có 10.000 tài khoản nhưng 700 req/s lúc đỉnh. Số tài khoản nào là tiêu chí tốt hơn để size hệ?

**Hướng dẫn giải:** Cần đo **request rate, workload mix, CPU/IO demand, concurrency và SLO**; registered users đơn độc không đủ.

### Bài 7 — Đỉnh tải

**Đề:** Trung bình 20 req/s, nhưng lúc nộp bài 500 req/s. Thiết kế theo 20 req/s có rủi ro gì?

**Hướng dẫn giải:** Queue/CPU/DB có thể bão hòa ở đỉnh, gây timeout. Cần peak test, headroom và có thể queue/backpressure.

### Bài 8 — Tính latency RPC

**Đề:** Một workflow thêm ba RPC tuần tự, mỗi RPC thêm 2 ms network và 5 ms service time. Tổng phần này theo phép cộng giản lược?

**Hướng dẫn giải:** \(3(2+5)=21\) ms, chưa kể queueing và đuôi độ trễ.

### Bài 9 — RPC song song

**Đề:** Ba RPC độc lập có thời gian 20, 35, 15 ms. Không tính coordination, tổng tối thiểu khi gọi song song là bao nhiêu?

**Hướng dẫn giải:** Bị chi phối bởi thời gian lâu nhất, khoảng **35 ms**. Không được áp dụng nếu các RPC có phụ thuộc dữ liệu.

### Bài 10 — N+1 calls

**Đề:** Một trang liệt kê 500 học viên và gọi progress service một lần cho mỗi người. Rủi ro và một giải pháp?

**Hướng dẫn giải:** Tạo **500 network calls**, tăng latency và tải. Có thể batch query/API, projection hoặc query tổng hợp phù hợp.

### Bài 11 — M/M/1

**Đề:** Theo mô hình M/M/1, \(\mu=100\) req/s, \(\lambda=80\) req/s. Tính \(\rho\) và \(W\).

**Hướng dẫn giải:** \(\rho=80/100=0.8\). \(W=1/(100-80)=0.05\) s = **50 ms**. Kết quả chỉ áp dụng trong giả thiết M/M/1 ổn định.

### Bài 12 — Gần bão hòa

**Đề:** Vẫn M/M/1, tăng \(\lambda\) từ 80 lên 95 req/s. Thời gian trung bình biến đổi?

**Hướng dẫn giải:** Từ 50 ms lên \(1/(100-95)=200\) ms. Tăng tải 18.75% trong ví dụ làm latency tăng 4 lần, thể hiện tác động queueing.

### Bài 13 — Little's law

**Đề:** Throughput ổn định 60 req/s, thời gian trong hệ trung bình 0.25 s. Số request trung bình trong hệ?

**Hướng dẫn giải:** \(L=\lambda W=60\cdot0.25=15\). Không kết luận mỗi thời điểm luôn có đúng 15 requests.

### Bài 14 — Amdahl

**Đề:** 25% workload tuần tự, 75% song song được trên 4 lõi. Theo Amdahl speedup tối đa theo mô hình?

**Hướng dẫn giải:** \(S=1/(0.25+0.75/4)=1/0.4375\approx2.29\).

### Bài 15 — Amdahl ở vô hạn lõi

**Đề:** Nếu phần tuần tự \(s=0.1\), speedup giới hạn khi số lõi rất lớn theo mô hình?

**Hướng dẫn giải:** \(1/s=10\). Thêm service/node không tự xóa phần việc không thể song song.

### Bài 16 — Bottleneck DB

**Đề:** API app CPU 25% nhưng DB CPU 95%, slow queries cao. Có nên đầu tiên nhân app từ 2 lên 20 replicas?

**Hướng dẫn giải:** Cần xử lý **DB bottleneck** (query plan/index/lock/pool/partition). Nhân app có thể tăng concurrent queries và làm DB chậm hơn.

### Bài 17 — Transaction

**Đề:** Tạo submission, cập nhật attempt và ghi receipt phải atomic. Một DB transaction hỗ trợ điều gì so với ba independent DB?

**Hướng dẫn giải:** Có thể commit/rollback cùng ranh giới ở một DB. Ba DB riêng cần protocol/distributed workflow và xử lý partial commit.

### Bài 18 — Monolith không tự atomic

**Đề:** Một hàm gọi payment provider rồi ghi file JSON. Vì sao ở cùng process vẫn có thể dở dang?

**Hướng dẫn giải:** Hai side effects không tự nằm trong cùng transaction. Crash/timeout có thể tạo payment thành công nhưng file chưa ghi.

### Bài 19 — Timeout và unknown outcome

**Đề:** Service A gọi B tạo đơn hàng, B commit nhưng response mất. A thấy timeout. Có thể khẳng định chưa tạo đơn không?

**Hướng dẫn giải:** Không. A ở trạng thái **UNKNOWN**; cần operation ID, idempotency và query/reconciliation.

### Bài 20 — Retry nhân tầng

**Đề:** Ba tầng gọi lồng nhau, mỗi tầng tối đa ba attempts. Trong kịch bản nhân hoàn toàn, tối đa bao nhiêu lần gọi sâu?

**Hướng dẫn giải:** \(3^3=27\), cho thấy nguy cơ retry amplification.

### Bài 21 — CAP

**Đề:** Phát biểu “CAP nói microservices phải chọn hai trong C, A, P bất kể có partition hay không” đúng không?

**Hướng dẫn giải:** Không chính xác. CAP nói tới giới hạn **một dạng consistency mạnh và availability trong điều kiện network partition** của hệ lưu trữ phân tán theo mô hình định nghĩa.

### Bài 22 — Linearizability và serializability

**Đề:** Hai tính chất này có đồng nghĩa tuyệt đối?

**Hướng dẫn giải:** Không. Linearizability chú ý thứ tự real-time của thao tác; serializability chú ý lịch transaction tương đương một lịch tuần tự. Strict serializability kết hợp các điều kiện mạnh hơn.

### Bài 23 — Availability budget

**Đề:** Availability 99.9% trong một năm 365 ngày cho phép tối đa khoảng bao nhiêu downtime theo phép tính đơn giản?

**Hướng dẫn giải:** \(0.001\times525600=525.6\) phút, khoảng **8 giờ 45 phút 36 giây**. SLA thực có thể có quy tắc đo khác.

### Bài 24 — Availability các phụ thuộc

**Đề:** Ba dependency nối tiếp, độc lập, mỗi cái sẵn sàng 99.9%. Availability tổng theo mô hình nhân?

**Hướng dẫn giải:** \(0.999^3\approx0.997003=99.7003\%\). Kết quả không áp dụng nguyên xi nếu lỗi tương quan hoặc có fallback.

### Bài 25 — Hai service trên một host

**Đề:** Chạy identity và grading trong hai container trên cùng một VM có chống được sự cố mất VM?

**Hướng dẫn giải:** Không. Hai process/container có thể cô lập một số lỗi, nhưng vẫn chung failure domain của host.

### Bài 26 — HA khác DR

**Đề:** Hệ có backup có thể restore sau 3 giờ nhưng không có replica. Có phải zero-downtime HA không?

**Hướng dẫn giải:** Không. Có **disaster recovery** theo quy trình, nhưng failover không gián đoạn chưa được đảm bảo.

### Bài 27 — Replica và xóa nhầm

**Đề:** Primary xóa nhầm row và replica áp dụng delete. Replica có thay bản backup lịch sử được không?

**Hướng dẫn giải:** Không. Replication có thể nhân lỗi logic; cần backup/PITR hoặc versioned history.

### Bài 28 — TCO

**Đề:** Một phương án có VM rẻ hơn nhưng cần gấp đôi số giờ on-call. Vì sao không kết luận rẻ hơn từ VM bill?

**Hướng dẫn giải:** TCO gồm nhân lực vận hành, incident, phát triển, hạ tầng và migration; phải tính cùng phạm vi.

### Bài 29 — Service-per-table

**Đề:** Một nhóm muốn tạo một service cho mỗi bảng DB. Bất lợi có thể xảy ra?

**Hướng dẫn giải:** Một nghiệp vụ cần nhiều join/transaction bị biến thành RPC fan-out và consistency problem; boundary nên dựa vào **business capability/data ownership**.

### Bài 30 — Triển khai độc lập

**Đề:** Hai services bắt buộc deploy cùng phiên bản và cùng migration mỗi lần. Chúng có thực sự independent deployment không?

**Hướng dẫn giải:** Chưa. Chúng có deployment units khác nhưng **coupling phiên bản** vẫn cao. Cần contract compatibility và ownership.

### Bài 31 — Modular monolith

**Đề:** Progress module import trực tiếp `grading._internal.repository`. Có nên sửa bằng cách thêm HTTP call lập tức?

**Hướng dẫn giải:** Trước hết xác định **public interface** của Grading và dependency rule; RPC chỉ cần khi có lợi ích deploy/scale/isolation được chứng minh.

### Bài 32 — Quyền sở hữu DB

**Đề:** Hai module chung DB. Module A sửa trực tiếp bảng của B. Rủi ro gì?

**Hướng dẫn giải:** Phá invariant/đổi schema ảnh hưởng B. Nên gọi API module B hoặc có quy tắc truy cập được quản lý.

### Bài 33 — Worker GPU

**Đề:** Chỉ grading cần GPU. Có cần biến toàn bộ Courses, Identity và Progress thành microservices?

**Hướng dẫn giải:** Không. Có thể tách **GPU job worker** với queue/bền vững và giữ core modular monolith.

### Bài 34 — Durable job

**Đề:** Server trả 202 rồi chỉ giữ job trong list RAM. Crash làm mất job. Bảo đảm nào thiếu?

**Hướng dẫn giải:** Lời hứa **đã tiếp nhận để xử lý bền vững** không được đáp ứng. Cần durable queue/table/outbox và recovery.

### Bài 35 — Cache

**Đề:** 1.000 req/s, 80% được cache phục vụ trước origin. Tải origin xấp xỉ bao nhiêu theo mô hình?

**Hướng dẫn giải:** \(1000(1-0.8)=200\) req/s, chưa tính refresh và những nhóm request không cache được.

### Bài 36 — Cache điểm số

**Đề:** Có nên cache điểm từng người với một key chung `latest_score`?

**Hướng dẫn giải:** Không. Có thể lộ dữ liệu xuyên người dùng. Cần cache key/policy theo user/tenant, kiểm quyền và freshness.

### Bài 37 — Mở rộng dọc

**Đề:** Nâng VM từ 4 CPU lên 16 CPU có loại bỏ SPOF của host không?

**Hướng dẫn giải:** Không. Vertical scaling tăng năng lực nhưng **host vẫn là một failure domain** nếu chưa thêm redundancy.

### Bài 38 — Nhân bản monolith

**Đề:** Khi chạy ba monolith replicas, vì sao không thể giữ session đăng nhập duy nhất trong RAM của replica A nếu load balancer đưa request sang B?

**Hướng dẫn giải:** B không có session đó. Cần session protocol, shared store hoặc token phù hợp; không giả định local RAM dùng chung.

### Bài 39 — Dữ liệu vượt một node

**Đề:** Dataset vượt khả năng một DB node, nhưng API logic còn đơn giản. Có bắt buộc chia mọi business module thành service không?

**Hướng dẫn giải:** Không. Có thể cần **distributed storage/partitioning** mà application vẫn một deployable.

### Bài 40 — Offline-first

**Đề:** Một trường cần chấm điểm khi mất Internet trong nhiều giờ. Một monolith chỉ ở cloud có đáp ứng không?

**Hướng dẫn giải:** Không nếu không có local capability. Cần logic/data tại điểm offline và **giao thức đồng bộ/merge** sau đó.

### Bài 41 — Phân quyền và sandbox

**Đề:** Hệ cho chạy code tùy ý do học viên nộp. Có nên chạy trong cùng process có DB admin credential?

**Hướng dẫn giải:** Không. Cần sandbox/process isolation, least privilege và giới hạn tài nguyên/mạng. Không nhất thiết mọi domain đều phải thành microservice.

### Bài 42 — Distributed monolith

**Đề:** Hệ có 15 service, mỗi feature phải deploy tất cả và cùng ghi một schema. Nêu vấn đề.

**Hướng dẫn giải:** Hệ mang chi phí phân tán nhưng chưa đạt independent deployment/ownership. Cần giảm shared DB coupling và redesign boundaries.

### Bài 43 — Migration an toàn

**Đề:** Vì sao chuyển data ownership sang service mới bằng dual write không nguyên tử có rủi ro?

**Hướng dẫn giải:** Một write có thể thành công ở DB cũ nhưng thất bại ở DB mới, tạo diverged state. Cần outbox/CDC, reconcile, ownership cutover và rollback plan phù hợp.

### Bài 44 — Shadow traffic

**Đề:** Có nên nhân đôi một request thanh toán thật tới service cũ và mới để so phản hồi?

**Hướng dẫn giải:** Không khi hai đường có thể thu tiền. Chỉ shadow read/pure computation hoặc dùng side-effect-free mode/fake provider theo hợp đồng.

### Bài 45 — Quyết định dựa trên benchmark

**Đề:** Monolith p95 450 ms; sau index+cache p95 180 ms, SLO 250 ms; traffic dự kiến vẫn vừa. Có nhất thiết tách microservices để đạt SLO không?

**Hướng dẫn giải:** Không. Đã có bằng chứng đạt SLO theo phép thử; tiếp tục đo headroom, correctness, peak traffic và reliability.

### Bài 46 — Tính khả dụng không phải mọi thứ

**Đề:** Hai replica ở hai host nhưng dùng một DB node duy nhất. Database hỏng. Điều gì xảy ra?

**Hướng dẫn giải:** Hệ vẫn có **SPOF ở DB**. App redundancy không giải quyết mọi dependency chung.

### Bài 47 — Ngưỡng tách theo người dùng

**Đề:** Quy tắc “đạt 100.000 users thì bắt buộc microservices” có phải định luật khoa học máy tính không?

**Hướng dẫn giải:** Không. Cần đo load, data size, team ownership, latency, consistency, cost và failure requirements thực tế.

### Bài 48 — Một requirement bắt buộc

**Đề:** Cơ quan quản lý yêu cầu dữ liệu hai nhóm lưu tại hai vùng riêng. Benchmark cho thấy một máy vẫn chạy rất nhanh. Có bỏ yêu cầu phân vùng được không?

**Hướng dẫn giải:** Không. **Data sovereignty** là ràng buộc độc lập với performance. Có thể triển khai cùng codebase ở nhiều vùng.

### Bài 49 — ADR

**Đề:** Một ADR chỉ viết “chọn monolith vì đơn giản”, không có tải, RTO/RPO hay điều kiện xem xét lại. Thiếu gì?

**Hướng dẫn giải:** Thiếu context đo được, alternatives, tradeoffs, failure requirements, assumptions và **triggers để đánh giá lại**.

### Bài 50 — Kết luận kiến trúc lai

**Đề:** Core dùng modular monolith, chấm bài trên GPU workers, media qua CDN, DB có replica và backup. Đây là monolith hay distributed system?

**Hướng dẫn giải:** **Cả hai mô tả có thể đúng ở phạm vi khác nhau**: core là modular monolith, nhưng toàn hệ là distributed vì có nhiều host/dịch vụ. Không nên ép nhãn một chiều.

## 35. Checklist trước khi quyết định giữ hay phân tán

~~~text
[ ] Tôi phân biệt code architecture, deployment unit và host topology.
[ ] Tôi không đồng nhất một máy với một process.
[ ] Tôi biết modular monolith có thể chạy trên nhiều replica.
[ ] Tôi không suy số service từ số menu hoặc số bảng.
[ ] Tôi đã nêu business invariants trước khi chọn kiến trúc.
[ ] Tôi có SLO cụ thể với điểm đo và traffic mix.
[ ] Tôi biết average load, peak load và độ lệch theo giờ.
[ ] Tôi đo requests/s, throughput, CPU, RAM, storage và network.
[ ] Tôi biết bottleneck thực thay vì chỉ dự đoán.
[ ] Tôi kiểm tra slow SQL queries, index và DB connection pool.
[ ] Tôi hiểu RPC thêm latency, timeout, retry và version compatibility.
[ ] Tôi kiểm tra N+1 calls và fan-out đồng bộ.
[ ] Tôi xem xét tail latency p95/p99, không chỉ mean.
[ ] Tôi hiểu M/M/1 là mô hình có giả thiết, không phải benchmark.
[ ] Tôi biết Little's law cần hệ ổn định và phạm vi đo thống nhất.
[ ] Tôi hiểu giới hạn phần tuần tự qua Amdahl's law.
[ ] Tôi không tưởng nhân app instances sẽ tăng năng lực DB nóng.
[ ] Tôi đã xét cải thiện cache/CDN/batch trước khi chia domain.
[ ] Tôi có kế hoạch vertical scaling và giới hạn phù hợp.
[ ] Tôi phân biệt worker/thread/async với service chạy trên mạng.
[ ] Tôi biết thêm process không tự chống lỗi mất host.
[ ] Tôi nêu rõ transaction boundary trong DB.
[ ] Tôi biết ở cùng process không tự làm mọi side effect atomic.
[ ] Tôi không tách các dữ liệu cần atomicity khi chưa có giải pháp.
[ ] Tôi hiểu unknown outcome khi request/response qua mạng mất.
[ ] Tôi có idempotency, deadline và reconciliation khi cần retry.
[ ] Tôi không xây một chain nhiều RPC chỉ để thay function calls.
[ ] Tôi phân biệt serializability, linearizability và CAP.
[ ] Tôi biết consistency requirement theo từng nghiệp vụ.
[ ] Tôi phân biệt HA với backup/PITR và disaster recovery.
[ ] Tôi nêu RPO/RTO và failure domain được chấp nhận.
[ ] Tôi không nghĩ nhiều replicas tự loại mọi SPOF.
[ ] Tôi tính availability toàn đường đi và lỗi tương quan.
[ ] Tôi có DR runbook và restore test phù hợp.
[ ] Tôi xem TCO gồm nhân lực, incident và development.
[ ] Tôi đánh giá khả năng on-call, tracing, security và CI/CD.
[ ] Tôi biết team nào sở hữu từng module/dataset.
[ ] Tôi kiểm tra modular boundaries và dependency graph.
[ ] Tôi không để module tùy tiện sửa internal data của module khác.
[ ] Tôi tránh vòng import và shared common module quá lớn.
[ ] Tôi có test unit/module và integration trong cùng deployable.
[ ] Tôi có schema migrations tương thích theo quy trình.
[ ] Tôi biết dữ liệu nào có thể đọc trễ và dữ liệu nào không.
[ ] Tôi đã xét cần sandbox/process isolation cho code không tin cậy.
[ ] Tôi không coi microservices tự đảm bảo zero trust.
[ ] Tôi có thể tách workload GPU/analytics mà giữ core monolith.
[ ] Tôi xác định yêu cầu data residency hoặc offline-first nếu có.
[ ] Tôi chỉ tách khi có tín hiệu được đo hoặc yêu cầu bắt buộc.
[ ] Tôi viết ADR: context, decision, alternatives, consequences.
[ ] Tôi biết điều kiện nào khiến cần xem xét lại ADR.
[ ] Tôi có baseline, thí nghiệm và cách đo trước/sau thay đổi.
[ ] Tôi test correctness và failure recovery, không chỉ throughput.
[ ] Tôi biết migrate dữ liệu cần cutover, reconciliation và rollback.
[ ] Tôi không shadow writes có side effect thật mà thiếu bảo vệ.
[ ] Tôi đã xét liệu tách service có làm TCO/rủi ro tăng vô ích.
[ ] Tôi giữ khả năng đảo quyết định an toàn khi bằng chứng thay đổi.
~~~

## 36. Tổng kết: lựa chọn ít phân tán nhất vẫn đáp ứng yêu cầu

**Một máy** nói về vị trí tài nguyên và failure domain; **monolith** nói về cách đóng gói và phát hành phần mềm; **modular monolith** nói về kỷ luật tổ chức bên trong một deployable. Một ứng dụng có thể có **nhiều mô-đun tốt**, chạy trên **một hoặc nhiều máy**, mà chưa cần tạo nhiều domain services. Ngược lại, một ứng dụng trông đơn giản vẫn có thể là hệ phân tán vì gọi database, object storage hoặc nhà cung cấp ngoài qua mạng.

Khi dữ liệu vừa phải, SLO đạt với headroom, nhóm phát triển nhỏ, nghiệp vụ cần transaction liên bảng và ranh giới domain còn thay đổi, **giữ modular monolith hoặc một deployment đơn máy có thể là quyết định kỹ thuật đúng**. Nó giảm RPC, version skew, số điểm partial failure và chi phí vận hành. Nhưng “đơn giản” chỉ có giá trị nếu vẫn có **backup, bảo mật, transaction, giám sát, kiểm thử và quy trình phục hồi**. Một khối mã không có module boundary không phải giải pháp lâu dài chỉ vì nó chạy trên một máy.

Khi workload vượt tài nguyên một node, cần chịu host/region failure, xử lý offline đa địa điểm, cô lập trust boundary hoặc cho phép các nhóm phát hành độc lập, **phân tán đúng ranh giới có lý do** trở thành cần thiết. Tách có thể diễn ra tại **compute pool, storage, replica, khu vực dữ liệu hoặc business capability**, không nhất thiết tách toàn bộ sản phẩm thành hàng chục microservices.

Quy trình bền vững là **đặc tả → đo đạc → tối ưu trong phạm vi hiện có → mở rộng có mục tiêu → thử sự cố → kiểm chứng lợi ích → điều chỉnh**. Quyết định kiến trúc tốt không phải nhãn “monolith” hay “microservices”; đó là **một tập giả thiết được kiểm chứng và một lộ trình cho phép hệ thống đáp ứng tính đúng, hiệu năng, chi phí và khả năng phục hồi khi yêu cầu thay đổi**.
