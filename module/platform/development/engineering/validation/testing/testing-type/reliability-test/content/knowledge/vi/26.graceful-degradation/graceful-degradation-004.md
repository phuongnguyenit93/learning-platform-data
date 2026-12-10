# Load shedding khi không thể nhận thêm công việc

Khi lưu lượng đến vượt quá khả năng xử lý, một dịch vụ có thể tích lũy request trong hàng đợi, giữ kết nối quá lâu, tiêu thụ hết bộ nhớ và làm tăng retry. Nếu tiếp tục nhận mọi request, hệ thống có thể chuyển từ chậm sang mất khả năng phục vụ hoàn toàn. Load shedding là cơ chế chủ động từ chối hoặc loại bỏ một phần công việc khi năng lực đã gần hoặc vượt giới hạn, để phần công việc còn lại vẫn có cơ hội hoàn thành.

Mục tiêu của load shedding không phải là làm cho mọi request đều thành công. Mục tiêu là giữ hệ thống trong vùng vận hành có thể kiểm soát, bảo vệ tài nguyên thiết yếu, duy trì các luồng quan trọng và phục hồi nhanh khi áp lực giảm. Kiểm thử độ tin cậy cần chứng minh cơ chế từ chối đúng lúc, chọn đúng loại công việc, trả kết quả rõ ràng cho client và không làm mất dữ liệu hoặc tạo retry storm.

## 1. Vì sao cần load shedding?

Một dịch vụ có năng lực hữu hạn: CPU, bộ nhớ, connection pool, worker, I/O, băng thông và năng lực của dependency đều có giới hạn. Khi tổng công việc đến nhanh hơn tốc độ xử lý trong một khoảng thời gian đủ dài, backlog sẽ tăng.

Một chuỗi suy giảm thường diễn ra như sau:

1. Lưu lượng tăng hoặc dependency chậm khiến thời gian xử lý mỗi request dài hơn.
2. Request đang chờ chiếm worker, connection, bộ nhớ và slot trong hàng đợi.
3. Request mới tiếp tục được nhận dù hệ thống không thể xử lý kịp.
4. Queue depth và latency tăng; timeout bắt đầu xuất hiện.
5. Client retry các request timeout, làm tổng lưu lượng tăng thêm.
6. CPU, memory hoặc connection pool chạm giới hạn; health check thất bại và instance bị loại khỏi cụm.
7. Tải dồn sang các instance còn lại, tạo cascade failure.

Load shedding cắt chuỗi này bằng cách kiểm soát admission: chỉ nhận công việc mà hệ thống có khả năng xử lý trong giới hạn đã định. Phần bị từ chối được phản hồi sớm để client hoặc thành phần gọi quyết định thử lại, giảm tải, xếp lịch hoặc hiển thị trạng thái phù hợp.

Ví dụ, một API tạo đơn hàng có thể nhận 1.000 request/giây nhưng chỉ xử lý ổn định 700 request/giây trong cấu hình hiện tại. Nếu tiếp tục nhận đủ 1.000 request/giây, backlog có thể tăng khoảng 300 request mỗi giây. Sau vài phút, hệ thống có thể cạn worker hoặc bộ nhớ. Nếu từ chối sớm phần vượt năng lực, các request được nhận có thể hoàn thành với latency và tỷ lệ thành công ổn định hơn.

## 2. Phân biệt load shedding với các cơ chế liên quan

Các cơ chế bảo vệ thường phối hợp với nhau nhưng giải quyết các vấn đề khác nhau.

| Cơ chế | Mục đích | Câu hỏi kiểm thử |
|---|---|---|
| Rate limiting | Giới hạn tốc độ request theo client, key hoặc khoảng thời gian | Một client vượt quota có bị giới hạn đúng không? |
| Admission control | Quyết định có nhận thêm công việc dựa trên năng lực hoặc trạng thái hiện tại | Hệ thống có từ chối khi không còn slot xử lý phù hợp không? |
| Load shedding | Loại bỏ công việc đã đến hoặc sắp được nhận khi hệ thống quá tải | Khi quá tải, công việc nào bị từ chối và công việc nào tiếp tục? |
| Backpressure | Báo ngược cho upstream để giảm tốc độ gửi hoặc chờ năng lực | Upstream có điều chỉnh tốc độ thay vì tiếp tục đẩy tải không? |
| Queueing | Lưu công việc để xử lý sau | Queue có giới hạn, thời hạn và chính sách khi đầy không? |
| Circuit breaker | Ngừng gọi dependency đang lỗi hoặc quá chậm trong một thời gian | Request có tránh tiếp tục gây áp lực lên dependency lỗi không? |
| Autoscaling | Thêm hoặc bớt tài nguyên để thay đổi năng lực | Tài nguyên mới có sẵn sàng trước khi backlog vượt giới hạn không? |
| Graceful degradation | Giảm một phần chức năng để giữ dịch vụ cốt lõi | Chức năng phụ có thể bị tắt mà luồng quan trọng vẫn đúng không? |

Rate limiting thường dựa trên quota hoặc tốc độ của một chủ thể. Load shedding có thể dựa trên áp lực tổng thể như queue depth, latency, số worker đang bận hoặc tài nguyên còn lại. Một client có thể nằm trong quota riêng nhưng vẫn bị từ chối nếu toàn hệ thống đang quá tải.

Backpressure có thể giúp upstream chậm lại trước khi cần từ chối. Tuy nhiên, nếu upstream không hỗ trợ backpressure, có nhiều nguồn gửi độc lập hoặc hệ thống đã chạm ngưỡng an toàn, load shedding vẫn cần thiết.

## 3. Xác định tín hiệu và ngưỡng quá tải

Không nên quyết định load shedding chỉ dựa trên một chỉ số như CPU. CPU thấp không có nghĩa hệ thống còn năng lực nếu connection pool đã cạn hoặc database đang chậm. CPU cao trong một thời gian ngắn cũng chưa chắc cần từ chối nếu queue và latency vẫn trong giới hạn.

### 3.1. Các tín hiệu có thể sử dụng

| Tín hiệu | Điều nó phản ánh | Giới hạn cần lưu ý |
|---|---|---|
| Queue depth | Số công việc đang chờ | Một queue có thể chứa request rẻ và đắt khác nhau |
| Queue wait time | Thời gian công việc chờ trước khi được xử lý | Cần đo theo phân vị và theo loại công việc |
| In-flight requests | Số request đang xử lý | Một request có thể chiếm tài nguyên rất khác request khác |
| Worker utilization | Tỷ lệ worker đang bận | Worker bận có thể do xử lý hữu ích hoặc bị kẹt ở dependency |
| p95/p99 latency | Trải nghiệm của request chậm | Có thể tăng sau khi backlog đã hình thành |
| CPU saturation | Áp lực tính toán | Không phát hiện trực tiếp giới hạn I/O hoặc connection |
| Memory pressure | Nguy cơ GC, OOM hoặc bị hệ điều hành kill | Cần xem cả heap, RSS, container limit và xu hướng |
| Connection pool usage | Mức chiếm dụng kết nối | Pool có thể cạn do connection bị rò rỉ hoặc query kéo dài |
| Dependency latency/error | Khả năng đáp ứng của dịch vụ phụ thuộc | Một dependency lỗi không nhất thiết ảnh hưởng mọi loại request |
| Deadline expiration | Công việc không còn đủ thời gian để hoàn thành hữu ích | Cần truyền deadline xuyên suốt các lớp |

Một chính sách thực tế thường kết hợp nhiều tín hiệu. Ví dụ: bắt đầu giảm admission khi queue wait time vượt ngưỡng và số worker bận gần tối đa; tăng mức shedding khi p99 tiếp tục tăng hoặc connection pool gần cạn; dừng shedding khi các tín hiệu đã trở lại vùng an toàn đủ lâu.

### 3.2. Giới hạn cứng và ngưỡng động

Giới hạn cứng giúp bảo vệ tài nguyên: số request in-flight tối đa, queue capacity, số worker, số kết nối hoặc kích thước payload. Khi chạm giới hạn, hệ thống từ chối hoặc chặn nhận thêm.

Ngưỡng động có thể điều chỉnh theo tình trạng thực tế: latency, queue wait, error rate, CPU, memory hoặc tình trạng dependency. Ngưỡng động phản ứng linh hoạt hơn nhưng dễ dao động nếu tín hiệu nhiễu hoặc thuật toán điều chỉnh quá nhanh.

Nên xác định:

- Ngưỡng bắt đầu shedding.
- Ngưỡng tăng mức shedding.
- Ngưỡng dừng nhận công việc mới hoặc chỉ nhận luồng ưu tiên.
- Điều kiện phục hồi và thời gian ổn định cần đạt trước khi mở admission trở lại.
- Giới hạn tối đa của queue, in-flight và thời gian chờ.
- Cách xử lý khi tín hiệu điều khiển bị thiếu hoặc không đáng tin cậy.

Tránh đặt ngưỡng chỉ dựa trên phần trăm tài nguyên. Hãy kiểm chứng bằng tải thực tế để tìm điểm mà latency hoặc tỷ lệ lỗi bắt đầu tăng nhanh, sau đó đặt vùng bảo vệ có khoảng an toàn.

### 3.3. Ước lượng năng lực và backlog

Nếu tốc độ đến là λ request/giây và tốc độ xử lý là μ request/giây, backlog có xu hướng tăng khi λ lớn hơn μ trong thời gian kéo dài. Khi λ nhỏ hơn μ, hệ thống có thể xử lý backlog, miễn là còn đủ tài nguyên và công việc chưa hết hạn.

Một phép ước lượng đơn giản:

- Tốc độ đến: 1.000 request/giây.
- Năng lực xử lý ổn định: 700 request/giây.
- Phần vượt năng lực: khoảng 300 request/giây.
- Nếu kéo dài 60 giây và chưa có shedding, backlog lý thuyết tăng khoảng 18.000 request.

Đây chỉ là mô hình gần đúng; thời gian xử lý, kích thước request, concurrency và dependency có thể thay đổi theo tải. Thực nghiệm phải đo cả tốc độ đến, tốc độ hoàn thành, queue depth và thời gian chờ.

Queue không nên được xem là năng lực xử lý bổ sung vô hạn. Queue chỉ trì hoãn thời điểm phải xử lý hoặc từ chối công việc. Nếu công việc hết hạn trước khi được lấy ra, giữ nó trong queue chỉ tiêu tốn bộ nhớ và làm tăng latency.

## 4. Chọn công việc nào được giữ và công việc nào bị từ chối?

Load shedding có thể áp dụng đồng đều hoặc có ưu tiên. Chính sách phải dựa trên giá trị nghiệp vụ, deadline, chi phí xử lý và tác động của việc từ chối.

### 4.1. Ưu tiên theo loại công việc

Ví dụ một nền tảng thương mại điện tử có:

| Loại công việc | Chính sách khi quá tải | Lý do |
|---|---|---|
| Xác nhận đơn hàng đã thanh toán | Ưu tiên cao, có giới hạn bảo vệ riêng | Cần hoàn tất hoặc xác định kết quả giao dịch |
| Đọc thông tin sản phẩm | Có thể giới hạn hoặc phục vụ từ cache | Có thể giảm tải backend |
| Tìm kiếm nâng cao | Có thể giảm chất lượng hoặc từ chối sớm | Thường không thiết yếu cho việc hoàn tất giao dịch |
| Tạo báo cáo nền | Trì hoãn hoặc xếp lịch lại | Không cần phản hồi tức thời |
| Gửi thông báo | Có thể đưa vào queue có giới hạn | Có thể thực hiện sau khi giao dịch chính hoàn tất |
| Telemetry phụ trợ | Giảm sampling hoặc loại dữ liệu ít quan trọng theo chính sách | Bảo vệ tài nguyên, vẫn giữ tín hiệu vận hành thiết yếu |

Không được ưu tiên chỉ theo tên endpoint mà bỏ qua chi phí và tác dụng phụ. Một luồng thanh toán quan trọng vẫn có thể cần giới hạn nếu dependency không thể xử lý an toàn. Khi đó, từ chối sớm với trạng thái rõ ràng có thể tốt hơn nhận request rồi để timeout không xác định.

### 4.2. Ưu tiên theo deadline và thời gian còn lại

Một request có deadline 200 ms nhưng đã chờ 190 ms trong queue có thể không còn đủ thời gian để hoàn thành. Nếu vẫn đưa nó vào xử lý, request sẽ tiêu thụ worker nhưng kết quả có thể đến sau khi client đã timeout.

Deadline-aware shedding cần:

- Truyền deadline hoặc timeout budget từ client qua các lớp.
- Ước lượng thời gian chờ và thời gian xử lý còn lại.
- Từ chối công việc không thể hoàn thành trước deadline nếu việc tiếp tục chỉ gây lãng phí.
- Dành năng lực cho công việc có cơ hội hoàn thành trong thời gian còn lại.
- Không dùng deadline của client làm lý do bỏ qua kiểm tra quyền hoặc bất biến nghiệp vụ.

Ước lượng thời gian xử lý chỉ là dự đoán. Cần theo dõi sai số và tránh chính sách quá tự tin khiến request hợp lệ bị từ chối hàng loạt.

### 4.3. Fairness và tránh starvation

Nếu chỉ giữ request của khách hàng lớn hoặc tenant có mức ưu tiên cao, tenant nhỏ có thể bị bỏ đói trong thời gian dài. Ngược lại, chia đều số request có thể không công bằng nếu các request có chi phí xử lý khác nhau.

Có thể dùng quota theo tenant, weighted fair queue, giới hạn concurrency theo nhóm hoặc ngân sách tài nguyên riêng. Cần kiểm thử:

- Một tenant gửi burst có chiếm hết capacity của tenant khác không?
- Tenant ưu tiên thấp có còn được xử lý ở mức tối thiểu không?
- Request đắt có được tính theo chi phí thay vì chỉ đếm số lượng không?
- Quy tắc ưu tiên có thể bị giả mạo bằng header hoặc tham số client không?
- Khi hệ thống phục hồi, backlog của nhóm ưu tiên thấp có được xử lý công bằng không?

Ưu tiên phải được xác định từ danh tính đã xác thực hoặc policy phía server, không tin trực tiếp vào giá trị priority do client tự khai báo.

## 5. Từ chối công việc theo cách an toàn

### 5.1. Từ chối sớm và có ý nghĩa

Nếu không còn capacity, từ chối trước khi chiếm worker hoặc mở transaction tốn kém. Phản hồi nên thể hiện request chưa được chấp nhận hoặc chưa được xử lý, kèm thông tin retry phù hợp khi có thể.

Với HTTP, hệ thống có thể dùng:

- **429 Too Many Requests:** thường phù hợp khi client vượt giới hạn tốc độ hoặc quota.
- **503 Service Unavailable:** phù hợp khi dịch vụ tạm thời không thể nhận hoặc xử lý thêm công việc.
- Header như Retry-After khi hệ thống có ước lượng hợp lý về thời điểm thử lại.

Mã trạng thái cần khớp với hợp đồng API và nguyên nhân từ chối. Không trả 200 với payload báo lỗi nếu client có thể hiểu nhầm thao tác đã thành công. Không trả 429 cho mọi trường hợp quá tải toàn hệ thống nếu hợp đồng yêu cầu 503.

### 5.2. Phân biệt từ chối với kết quả không xác định

Đây là điểm đặc biệt quan trọng với thao tác ghi. Nếu hệ thống từ chối trước khi bắt đầu xử lý, client có thể biết request chưa được nhận. Nhưng nếu timeout hoặc kết nối bị ngắt sau khi transaction có thể đã commit, kết quả là không xác định đối với client.

Không được hướng client retry mù quáng trong trường hợp không xác định. Dùng idempotency key, trạng thái giao dịch có thể truy vấn hoặc cơ chế xác nhận kết quả để tránh tạo tác dụng phụ trùng.

### 5.3. Retry, backoff và jitter

Nếu mọi client nhận 503 rồi retry ngay lập tức, tải có thể tăng mạnh đúng lúc hệ thống yếu nhất. Chính sách retry cần:

- Có exponential backoff hoặc lịch retry tăng dần phù hợp.
- Thêm jitter để các client không retry đồng loạt.
- Giới hạn số lần retry và tổng thời gian retry.
- Tôn trọng Retry-After nếu được cung cấp.
- Không retry lỗi không thể khắc phục bằng chờ, như request sai dữ liệu hoặc không có quyền.
- Tránh retry ở nhiều lớp cùng lúc gây nhân số lần gọi.
- Dùng idempotency cho thao tác có tác dụng phụ.

Một request có thể được retry bởi client, gateway, SDK và service nội bộ. Hãy lập sơ đồ retry để tính số lần gọi tối đa trong trường hợp xấu nhất. Retry không giới hạn có thể biến một sự cố dependency thành quá tải toàn hệ thống.

### 5.4. Giới hạn queue và thời gian chờ

Nếu hệ thống dùng queue, cần đặt:

- Capacity tối đa theo số lượng hoặc tổng chi phí công việc.
- Thời gian chờ tối đa.
- TTL hoặc deadline cho từng loại message.
- Chính sách khi queue đầy: reject, drop theo ưu tiên, dead-letter hoặc lưu trữ bền vững.
- Giới hạn số consumer và tốc độ lấy việc.
- Cơ chế chống một message lỗi bị retry liên tục.

Không xóa message quan trọng chỉ để giảm queue depth. Với công việc phải bảo toàn, có thể từ chối đầu vào mới, lưu vào durable queue có giới hạn và cảnh báo rõ khi gần đầy. Chính sách phải phân biệt công việc có thể bỏ, có thể trì hoãn và bắt buộc phải hoàn tất.

## 6. Bảo vệ tài nguyên và tránh cascade failure

Load shedding cần được áp dụng trước khi hệ thống mất khả năng điều khiển chính nó. Một số biện pháp hỗ trợ:

- Giới hạn in-flight request và số worker.
- Đặt timeout cho từng dependency và cho toàn bộ request.
- Dùng bulkhead để tách pool tài nguyên giữa các luồng quan trọng.
- Giới hạn concurrency và kích thước batch.
- Dùng circuit breaker khi dependency lỗi hoặc quá chậm.
- Giới hạn payload và chi phí truy vấn.
- Duy trì capacity dự phòng cho health check, quản trị và luồng phục hồi.
- Tránh để chính hệ thống shedding phụ thuộc vào một dịch vụ điều khiển đang quá tải.

Một bộ điều khiển load shedding nên đơn giản, có giới hạn và có hành vi an toàn khi tín hiệu bị thiếu. Nếu bộ điều khiển cần gọi một dịch vụ trung tâm để quyết định mỗi request nhưng dịch vụ trung tâm bị lỗi, nó có thể trở thành điểm nghẽn mới. Có thể dùng ngưỡng cục bộ hoặc cấu hình được cache, nhưng cần kiểm soát độ lệch giữa các instance.

Không nên dành toàn bộ CPU và connection cho traffic nghiệp vụ. Một phần capacity cần được giữ cho health check, telemetry thiết yếu, quản trị và các thao tác phục hồi. Nếu mọi request đều bị từ chối, đội vận hành vẫn phải có cách xác định nguyên nhân và khôi phục.

## 7. Kiểm thử load shedding

### 7.1. Thiết lập baseline

Trước khi thử quá tải, xác định:

- Throughput ổn định ở các loại request chính.
- p50, p95, p99 latency và error rate.
- CPU, memory, connection pool, worker utilization và I/O.
- Queue depth, queue wait time và tốc độ hoàn thành.
- Năng lực của dependency và giới hạn quota bên ngoài.
- Tỷ lệ công việc theo tenant hoặc mức ưu tiên.
- SLI/SLO và error budget liên quan.

Ghi lại phiên bản, cấu hình, số instance, loại máy, dữ liệu thử và chính sách retry. Máy tạo tải phải đủ năng lực để tạo đúng traffic và ghi nhận response; nếu máy phát tải bão hòa, kết quả sẽ không phản ánh đúng năng lực dịch vụ.

### 7.2. Tăng tải có kiểm soát

Tăng dần tốc độ đến, concurrency hoặc chi phí request. Giữ mỗi mức đủ lâu để queue và latency thể hiện xu hướng. Xác định điểm bắt đầu shedding và kiểm tra:

- Request nào được nhận và request nào bị từ chối?
- Tỷ lệ từ chối có tăng theo áp lực như thiết kế không?
- Request được nhận có giữ latency và error rate trong giới hạn không?
- Queue có bị giới hạn và không tăng vô hạn không?
- CPU, memory và connection pool có còn trong vùng an toàn?
- Client có retry theo chính sách không?

Không chỉ kiểm tra tổng số request thành công. Cần tách số request đến, số được admission, số bị shed, số hoàn thành, số timeout và số bị retry. Nếu chỉ nhìn số thành công, có thể bỏ sót việc hệ thống đang từ chối phần lớn traffic.

### 7.3. Kiểm tra các tín hiệu quá tải khác nhau

Tạo các tình huống riêng:

- CPU bão hòa nhưng memory và dependency còn khỏe.
- Memory pressure hoặc GC pause tăng.
- Connection pool cạn do query chậm.
- Queue đầy do consumer giảm tốc độ.
- Dependency tăng latency hoặc trả lỗi.
- Một tenant tạo burst lớn.
- Payload lớn làm tăng chi phí xử lý.

Xác minh chính sách phản ứng phù hợp với tín hiệu. Ví dụ, database chậm có thể cần giảm concurrency của các luồng gọi database; từ chối toàn bộ request đọc từ cache có thể không cần thiết.

### 7.4. Kiểm tra phục hồi sau shedding

Khi giảm tải hoặc dependency hồi phục, kiểm tra:

- Admission có mở lại từ từ hay bật toàn bộ ngay lập tức?
- Queue cũ có được xử lý mà không tạo spike mới không?
- Retry từ client có đồng loạt quay lại không?
- Circuit breaker có probe phục hồi có kiểm soát không?
- Các luồng ưu tiên thấp có được xử lý sau khi hệ thống ổn định không?
- SLI có trở lại baseline và giữ ổn định qua một cửa sổ đủ dài không?

Một cơ chế shedding có thể bảo vệ hệ thống khi quá tải nhưng tạo ra đợt quá tải thứ hai khi mở lại. Hãy kiểm thử recovery ramp, giới hạn tốc độ mở admission và khả năng drain backlog.

## 8. Kịch bản kiểm thử mẫu

Giả sử API xử lý đơn hàng có năng lực ổn định khoảng 700 request/giây ở cấu hình hiện tại. Traffic bình thường là 500 request/giây; trong chiến dịch thử nghiệm, tải tăng dần đến 1.100 request/giây. API có hai nhóm: xác nhận đơn hàng và truy vấn gợi ý sản phẩm.

Chính sách dự kiến:

- Giữ capacity cho health check và thao tác quản trị.
- Ưu tiên request xác nhận đơn hàng đã có trạng thái giao dịch rõ ràng, trong giới hạn bảo vệ database.
- Giảm hoặc từ chối truy vấn gợi ý khi queue wait vượt ngưỡng.
- Giới hạn in-flight và queue; không để request chờ lâu hơn deadline.
- Trả 503 hoặc 429 theo hợp đồng API và cung cấp hướng dẫn retry có giới hạn.
- Client retry với backoff, jitter và idempotency key cho thao tác ghi.
- Khi tải giảm, mở admission theo từng bước và xử lý backlog có giới hạn.

Các bước:

1. Chạy baseline ở 500 request/giây và ghi SLI cùng tài nguyên.
2. Tăng tải theo từng nấc, giữ mỗi nấc đủ lâu để quan sát queue.
3. Xác định thời điểm load shedding bắt đầu.
4. Ghi số request được nhận, bị từ chối, hoàn thành và retry theo từng nhóm.
5. Kiểm tra xác nhận đơn hàng không bị xử lý trùng khi client retry.
6. Làm chậm database có kiểm soát để xác minh hệ thống giảm concurrency phù hợp.
7. Giảm tải về dưới năng lực và quan sát admission mở lại.
8. Đối soát đơn hàng, payment record, queue và event.

Ví dụ giả định: ở mức 900 request/giây, hệ thống từ chối 200 request/giây thuộc nhóm gợi ý; 700 request/giây được xử lý trong giới hạn. Khi tải trở lại 500 request/giây, admission mở lại sau khi queue wait và p99 ổn định. Đây chỉ là số liệu minh họa; ngưỡng thật phải được xác định bằng baseline, tải đại diện và mục tiêu dịch vụ.

Tiêu chí đạt không phải là không có request bị từ chối. Tiêu chí là việc từ chối diễn ra có kiểm soát, các request được nhận hoàn thành đúng, dữ liệu nghiệp vụ không sai, tài nguyên không vượt giới hạn và hệ thống phục hồi đúng cách.

## 9. Các tình huống biên cần kiểm tra

### 9.1. Request đang xử lý khi bắt đầu shedding

Load shedding thường tác động đến công việc mới, nhưng có thể có request đã chiếm worker hoặc đang trong transaction. Không nên hủy tùy tiện một thao tác ghi có thể đã commit. Xác định:

- Request nào được phép hoàn tất.
- Request nào có thể hủy an toàn.
- Cách báo trạng thái không xác định cho client.
- Cách giải phóng connection và tài nguyên khi hủy.
- Cách retry an toàn sau khi trạng thái được xác định.

### 9.2. Nhiều instance có quyết định khác nhau

Nếu mỗi instance dùng ngưỡng cục bộ, một số instance có thể shed trong khi instance khác vẫn nhận toàn bộ traffic. Điều này có thể chấp nhận nếu capacity được chia đúng, nhưng cũng có thể gây lệch tải.

Kiểm tra sự khác nhau giữa tín hiệu cục bộ và toàn cụm, thời gian truyền cấu hình, cách xử lý khi control plane mất kết nối và khả năng một instance cũ dùng ngưỡng không còn phù hợp. Nếu dùng quota toàn cục, kiểm tra dịch vụ quản lý quota không trở thành dependency gây lỗi mới.

### 9.3. Quá tải từ retry và hàng đợi

Một client timeout có thể gửi lại request trong khi bản gốc vẫn đang xử lý. Nhiều lớp retry có thể nhân số lần gọi. Kiểm tra:

- Retry có giới hạn tổng số lần và tổng thời gian không?
- Request có idempotency key hoặc deduplication phù hợp không?
- Retry có được tính vào quota và capacity không?
- Queue có TTL và xử lý message hết hạn không?
- Một lỗi dependency có làm retry tăng theo cấp số nhân không?

### 9.4. Quá tải khi hệ thống đang failover

Khi mất một node, capacity giảm trong khi traffic vẫn giữ nguyên. Cơ chế shedding cần phối hợp với failover:

- Tính lại capacity theo số node còn khỏe.
- Không chuyển traffic nhiều hơn năng lực còn lại.
- Bảo vệ dependency dùng chung khỏi burst retry.
- Giữ năng lực cho health check và recovery.
- Mở lại traffic khi node mới thực sự sẵn sàng.

### 9.5. Tác vụ nền và công việc không đồng bộ

Job nền, message consumer và batch cũng có thể làm hệ thống quá tải. Có thể giảm số consumer, tạm dừng loại job không thiết yếu, trì hoãn batch hoặc đưa công việc vào durable queue. Cần xác minh checkpoint, TTL, dead-letter và khả năng tiếp tục sau khi hệ thống ổn định.

## 10. Chỉ số và bằng chứng cần thu thập

| Nhóm | Chỉ số hoặc bằng chứng |
|---|---|
| Admission | Request đến, được nhận, bị shed, lý do từ chối và nhóm ưu tiên |
| Queue | Depth, wait time, tuổi message, TTL hết hạn và tốc độ drain |
| Xử lý | In-flight, worker utilization, throughput và thời gian xử lý |
| Trải nghiệm | p50/p95/p99 latency, timeout, 429/503 và error rate |
| Tài nguyên | CPU, memory, GC, connection pool, I/O và network |
| Dependency | Latency, error rate, quota, circuit breaker và retry |
| Client behavior | Retry count, backoff, jitter, idempotency và kết quả cuối |
| Công bằng | Tỷ lệ được nhận theo tenant, loại công việc và mức ưu tiên |
| Phục hồi | Thời điểm dừng shedding, admission ramp, queue drain và thời gian ổn định |
| Dữ liệu | Business key, transaction ID, event ID và kết quả đối soát |

Gắn correlation ID, tenant ID đã xác thực, request ID và lý do shedding vào log hoặc trace phù hợp. Tránh đưa giá trị có cardinality cao vào metric label. Với metric tổng hợp, dùng nhãn có tập giá trị giới hạn như route chuẩn hóa, priority class và rejection reason.

## 11. Các lỗi thường gặp khi triển khai load shedding

- **Chờ CPU đạt 100% mới shed:** queue và latency có thể đã vượt giới hạn từ trước.
- **Queue không giới hạn:** request tiếp tục tích lũy cho đến khi cạn bộ nhớ.
- **Từ chối ngẫu nhiên không theo chính sách:** luồng quan trọng có thể bị loại trong khi công việc phụ vẫn chiếm tài nguyên.
- **Không có deadline:** giữ request quá lâu dù kết quả đến sau khi client không còn cần.
- **Retry ngay lập tức:** làm tải tăng thêm đúng lúc hệ thống đang suy giảm.
- **Retry ở nhiều lớp:** một request có thể tạo ra số lần gọi lớn hơn dự kiến.
- **Không dùng idempotency:** client retry có thể tạo giao dịch hoặc tác dụng phụ trùng.
- **Mở admission toàn bộ ngay:** backlog và client retry tạo đợt quá tải thứ hai.
- **Không giữ capacity quản trị:** hệ thống không còn tài nguyên để health check hoặc phục hồi.
- **Chỉ đo số request bị từ chối:** không biết request được nhận có còn đáp ứng SLO hay không.
- **Tin priority từ client:** người gọi có thể tự gắn mức ưu tiên cao để vượt chính sách.
- **Không kiểm tra nhiều instance:** mỗi node có quyết định khác nhau làm phân phối tải mất ổn định.

## 12. Checklist cho báo cáo kiểm thử

| Hạng mục | Câu hỏi xác minh |
|---|---|
| Baseline | Năng lực ổn định, SLI/SLO và tài nguyên đã được đo chưa? |
| Ngưỡng | Điều kiện bắt đầu, tăng mức và dừng shedding có được xác định trước không? |
| Admission | Số request đến, được nhận và bị từ chối có thể đối chiếu không? |
| Ưu tiên | Luồng quan trọng, tenant và công việc nền được xử lý theo policy không? |
| Queue | Capacity, TTL, deadline, wait time và hành vi khi đầy có giới hạn không? |
| Response | Mã lỗi, nội dung và Retry-After có đúng hợp đồng API không? |
| Retry | Backoff, jitter, retry budget và idempotency đã được xác minh chưa? |
| Tài nguyên | CPU, memory, worker, connection và dependency còn trong vùng an toàn không? |
| Fairness | Có tenant bị starvation hoặc client giả mạo priority không? |
| Recovery | Admission mở lại từ từ, backlog được drain và SLI ổn định không? |
| Data correctness | Request ghi, message và job có bị mất hoặc xử lý trùng không? |
| Bằng chứng | Timestamp, request ID, rejection reason, queue và kết quả nghiệp vụ đã được lưu chưa? |

## 13. Mẫu kết luận

**Phạm vi:** [phiên bản, môi trường, số instance, workload và dependency].

**Baseline:** [throughput ổn định, p95/p99, error rate, queue, CPU, memory và connection].

**Chính sách shedding:** [tín hiệu, ngưỡng, nhóm ưu tiên, giới hạn in-flight/queue và phản hồi client].

**Kết quả quá tải:** [tốc độ đến, tốc độ xử lý, tỷ lệ được nhận/từ chối, SLI và tài nguyên].

**Retry và dữ liệu:** [backoff, jitter, idempotency, request không xác định và đối soát].

**Phục hồi:** [điều kiện mở admission, tốc độ mở lại, queue drain và thời điểm SLI ổn định].

**Giới hạn:** [loại tải, dependency, tenant hoặc tình huống chưa được thử].

**Kết luận:** [hệ thống bảo vệ được luồng nào, từ chối theo điều kiện nào, bất biến nào đạt và bước kiểm thử tiếp theo].

Kết luận nên mô tả cả phần công việc bị từ chối và phần được bảo vệ. “Load shedding hoạt động” không có nghĩa hệ thống vẫn phục vụ mọi request; cần chứng minh việc từ chối là có chủ đích, có giới hạn, có phản hồi rõ và không làm sai dữ liệu. Nếu các request được nhận vẫn vượt SLO hoặc tài nguyên tiếp tục tăng, chính sách chưa đạt mục tiêu bảo vệ.

## 14. Ghi nhớ

Load shedding bảo vệ dịch vụ bằng cách kiểm soát lượng công việc được nhận khi năng lực không đủ. Một chính sách tốt cần tín hiệu quá tải đáng tin cậy, giới hạn queue và in-flight, quy tắc ưu tiên rõ ràng, deadline, phản hồi phù hợp, retry có backoff/jitter và cơ chế mở admission trở lại có kiểm soát.

Kiểm thử phải tăng tải có chủ đích, tạo nhiều dạng áp lực, xác minh request nào bị từ chối, request nào tiếp tục, tài nguyên có được bảo vệ, client có retry an toàn và dữ liệu có giữ đúng. Sau khi áp lực giảm, cần chứng minh queue được drain, admission mở lại ổn định và SLI/SLO trở về mục tiêu. Khi có đủ bằng chứng ở cả giai đoạn quá tải lẫn phục hồi, ta mới có thể kết luận hệ thống từ chối công việc đúng cách khi không thể nhận thêm.
