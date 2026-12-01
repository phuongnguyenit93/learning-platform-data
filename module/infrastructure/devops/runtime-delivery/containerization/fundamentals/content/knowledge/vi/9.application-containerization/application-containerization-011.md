# Thiết kế điểm kiểm tra sức khỏe có chi phí và phụ thuộc phù hợp

Trong chương **Chuẩn bị ứng dụng để chạy đúng trong container**, health check giúp xác định tiến trình trong container có đang hoạt động theo cách mong đợi hay không. Một điểm kiểm tra tốt phải trả lời đúng câu hỏi vận hành, chạy đủ nhanh, có giới hạn thời gian rõ ràng và chỉ phụ thuộc vào những thành phần cần thiết cho trạng thái mà nó đo lường.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, ứng dụng cần được đóng gói và vận hành ổn định cùng các container phụ thuộc như database, cache, queue hoặc dịch vụ bên ngoài. Health check giúp Docker và nền tảng điều phối quan sát ứng dụng, nhưng chính cách thiết kế endpoint quyết định độ tin cậy của tín hiệu. Nếu kiểm tra quá sâu, quá thường xuyên hoặc gọi dây chuyền nhiều dependency, chính health check có thể tạo tải, làm tăng độ trễ và khiến sự cố lan rộng.

## 1. Health check dùng để trả lời câu hỏi nào?

Health check là một phép kiểm tra tự động được thực hiện theo chu kỳ để xác định trạng thái của ứng dụng hoặc container. Kết quả thường được phân loại thành khỏe, chưa sẵn sàng hoặc không khỏe, tùy nền tảng.

Một kiểm tra có ý nghĩa cần gắn với một hành động vận hành cụ thể:

- Có tiếp tục gửi request tới instance này không?
- Tiến trình có còn khả năng hoạt động và xử lý công việc không?
- Ứng dụng đã hoàn tất khởi động chưa?
- Một dependency bắt buộc có đang làm ứng dụng không thể phục vụ không?
- Có cần cảnh báo hoặc thay thế instance không?

Không nên tạo endpoint chỉ trả về HTTP 200 mà không xác minh điều gì. Ngược lại, cũng không nên biến mỗi lần kiểm tra thành một bài kiểm thử tích hợp toàn hệ thống. Phạm vi kiểm tra phải phù hợp với quyết định mà hệ thống sẽ đưa ra khi nhận kết quả.

### 1.1. Phân biệt trạng thái tiến trình và trạng thái ứng dụng

Một container có thể đang ở trạng thái running nhưng ứng dụng bên trong đã treo, không nhận request hoặc mất kết nối tới dependency. Ngược lại, một tác vụ batch có thể hoàn thành bình thường và thoát mã 0; container ở trạng thái exited là kết quả đúng với loại workload đó.

Do đó, cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Process running | Tiến trình chính vẫn tồn tại |
| Container running | Runtime đang duy trì container và tiến trình chính chưa kết thúc |
| Healthy | Phép health check đã thành công theo quy tắc cấu hình |
| Unhealthy | Phép health check thất bại đủ số lần liên tiếp |
| Ready | Ứng dụng có thể nhận công việc hoặc lưu lượng theo tiêu chí đã định |
| Startup complete | Ứng dụng đã hoàn tất giai đoạn khởi động cần thiết |

Docker health status không thay thế trạng thái tiến trình. Một container có thể running nhưng unhealthy. Một ứng dụng có thể hoàn thành startup nhưng sau đó mất khả năng phục vụ. Các nền tảng điều phối có thể cung cấp thêm readiness và liveness probe để phân biệt các mục tiêu này.

Trong Docker Engine, health check thất bại chỉ cập nhật trạng thái container thành unhealthy và ghi lại kết quả kiểm tra. Trạng thái này tự nó không làm Docker restart container. Restart policy xử lý trường hợp tiến trình chính kết thúc; nền tảng điều phối có thể có quy tắc riêng để phản ứng với trạng thái health.

## 2. Phân biệt startup, liveness và readiness

Ba loại kiểm tra thường được dùng trong thiết kế ứng dụng container là startup, liveness và readiness. Chúng có mục tiêu khác nhau nên không nên dùng một phép kiểm tra sâu duy nhất cho tất cả.

### 2.1. Startup check

Startup check trả lời câu hỏi: ứng dụng đã khởi động đủ để bắt đầu được giám sát theo các tiêu chí thông thường chưa?

Ứng dụng có thể cần thời gian để:

- Đọc cấu hình và nạp certificate.
- Khởi tạo framework hoặc runtime.
- Tải model, schema hoặc dữ liệu cần thiết.
- Mở connection pool.
- Thực hiện bước khởi tạo nội bộ.
- Khôi phục trạng thái sau khi restart.

Trong giai đoạn này, một liveness check thông thường có thể thất bại dù ứng dụng vẫn đang khởi động đúng tiến độ. Startup probe cho phép dành khoảng thời gian riêng để ứng dụng hoàn thành startup trước khi các probe khác được áp dụng.

### 2.2. Liveness check

Liveness check trả lời câu hỏi: tiến trình có còn hoạt động và có khả năng tiếp tục tiến triển không?

Một liveness check phù hợp thường kiểm tra trạng thái nội bộ, chẳng hạn:

- Event loop hoặc main worker vẫn xử lý được công việc.
- Một thành phần cốt lõi của ứng dụng không bị deadlock.
- HTTP server nội bộ vẫn phản hồi.
- Tiến trình không rơi vào trạng thái lỗi không thể tự phục hồi.

Liveness thường nên độc lập với database, cache, queue và dịch vụ bên ngoài. Nếu database tạm thời mất kết nối, ứng dụng có thể vẫn hoạt động và tự kết nối lại. Nếu liveness phụ thuộc trực tiếp vào database, mọi instance có thể bị restart cùng lúc trong khi nguyên nhân thật nằm ở database.

### 2.3. Readiness check

Readiness check trả lời câu hỏi: instance có thể nhận request hoặc công việc mới ngay lúc này không?

Readiness có thể kiểm tra một số dependency bắt buộc đối với chức năng phục vụ chính. Ví dụ, API cần database để đọc và ghi dữ liệu có thể không sẵn sàng nếu connection pool không thể lấy kết nối hoặc database không đáp ứng trong thời hạn ngắn.

Tuy nhiên, không phải dependency nào cũng phải làm toàn bộ ứng dụng chuyển sang not ready. Nếu dịch vụ gửi email tạm ngừng nhưng API vẫn nhận và lưu yêu cầu vào queue, ứng dụng có thể tiếp tục phục vụ. Khi đó, chức năng email bị degraded nhưng instance vẫn ready cho luồng nghiệp vụ chính.

### 2.4. Bảng chọn phạm vi

| Loại kiểm tra | Câu hỏi | Phụ thuộc phù hợp | Hành động khi thất bại |
|---|---|---|---|
| Startup | Ứng dụng đã khởi động xong chưa? | Thành phần nội bộ cần cho startup | Tiếp tục chờ; hết thời hạn thì xử lý startup failure |
| Liveness | Tiến trình còn có thể hoạt động không? | Trạng thái nội bộ, ít phụ thuộc | Có thể restart instance nếu lỗi kéo dài |
| Readiness | Có thể nhận traffic hoặc job mới không? | Dependency bắt buộc cho chức năng cần phục vụ | Tạm ngừng gửi traffic/job tới instance |
| Dependency monitoring | Thành phần phụ thuộc có hoạt động không? | Chính dependency đó và telemetry của nó | Cảnh báo, điều chỉnh năng lực hoặc xử lý dependency |

Dockerfile có chỉ thị HEALTHCHECK để gắn một health status cho container. Docker HEALTHCHECK không tự cung cấp ba trạng thái startup, liveness và readiness độc lập như Kubernetes. Nếu cần phân biệt, ứng dụng có thể cung cấp các endpoint riêng và nền tảng điều phối cấu hình từng probe tương ứng.

## 3. Thiết kế endpoint kiểm tra đơn giản và có ý nghĩa

Một endpoint health check nên phản hồi nhanh, có cấu trúc ổn định và không thực hiện công việc nặng. Endpoint thường được gọi tự động theo chu kỳ, vì vậy chi phí nhỏ trên một lần gọi vẫn có thể trở thành tải đáng kể khi nhân lên theo số instance và tần suất.

Ví dụ API có các endpoint:

~~~text
GET /health/live
GET /health/ready
GET /health/startup
~~~

Một phản hồi liveness tối giản có thể là:

~~~json
{
  "status": "UP"
}
~~~

Readiness có thể cung cấp trạng thái tổng quát cùng trạng thái dependency cần thiết:

~~~json
{
  "status": "UP",
  "checks": {
    "database": "UP",
    "messageBroker": "UP"
  }
}
~~~

Không nhất thiết phải công khai chi tiết này cho người dùng Internet. Endpoint có thể chỉ được truy cập từ mạng nội bộ hoặc qua loopback trong container. Tránh đưa connection string, hostname nhạy cảm, token, truy vấn SQL, stack trace hoặc dữ liệu cá nhân vào response.

### 3.1. Health check không phải endpoint nghiệp vụ

Không dùng endpoint health check để:

- Tạo hoặc cập nhật dữ liệu.
- Chạy migration.
- Xóa cache hoặc khởi tạo lại dữ liệu.
- Gửi email, message hoặc webhook.
- Tải một file lớn.
- Chạy truy vấn báo cáo hoặc truy vấn toàn bảng.
- Kích hoạt tác vụ khôi phục kéo dài.

Health check nên quan sát trạng thái hiện tại. Nếu mỗi lần gọi tạo ra thay đổi nghiệp vụ, một hệ thống giám sát có thể vô tình tạo hàng nghìn tác động lặp lại.

### 3.2. Trả trạng thái đúng với quyết định vận hành

Nếu endpoint /health/ready trả 503 khi database không truy cập được, nền tảng có thể ngừng gửi traffic tới instance. Đây là hành vi hợp lý nếu API thực sự không thể xử lý chức năng chính khi database mất kết nối.

Nếu một dependency chỉ hỗ trợ chức năng phụ, trả 503 cho toàn ứng dụng có thể làm giảm năng lực phục vụ không cần thiết. Cần quyết định theo hợp đồng chức năng: phần nào bắt buộc để nhận công việc mới, phần nào có thể degrade, retry hoặc xử lý bất đồng bộ.

## 4. Đánh giá chi phí của một lần kiểm tra

Chi phí health check không chỉ là thời gian xử lý endpoint. Nó còn bao gồm CPU, memory allocation, kết nối mạng, số lần truy vấn dependency, log, TLS handshake và tác động tới connection pool.

Một phép tính đơn giản giúp ước lượng tải:

\[
\text{Số lần gọi mỗi giây} \approx \frac{N}{I}
\]

Trong đó:

- \(N\) là số instance được kiểm tra.
- \(I\) là khoảng thời gian giữa hai lần kiểm tra, tính bằng giây.

Nếu mỗi lần kiểm tra gọi \(F\) dependency, tổng số lần gọi dependency mỗi giây xấp xỉ:

\[
\text{Dependency calls/s} \approx \frac{N \times F}{I}
\]

Ví dụ có 100 instance, mỗi instance được kiểm tra mỗi 10 giây và mỗi lần gọi kiểm tra 4 dependency:

\[
\frac{100 \times 4}{10} = 40
\]

Hệ thống tạo khoảng 40 lần gọi dependency mỗi giây chỉ để phục vụ health check. Nếu có nhiều cluster, nhiều probe hoặc nhiều hệ thống giám sát cùng kiểm tra, tải thực tế còn cao hơn.

### 4.1. Chi phí nhỏ có thể trở thành tải lớn

Một truy vấn kiểm tra database mất 20 ms có vẻ rẻ khi chỉ chạy một lần. Nhưng nếu 500 instance cùng thực hiện 4 truy vấn mỗi 5 giây, database nhận khoảng 400 truy vấn health check mỗi giây. Tải này có thể chiếm connection, CPU và năng lực xử lý vốn dành cho request nghiệp vụ.

Cần đánh giá:

- Số instance ở mức tải đỉnh, không chỉ môi trường development.
- Số dependency được gọi trong một lần probe.
- Thời gian phản hồi trung bình và ở percentile cao.
- Số kết nối mới được tạo.
- Chi phí TLS, DNS và connection establishment.
- Tần suất probe và số hệ thống cùng probe.
- Log và metric phát sinh.
- Hành vi khi dependency chậm hoặc mất kết nối.

### 4.2. Giữ health check có giới hạn thời gian

Mỗi lần kiểm tra cần có timeout. Không để health endpoint chờ vô hạn một database hoặc HTTP service.

Timeout nên ngắn hơn ngân sách thời gian mà hệ thống dành cho probe, và đủ nhỏ để phát hiện tình trạng treo. Nếu timeout quá dài, probe có thể chồng lấn hoặc chiếm tài nguyên của ứng dụng trong lúc hệ thống đang quá tải.

Cũng cần tránh retry nhiều lần bên trong một lần health check. Nếu endpoint tự retry 5 lần, còn nền tảng cũng retry probe 3 lần, một sự cố có thể tạo ra nhiều request lặp lại và kéo dài thời gian phát hiện. Nên thực hiện một lần kiểm tra có giới hạn, còn số lần thất bại liên tiếp được quản lý bởi cấu hình probe.

### 4.3. Tránh tạo connection mới ở mỗi lần probe

Nếu ứng dụng có connection pool, readiness check có thể sử dụng trạng thái pool hoặc lấy một kết nối có timeout ngắn. Tạo kết nối TCP/TLS mới tới database trong mỗi lần probe có thể làm tăng số connection churn và tải xác thực.

Tuy nhiên, chỉ kiểm tra biến boolean “pool đã được khởi tạo” cũng chưa đủ nếu pool đã cạn hoặc toàn bộ kết nối không thể sử dụng. Hãy chọn phép kiểm tra nhỏ nhất vẫn phản ánh đúng khả năng phục vụ.

## 5. Chọn dependency nào cần kiểm tra?

Một ứng dụng thường có nhiều dependency:

- Database chính.
- Cache.
- Message broker.
- Object storage.
- Dịch vụ xác thực.
- API của đối tác.
- Dịch vụ gửi email hoặc thông báo.
- Hệ thống tìm kiếm hoặc phân tích.

Không nên gọi tất cả dependency trong mọi health check. Trước hết, phân loại theo mức độ bắt buộc đối với chức năng chính.

### 5.1. Dependency bắt buộc

Một dependency là bắt buộc nếu ứng dụng không thể nhận hoặc hoàn thành loại công việc chính khi dependency đó không hoạt động.

Ví dụ, một API chỉ có thể phục vụ request đọc dữ liệu khi database chính có thể truy cập. Readiness có thể kiểm tra khả năng lấy kết nối và thực hiện một thao tác nhẹ như SELECT 1, với timeout ngắn.

Dù vậy, không nhất thiết phải chạy truy vấn nghiệp vụ phức tạp. Một phép kiểm tra kết nối đơn giản thường đủ để xác nhận đường kết nối và khả năng thực thi cơ bản.

### 5.2. Dependency tùy chọn hoặc có thể degrade

Một dependency tùy chọn không nên làm toàn ứng dụng mất readiness nếu ứng dụng có thể tiếp tục phục vụ phần chức năng chính.

Ví dụ:

- Email provider mất kết nối nhưng yêu cầu gửi email vẫn được lưu vào queue.
- Cache mất kết nối nhưng ứng dụng có thể truy vấn database với hiệu năng thấp hơn.
- Dịch vụ gợi ý không hoạt động nhưng trang sản phẩm vẫn có thể hiển thị.
- Dịch vụ phân tích tạm dừng nhưng giao dịch chính vẫn hoàn thành.

Trạng thái degraded nên được thể hiện qua metric, log hoặc một endpoint quan sát riêng. Readiness cần phản ánh khả năng phục vụ theo hợp đồng của ứng dụng.

### 5.3. Dependency bên ngoài có thể gây hiệu ứng dây chuyền

Giả sử mỗi instance API gọi dịch vụ xác thực bên ngoài trong readiness check. Khi dịch vụ xác thực chậm, mọi instance có thể đồng loạt chuyển sang not ready. Load balancer dồn traffic sang ít instance còn lại, khiến chúng quá tải và cũng thất bại readiness.

Một dependency bên ngoài không ổn định có thể làm toàn hệ thống mất khả năng phục vụ nếu bị đưa trực tiếp vào quyết định readiness hoặc liveness của mọi instance.

Các biện pháp phù hợp:

- Không kiểm tra dependency bên ngoài trong liveness.
- Chỉ đưa dependency vào readiness nếu chức năng chính thực sự không thể hoạt động khi dependency đó mất.
- Dùng timeout ngắn và giới hạn số lần gọi.
- Có circuit breaker hoặc cơ chế degrade ở luồng nghiệp vụ.
- Theo dõi dependency tập trung qua metric và synthetic monitoring.
- Tránh để tất cả instance đồng thời tạo tải kiểm tra lớn lên dependency.

### 5.4. Phụ thuộc theo chức năng

Một hệ thống có thể phục vụ nhiều loại request với dependency khác nhau. Nếu một dependency chỉ cần cho một nhóm endpoint, một readiness toàn cục quá nghiêm ngặt có thể loại instance khỏi mọi loại traffic.

Trong trường hợp phù hợp, có thể tách dịch vụ hoặc nhóm workload theo chức năng, hoặc để ứng dụng tiếp tục ready nhưng trả lỗi có kiểm soát cho riêng chức năng phụ thuộc. Thiết kế phải dựa trên khả năng thực tế của ứng dụng, không nên chia nhỏ endpoint health chỉ để tạo thêm trạng thái.

## 6. Tránh health check tạo tải dây chuyền

Health check có thể tạo ra một vòng lặp khuếch đại sự cố nếu nhiều instance cùng gọi dependency và thất bại đồng thời.

Một kịch bản:

1. Database bắt đầu phản hồi chậm.
2. Mỗi API instance chạy readiness check và chờ database.
3. Các request health check chiếm connection pool.
4. Request nghiệp vụ phải chờ lâu hơn.
5. Probe timeout, instance chuyển sang not ready.
6. Traffic dồn sang các instance còn lại.
7. Các instance còn lại chịu tải cao hơn và tiếp tục thất bại.

Để hạn chế:

- Giữ probe nhẹ và có deadline rõ ràng.
- Không fan-out tới nhiều dependency trong mỗi lần gọi nếu không cần.
- Dùng trạng thái dependency được cập nhật từ luồng theo dõi nền khi phù hợp, với TTL rõ ràng.
- Giới hạn số kết nối dành cho health check.
- Không retry đồng thời ở nhiều tầng.
- Cân nhắc jitter để tránh mọi instance probe đúng cùng một thời điểm.
- Không để readiness failure tự động tạo ra restart nếu dependency đang lỗi toàn cục.

Docker HEALTHCHECK không cung cấp cấu hình jitter riêng. Nếu cần phân tán thời điểm gọi, có thể thiết kế bộ theo dõi nền hoặc cơ chế scheduling trong ứng dụng, nhưng phải giữ thời gian tối đa mà trạng thái cũ được chấp nhận ở mức rõ ràng.

### 6.1. Dùng cache trạng thái dependency có kiểm soát

Một ứng dụng có thể chạy một tác vụ nền để kiểm tra dependency theo chu kỳ, sau đó readiness endpoint đọc kết quả gần nhất thay vì tự gọi tất cả dependency mỗi lần.

Cách này giảm fan-out, nhưng cần xác định:

- Thời điểm kiểm tra gần nhất.
- Thời gian tối đa mà kết quả cũ được xem là còn hợp lệ.
- Hành vi khi tác vụ nền bị treo.
- Cách tránh nhiều luồng đồng thời kiểm tra cùng dependency.
- Cách chuyển trạng thái khi dependency phục hồi.

Không được trả healthy vô thời hạn chỉ vì lần kiểm tra trước thành công. Nếu trạng thái quá cũ, readiness nên phản ánh rằng chưa có bằng chứng mới hoặc dùng một chính sách degraded phù hợp.

## 7. Cấu hình Docker HEALTHCHECK

Dockerfile hỗ trợ chỉ thị HEALTHCHECK để định nghĩa lệnh kiểm tra trạng thái container.

Ví dụ:

~~~dockerfile
FROM nginx:stable

HEALTHCHECK --interval=30s \
            --timeout=3s \
            --start-period=20s \
            --retries=3 \
  CMD ["curl", "-fsS", "http://127.0.0.1/health"]
~~~

Trong ví dụ, image cần có lệnh curl và ứng dụng phải phục vụ endpoint tại địa chỉ đã khai báo. Không nên thêm curl vào image production nếu chỉ để kiểm tra mà không cân nhắc kích thước, nguồn package và bề mặt tấn công. Có thể dùng một binary probe nhỏ hoặc cơ chế kiểm tra tích hợp nếu phù hợp.

Các tùy chọn chính:

| Tùy chọn | Ý nghĩa |
|---|---|
| --interval | Khoảng thời gian giữa các lần kiểm tra |
| --timeout | Thời gian tối đa cho một lần kiểm tra |
| --start-period | Khoảng thời gian khởi động mà lỗi probe ban đầu không được tính vào chuỗi retry |
| --retries | Số lần thất bại liên tiếp trước khi đánh dấu unhealthy |
| CMD | Chạy executable và đối số theo exec form |
| CMD-SHELL | Chạy lệnh qua shell mặc định |

Mặc định Docker thường dùng interval 30 giây, timeout 30 giây, start-period 0 giây và retries 3. Nên đặt giá trị tường minh theo đặc tính ứng dụng thay vì dựa vào mặc định.

### 7.1. Exit code của health check

Lệnh health check trả về mã thoát:

- **0:** kiểm tra thành công, container được đánh dấu healthy.
- **1:** kiểm tra thất bại.
- **2:** được dành riêng, không nên sử dụng.

Nếu tiến trình kiểm tra timeout hoặc không thể chạy, lần kiểm tra được xem là thất bại. Docker theo dõi số lần thất bại liên tiếp và chuyển trạng thái sang unhealthy khi đạt ngưỡng retries.

Health check output được lưu trong trạng thái health để hỗ trợ điều tra. Không đưa thông tin nhạy cảm vào output vì người có quyền inspect container có thể đọc được nội dung này.

### 7.2. CMD và CMD-SHELL

Exec form:

~~~dockerfile
HEALTHCHECK --timeout=3s CMD ["curl", "-fsS", "http://127.0.0.1:8080/health/ready"]
~~~

Docker gọi curl trực tiếp. Image phải có executable đó.

Shell form:

~~~dockerfile
HEALTHCHECK --timeout=3s CMD curl -fsS http://127.0.0.1:8080/health/ready || exit 1
~~~

Trong Dockerfile, HEALTHCHECK dùng từ khóa CMD; phần command có thể viết theo shell form hoặc exec form. Shell form hữu ích khi cần toán tử shell. Trong Docker Compose, trường test có thể dùng dạng CMD-SHELL để yêu cầu shell diễn giải chuỗi. Nếu chỉ gọi một executable với đối số đơn giản, exec form giúp tránh phụ thuộc vào shell.

Nếu base image không có shell hoặc curl, lệnh health check tương ứng sẽ thất bại. Với image distroless hoặc scratch, cân nhắc thêm một binary kiểm tra nhỏ được build cùng ứng dụng, hoặc dùng cơ chế probe của nền tảng có thể kiểm tra endpoint qua network.

### 7.3. start-period và retries

start-period dành thời gian cho ứng dụng hoàn tất khởi động. Các lần thất bại trong khoảng này không làm tăng failure streak như các lần kiểm tra bình thường. Khi một lần kiểm tra thành công trong giai đoạn startup, container được xem là đã khởi động; các lần thất bại tiếp theo sẽ được tính theo retries.

Nếu startup time thay đổi theo dữ liệu hoặc môi trường, hãy đo thời gian khởi động thực tế rồi chọn start-period có biên độ hợp lý. Giá trị quá ngắn có thể đánh dấu unhealthy khi ứng dụng vẫn đang khởi động; giá trị quá dài làm chậm phát hiện lỗi khởi động thật.

Retries càng cao thì cần nhiều lần thất bại liên tiếp mới chuyển unhealthy. Giá trị quá thấp dễ phản ứng với lỗi thoáng qua; quá cao làm chậm phát hiện lỗi kéo dài.

## 8. Cấu hình health check trong Docker Compose

Compose cho phép khai báo health check trong service:

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/ready"]
      interval: 20s
      timeout: 2s
      retries: 3
      start_period: 30s

  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 20s
~~~

Trong ví dụ:

- API kiểm tra endpoint readiness nội bộ.
- Database dùng công cụ pg_isready để xác nhận server PostgreSQL sẵn sàng nhận kết nối.
- Timeout được giới hạn để probe không chờ quá lâu.
- Start period cho phép dịch vụ có thời gian khởi động.

Nếu API phụ thuộc database trong giai đoạn khởi động, Compose có thể dùng điều kiện service_healthy:

~~~yaml
services:
  api:
    image: example/catalog-api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 10s
      timeout: 3s
      retries: 5
~~~

Điều kiện này giúp Compose chờ database healthy trước khi tạo hoặc khởi động service phụ thuộc theo cấu hình. Nó không phải cơ chế giám sát dependency liên tục để tự xử lý mọi sự cố runtime sau đó. Ứng dụng vẫn cần timeout, retry có giới hạn, circuit breaker và xử lý mất kết nối trong lúc đang chạy.

## 9. Tách readiness và liveness trong nền tảng điều phối

Khi triển khai trên Kubernetes, có thể cấu hình startupProbe, livenessProbe và readinessProbe riêng. Mỗi probe có hành động khác nhau:

- Startup probe cho phép ứng dụng có thời gian khởi động.
- Liveness probe thất bại đủ ngưỡng có thể khiến container được restart.
- Readiness probe thất bại làm Pod không được xem là sẵn sàng nhận traffic qua Service.

Ví dụ:

~~~yaml
containers:
  - name: api
    image: example/catalog-api:1.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 2
~~~

Ví dụ này minh họa cách tách mục tiêu probe; các giá trị phải được điều chỉnh theo startup time, tải và yêu cầu phục vụ của ứng dụng.

Nếu readiness phụ thuộc database, database outage có thể khiến Pod ngừng nhận traffic. Nếu liveness cũng phụ thuộc database, Kubernetes có thể restart hàng loạt container dù tiến trình ứng dụng vẫn hoạt động. Hãy giữ liveness ở phạm vi nội bộ và dùng readiness để phản ánh khả năng nhận công việc.

Docker HEALTHCHECK và Kubernetes probes không có cùng ngữ nghĩa hoàn toàn. Docker ghi nhận một health status cho container; Kubernetes cho phép định nghĩa các probe với hành động khác nhau. Khi chuyển môi trường triển khai, cần ánh xạ lại mục tiêu kiểm tra thay vì sao chép nguyên một endpoint cho mọi probe.

## 10. Thiết kế timeout, interval và failure threshold

Các tham số probe cần được chọn cùng nhau.

### 10.1. Interval

Interval quyết định tần suất kiểm tra. Interval ngắn giúp phát hiện thay đổi nhanh hơn nhưng tăng tải lên ứng dụng và dependency. Interval dài giảm tải nhưng làm chậm phát hiện lỗi.

Chọn interval dựa trên:

- Mức độ quan trọng của dịch vụ.
- Thời gian phát hiện lỗi mà hệ thống chấp nhận.
- Số instance dự kiến ở mức đỉnh.
- Chi phí mỗi lần probe.
- Tần suất thay đổi trạng thái thực tế.

Không cần kiểm tra mỗi giây một endpoint chỉ thực hiện một phép xác nhận nội bộ đơn giản nếu hệ thống không cần độ nhạy đó.

### 10.2. Timeout

Timeout là giới hạn cho một lần probe. Timeout cần đủ lớn để chấp nhận độ trễ bình thường ở điều kiện tải dự kiến, nhưng không quá lớn để một lần kiểm tra chiếm tài nguyên trong thời gian dài.

Nếu endpoint nội bộ thường phản hồi trong vài mili giây, timeout vài giây có thể hợp lý. Nếu probe cần gọi một dependency qua mạng, cần đặt timeout kết nối và đọc riêng trong ứng dụng, đồng thời bảo đảm tổng thời gian không vượt timeout của probe bên ngoài.

### 10.3. Failure threshold

Failure threshold hoặc retries xác định số lần thất bại liên tiếp trước khi chuyển trạng thái. Giá trị thấp làm hệ thống nhạy hơn với lỗi thoáng qua; giá trị cao giảm false positive nhưng kéo dài thời gian phát hiện.

Nên thử nghiệm với các tình huống:

- Một lần request timeout ngẫu nhiên.
- Dependency chậm trong vài giây.
- Dependency mất kết nối kéo dài.
- Ứng dụng đang khởi động.
- CPU bị throttling.
- Connection pool tạm thời cạn.

Mục tiêu là phân biệt sự cố ngắn có thể tự phục hồi với trạng thái lỗi kéo dài cần hành động.

### 10.4. Start period không phải thời gian chờ vô hạn

Start period chỉ giúp xử lý giai đoạn khởi động. Nếu ứng dụng không thể hoàn thành startup sau khoảng thời gian dự kiến, cần phát hiện và điều tra thay vì kéo dài start period vô hạn.

Ghi nhận startup duration trong metric để chọn giá trị dựa trên dữ liệu. Nếu startup phụ thuộc migration lớn hoặc tải dữ liệu, hãy cân nhắc tách tác vụ migration khỏi startup của từng replica để tránh nhiều instance cùng thực hiện công việc nặng.

## 11. Các mẫu thiết kế phù hợp

### 11.1. API với database bắt buộc

- Liveness chỉ xác nhận server và vòng xử lý nội bộ phản hồi.
- Readiness kiểm tra khả năng lấy kết nối database bằng deadline ngắn và thao tác tối thiểu.
- Connection pool được tái sử dụng, không tạo kết nối mới vô hạn theo mỗi probe.
- Khi database mất kết nối, instance chuyển not ready nếu API không thể phục vụ chức năng chính.
- Khi database phục hồi, readiness trở lại sau khi kết nối hoạt động.

### 11.2. API có cache tùy chọn

- Liveness không phụ thuộc cache.
- Readiness vẫn healthy nếu API có thể truy vấn database khi cache mất.
- Ứng dụng ghi nhận trạng thái degraded và theo dõi cache qua metric.
- Luồng nghiệp vụ có fallback và giới hạn tải lên database.

Nếu cache là bắt buộc để bảo đảm tính đúng đắn hoặc năng lực phục vụ, readiness có thể cần phản ánh điều đó. Quyết định phải dựa trên hợp đồng của ứng dụng.

### 11.3. Worker tiêu thụ message

Worker không nhất thiết cần endpoint HTTP phục vụ traffic. Có thể kiểm tra:

- Tiến trình worker còn chạy.
- Vòng lặp nhận job còn tiến triển.
- Worker có thể kết nối broker khi cần nhận job.
- Worker không bị kẹt trong một trạng thái xử lý không thể phục hồi.

Readiness của worker nên có nghĩa rõ ràng, chẳng hạn “có thể nhận job mới”. Nếu worker đang drain để shutdown, nó có thể chuyển not ready trước khi kết thúc. Liveness không nên restart worker chỉ vì queue tạm thời rỗng.

### 11.4. Ứng dụng có dependency tùy chọn

Nếu một chức năng phụ không hoạt động, ứng dụng có thể vẫn phục vụ phần chức năng còn lại. Không nên để một dịch vụ phân tích hoặc thông báo làm toàn bộ API mất readiness nếu kiến trúc cho phép xử lý bất đồng bộ hoặc degrade.

Theo dõi trạng thái dependency riêng giúp đội vận hành biết chức năng nào đang bị ảnh hưởng mà không loại bỏ toàn bộ instance.

## 12. Đo lường và quan sát health check

Health check cần được quan sát như một thành phần vận hành. Nên thu thập:

- Số lần probe thành công và thất bại.
- Độ trễ của endpoint.
- Số lần timeout.
- Failure streak hoặc số lần chuyển healthy/unhealthy.
- Trạng thái và độ mới của dependency check.
- Thời gian startup.
- Tỷ lệ instance ready.
- Số lần restart liên quan tới liveness hoặc lỗi tiến trình.

Các metric nên có nhãn vừa đủ để phân tích, chẳng hạn service, environment và loại probe. Tránh dùng request ID, user ID hoặc giá trị không giới hạn làm nhãn metric vì cardinality có thể tăng nhanh.

Nếu nhiều instance chuyển unhealthy cùng lúc, hãy kiểm tra dependency và hạ tầng dùng chung trước khi kết luận từng instance có lỗi riêng. Nếu chỉ một instance thất bại, kiểm tra tài nguyên, cấu hình và log của instance đó.

Health endpoint nên trả kết quả ngắn. Thông tin chẩn đoán chi tiết cần được lưu trong metric, log có kiểm soát hoặc endpoint nội bộ có quyền truy cập phù hợp.

## 13. Troubleshooting health check

### 13.1. Container luôn unhealthy

Kiểm tra trạng thái và log của health check:

~~~bash
docker inspect --format '{{json .State.Health}}' catalog-api
~~~

Xem các lần kiểm tra gần nhất, exit code và output. Nguyên nhân thường gặp:

- Lệnh health check không tồn tại trong image.
- Endpoint hoặc port sai.
- Ứng dụng chỉ bind vào địa chỉ khác.
- Endpoint trả HTTP status ngoài phạm vi thành công.
- Timeout quá ngắn.
- Startup period không phù hợp.
- Ứng dụng thực sự chưa sẵn sàng.

Có thể xem log ứng dụng:

~~~bash
docker logs --tail 200 catalog-api
~~~

### 13.2. Probe làm tăng tải database

Kiểm tra số instance, interval, số truy vấn mỗi probe và số hệ thống cùng giám sát. Xem health check có tạo connection mới hoặc chạy truy vấn nặng không.

Giảm phạm vi dependency, tăng interval nếu phù hợp, dùng trạng thái nền có TTL và giới hạn số kết nối. Không loại bỏ kiểm tra bắt buộc chỉ để làm metric đẹp; cần giữ tín hiệu phản ánh đúng khả năng phục vụ.

### 13.3. Instance liên tục bị restart khi dependency lỗi

Kiểm tra liveness có gọi dependency bên ngoài hay không. Nếu có, chuyển dependency check sang readiness hoặc dependency monitoring khi phù hợp. Liveness nên chỉ phát hiện lỗi nội bộ khiến tiến trình không thể tiếp tục hoạt động.

Đồng thời kiểm tra restart policy, failure threshold và thời gian timeout để tránh restart loop.

### 13.4. Health check thành công nhưng người dùng vẫn gặp lỗi

Có thể endpoint chỉ kiểm tra server trả HTTP 200 mà không phản ánh khả năng xử lý request thật. Xác định điều kiện phục vụ tối thiểu: connection pool, worker capacity, queue backlog hoặc trạng thái cấu hình quan trọng.

Bổ sung tín hiệu readiness vừa đủ, nhưng không biến endpoint thành bài test nghiệp vụ nặng. Những luồng kiểm thử tổng hợp có thể chạy riêng từ hệ thống monitoring với tần suất và tải được kiểm soát.

## 14. Bài thực hành: thiết kế health check có chi phí giới hạn

Giả sử một API có database chính và dịch vụ email tùy chọn. API có thể lưu yêu cầu gửi email vào queue để xử lý sau.

Thiết kế:

- /health/live: chỉ xác nhận HTTP server và vòng xử lý nội bộ phản hồi.
- /health/ready: xác nhận API đã khởi động và database chính có thể phục vụ thao tác tối thiểu trong timeout ngắn.
- Trạng thái email provider được theo dõi riêng; lỗi email không làm toàn API not ready vì yêu cầu đã được lưu vào queue.

Dockerfile minh họa:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app
COPY app.jar /app/app.jar
COPY healthcheck /usr/local/bin/healthcheck
RUN chmod +x /usr/local/bin/healthcheck

HEALTHCHECK --interval=30s \
            --timeout=2s \
            --start-period=40s \
            --retries=3 \
  CMD ["/usr/local/bin/healthcheck"]

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Binary healthcheck là công cụ nhỏ do dự án cung cấp, gọi endpoint readiness qua loopback và trả 0 khi thành công, 1 khi thất bại. Nó phải có deadline nội bộ ngắn hơn timeout của Docker. Không giả định image JRE có sẵn curl hoặc shell.

Một phiên bản script minh họa nếu image có curl:

~~~sh
#!/bin/sh
curl -fsS --connect-timeout 1 --max-time 2 \
  http://127.0.0.1:8080/health/ready >/dev/null
~~~

Sau khi build và chạy container, quan sát:

~~~bash
docker ps
docker inspect --format '{{.State.Health.Status}}' catalog-api
docker inspect --format '{{json .State.Health.Log}}' catalog-api
~~~

Thử nghiệm theo các tình huống:

1. Khởi động API và đo thời gian tới khi healthy.
2. Dừng database trong môi trường thử nghiệm và quan sát readiness.
3. Giữ email provider không truy cập được nhưng vẫn cho phép API ghi queue; xác nhận API tiếp tục ready theo thiết kế.
4. Tạo độ trễ database và quan sát timeout, failure streak.
5. Khôi phục dependency và xác nhận trạng thái trở lại healthy.
6. Tăng số instance giả lập để ước lượng tổng số probe và dependency calls mỗi giây.

Ghi nhận độ trễ probe, số kết nối database và log để xác nhận phép kiểm tra đủ nhẹ. Không thử gây tải lên hệ thống production.

## 15. Checklist thiết kế health check

- [ ] Mỗi probe trả lời một câu hỏi vận hành cụ thể.
- [ ] Đã phân biệt startup, liveness và readiness.
- [ ] Liveness chủ yếu kiểm tra trạng thái nội bộ, không phụ thuộc dịch vụ bên ngoài.
- [ ] Readiness chỉ kiểm tra dependency thật sự cần cho chức năng nhận công việc.
- [ ] Dependency tùy chọn có cơ chế degraded hoặc theo dõi riêng.
- [ ] Mỗi lần kiểm tra có timeout và số lần gọi được giới hạn.
- [ ] Không retry nhiều tầng làm khuếch đại tải.
- [ ] Endpoint không thực hiện migration, ghi dữ liệu hoặc công việc nặng.
- [ ] Đã ước lượng tổng tải theo số instance, interval và số dependency.
- [ ] Startup period và failure threshold dựa trên thời gian thực tế.
- [ ] Image có executable cần thiết để chạy health check.
- [ ] Output health check không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Đã kiểm tra trạng thái healthy/unhealthy và hành vi khi dependency mất.
- [ ] Đã xác minh health check không gây restart loop hoặc làm dependency quá tải.
- [ ] Có metric và log để phân tích probe latency, timeout và trạng thái dependency.

## 16. Kết luận

Health check có giá trị khi nó phản ánh đúng khả năng phục vụ và dẫn tới hành động vận hành phù hợp. Startup xác nhận ứng dụng đã khởi động, liveness phát hiện tiến trình không còn khả năng hoạt động, còn readiness xác định instance có thể nhận traffic hoặc công việc mới hay không. Những mục tiêu này cần được phân biệt, đặc biệt khi ứng dụng phụ thuộc database, cache, queue và dịch vụ bên ngoài.

Thiết kế probe nhẹ, có timeout, interval và failure threshold phù hợp; chỉ kiểm tra dependency bắt buộc; tránh retry và fan-out không cần thiết. Khi tính chi phí theo số instance và tần suất, nhóm có thể ngăn health check trở thành nguồn tải bổ sung trong lúc hệ thống đang gặp sự cố. Kết hợp trạng thái probe với metric, log, Docker health status và cơ chế điều phối giúp ứng dụng container vận hành ổn định, dễ chẩn đoán và phục hồi có kiểm soát.
