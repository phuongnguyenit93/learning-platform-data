# Phân biệt khả năng nhận yêu cầu với sức khỏe của toàn bộ dịch vụ phụ thuộc

## 1. Hai câu hỏi khác nhau khi đánh giá sức khỏe dịch vụ

Trong vận hành, “dịch vụ khỏe” có thể được hiểu theo nhiều cách. Một tiến trình có thể đang chạy ổn định nhưng không thể xử lý yêu cầu vì database không truy cập được. Ngược lại, một dịch vụ có thể mất kết nối tới một hệ thống phụ trợ ít quan trọng nhưng vẫn tiếp nhận và xử lý phần lớn yêu cầu bằng cache hoặc chế độ suy giảm có kiểm soát.

Vì vậy, cần phân biệt **khả năng sẵn sàng nhận yêu cầu (readiness)** với **sức khỏe tổng thể của dịch vụ và các phụ thuộc (service/dependency health)**.

- **Readiness** trả lời: tại thời điểm này, instance có thể nhận thêm lưu lượng thuộc phạm vi phục vụ của nó một cách an toàn không?
- **Dependency health** trả lời: các hệ thống mà dịch vụ phụ thuộc đang ở trạng thái nào, mức ảnh hưởng ra sao và có thể khôi phục hay không?
- **Liveness** trả lời: tiến trình còn hoạt động và có khả năng tiếp tục tiến triển không?
- **Startup state** trả lời: ứng dụng đã hoàn tất khởi tạo để các kiểm tra khác có ý nghĩa chưa?

Các khái niệm này liên quan nhưng không đồng nhất. Readiness thường là tín hiệu để load balancer hoặc nền tảng điều phối quyết định có gửi yêu cầu mới đến một instance hay không. Dependency health là tập hợp tín hiệu chẩn đoán và vận hành rộng hơn. Một dependency có cảnh báo chưa chắc khiến instance không thể phục vụ; ngược lại, một dependency thiết yếu mất kết nối có thể khiến instance cần tạm ngừng nhận một loại yêu cầu.

Ví dụ, một API sản phẩm đọc dữ liệu chính từ database và lấy ảnh từ object storage. Nếu database không thể truy cập và API không có dữ liệu thay thế, instance có thể không xử lý được yêu cầu đọc sản phẩm nên cần chuyển sang not ready. Nếu object storage tạm lỗi nhưng API vẫn trả được dữ liệu sản phẩm và chỉ hiển thị ảnh mặc định, instance vẫn có thể sẵn sàng phục vụ. Dependency health cần ghi nhận object storage đang suy giảm để nhóm vận hành điều tra, nhưng không nhất thiết loại instance khỏi load balancer.

Đặt readiness bằng điều kiện “mọi dependency đều khỏe” có thể khiến một sự cố phụ trợ nhỏ làm toàn bộ dịch vụ ngừng nhận traffic. Ngược lại, chỉ kiểm tra tiến trình còn chạy có thể đưa traffic đến một instance không thể xử lý yêu cầu. Thiết kế tốt cần gắn từng tín hiệu sức khỏe với mục đích sử dụng và tác động thực tế đến khả năng phục vụ.

## 2. Readiness, liveness, startup và dependency health

| Tín hiệu | Câu hỏi chính | Đối tượng sử dụng | Khi thất bại thường làm gì? |
|---|---|---|---|
| Startup probe/check | Ứng dụng đã khởi tạo xong chưa? | Runtime hoặc nền tảng điều phối | Tiếp tục chờ; có thể khởi động lại nếu vượt giới hạn startup |
| Liveness probe/check | Tiến trình còn hoạt động và có thể tiến triển không? | Runtime hoặc nền tảng điều phối | Khởi động lại instance theo chính sách |
| Readiness probe/check | Instance có thể nhận yêu cầu mới an toàn không? | Service, load balancer, ingress hoặc scheduler | Ngừng gửi traffic mới đến instance |
| Dependency health | Database, cache, broker, API ngoài và dịch vụ phụ trợ đang khỏe đến mức nào? | Dashboard, cảnh báo, hệ thống chẩn đoán và quyết định vận hành | Cảnh báo, kích hoạt degraded mode hoặc điều chỉnh readiness nếu dependency thiết yếu |

Startup, liveness và readiness thường được triển khai thành các probe riêng, nhưng tên và hành vi cụ thể phụ thuộc nền tảng. Dependency health có thể được thu thập qua probe, metric, tracing, synthetic check hoặc kiểm tra chuyên biệt.

### Startup: chờ ứng dụng hoàn tất khởi tạo

Một ứng dụng có thể cần thời gian để đọc cấu hình, nạp chứng thư, khởi tạo cache, thiết lập connection pool, chạy kiểm tra schema hoặc tải dữ liệu ban đầu. Trong giai đoạn này, tiến trình có thể tồn tại nhưng chưa thể phục vụ.

Startup check giúp nền tảng biết quá trình khởi tạo còn đang diễn ra hay đã bị mắc kẹt. Khi startup chưa hoàn tất, không nên kết luận readiness hoặc liveness bằng các phép kiểm tra vốn chỉ có ý nghĩa sau khi ứng dụng đã khởi động. Cần đặt giới hạn startup phù hợp với thời gian khởi tạo bình thường và biến động hợp lý.

### Liveness: xác định tiến trình có còn tiến triển

Liveness nên tập trung vào trạng thái nội tại của ứng dụng: event loop có bị treo không, worker chính có còn tiến triển không, tiến trình có mắc deadlock hoặc không thể xử lý công việc không. Khi liveness thất bại liên tục, khởi động lại có thể khôi phục một số lỗi nội bộ.

Liveness không nên mặc định kiểm tra mọi dịch vụ bên ngoài. Nếu database tạm ngừng hoạt động và liveness của mọi instance cùng thất bại, nền tảng có thể khởi động lại toàn bộ instance dù nguyên nhân nằm ở database. Việc restart đồng loạt có thể làm tăng tải khởi động, tạo thêm kết nối và khiến hệ thống phụ thuộc phục hồi chậm hơn.

### Readiness: quyết định có nhận thêm lưu lượng hay không

Readiness cần phản ánh khả năng phục vụ của instance đối với các loại yêu cầu mà nó nhận. Nó có thể kiểm tra trạng thái ứng dụng, cấu hình bắt buộc, connection pool, tài nguyên nội bộ và một số dependency thiết yếu.

Readiness không cần chứng minh toàn bộ hệ thống phân tán đang hoàn hảo. Nó cần xác định liệu instance có thể xử lý an toàn các yêu cầu mới hay không. Nếu ứng dụng có thể xử lý một phần chức năng khi một dependency phụ không khả dụng, readiness có thể vẫn đạt, trong khi dependency health báo trạng thái degraded.

## 3. Phân loại dependency theo mức độ ảnh hưởng

Không phải dependency nào cũng có cùng vai trò. Trước khi quyết định dependency nào ảnh hưởng đến readiness, cần lập bản đồ phụ thuộc và phân loại theo khả năng phục vụ.

| Nhóm dependency | Vai trò | Ví dụ | Ảnh hưởng có thể có |
|---|---|---|---|
| Critical synchronous | Cần thiết để hoàn thành phần lớn yêu cầu đồng bộ | Database chính cho API ghi đơn hàng | Mất kết nối có thể khiến instance không thể phục vụ nhóm yêu cầu chính |
| Critical startup | Cần để khởi tạo hoặc nạp cấu hình an toàn | Secret manager, cấu hình bắt buộc, chứng thư | Không khởi tạo được có thể ngăn instance đạt readiness |
| Optional feature | Chỉ phục vụ một tính năng phụ | Dịch vụ đề xuất, ảnh sản phẩm, dữ liệu xếp hạng | Có thể tắt tính năng hoặc dùng giá trị thay thế |
| Asynchronous | Nhận công việc qua hàng đợi hoặc xử lý nền | Message broker, worker queue | API có thể tiếp nhận yêu cầu nhưng xử lý nền bị chậm hoặc backlog tăng |
| Observability/supporting | Hỗ trợ quan sát hoặc vận hành | Telemetry exporter, log collector | Mất kết nối làm giảm khả năng quan sát nhưng không nhất thiết ngăn phục vụ |
| External partner | Dịch vụ bên ngoài nằm ngoài quyền kiểm soát trực tiếp | Cổng thanh toán, dịch vụ định danh bên thứ ba | Có thể chỉ ảnh hưởng một nhóm giao dịch hoặc luồng nghiệp vụ |

Một dependency có thể thuộc nhiều nhóm tùy đường đi của yêu cầu. Ví dụ, message broker là critical đối với API nhận lệnh cần bảo đảm ghi nhận bền vững trước khi trả thành công, nhưng có thể là optional đối với endpoint chỉ hiển thị trạng thái đã lưu. Vì vậy, phân loại nên theo luồng nghiệp vụ hoặc loại request, không chỉ theo tên hệ thống.

### Critical không đồng nghĩa phải luôn đưa vào readiness

Một dependency có vai trò quan trọng vẫn cần được xem xét kỹ trước khi đưa vào readiness. Câu hỏi là: khi dependency này mất kết nối, instance có thể tiếp tục xử lý yêu cầu mới theo hợp đồng dịch vụ không?

Nếu database là nơi lưu dữ liệu chính và API không có phương án thay thế, database có thể là điều kiện readiness. Nếu API có thể phục vụ yêu cầu đọc từ cache nhất quán trong một thời gian có giới hạn nhưng không thể ghi, có thể cần readiness theo loại traffic hoặc tách endpoint đọc và ghi. Nếu nền tảng chỉ hỗ trợ một readiness boolean cho toàn instance, nhóm cần chọn chính sách an toàn phù hợp với phần lưu lượng được định tuyến đến instance đó.

Không nên biến readiness thành bảng tổng hợp mọi cảnh báo. Cảnh báo cho biết có vấn đề cần chú ý; readiness quyết định có nên đưa thêm lưu lượng đến một instance. Hai tín hiệu có mục tiêu khác nhau.

## 4. Thiết kế readiness theo khả năng phục vụ thực tế

Một readiness check hữu ích cần kiểm tra điều kiện đủ để instance nhận yêu cầu mới. Tùy ứng dụng, các điều kiện có thể gồm:

- Ứng dụng đã hoàn tất startup và đang ở trạng thái nhận request.
- Listener hoặc server endpoint đang hoạt động.
- Cấu hình bắt buộc đã được nạp và hợp lệ.
- Connection pool của dependency thiết yếu có thể cấp kết nối hoặc có đường phục vụ thay thế.
- Bộ nhớ, hàng đợi nội bộ và giới hạn concurrency chưa ở trạng thái khiến nhận thêm request không an toàn.
- Instance chưa trong quá trình graceful shutdown hoặc drain traffic.
- Các thành phần nội bộ cần thiết cho request path đang tiến triển bình thường.

Readiness nên nhẹ, nhanh, có timeout rõ ràng và không tạo tải đáng kể lên dependency. Nếu mỗi probe thực hiện một truy vấn nặng vào database, nhiều instance cùng probe có thể làm tăng tải đúng lúc database đang gặp sự cố.

### Readiness không nên chỉ kiểm tra TCP port

Một cổng TCP mở chỉ chứng minh có thành phần đang lắng nghe. Ứng dụng có thể mở cổng trước khi nạp cấu hình, kết nối database hoặc khởi tạo worker. Khi đó, TCP check thành công nhưng request thật vẫn thất bại.

Ngược lại, một phép kiểm tra quá sâu có thể làm readiness phụ thuộc vào các thành phần không cần thiết. Nên chọn kiểm tra gần với điều kiện phục vụ thật nhưng tránh thực hiện toàn bộ nghiệp vụ trên mỗi probe.

### Phân biệt readiness của instance và health của service

Readiness thường đánh giá từng instance. Service health đánh giá khả năng phục vụ tổng thể của một nhóm instance và các tầng phụ thuộc. Một instance not ready không nhất thiết làm service mất khả năng phục vụ nếu các replica còn lại đủ capacity. Một service có thể bị degraded dù mọi instance đều ready, ví dụ khi tất cả instance trả được request nhưng độ trễ database tăng cao hoặc một tính năng quan trọng bị tắt.

Do đó, cần theo dõi cả hai cấp:

- Instance-level: startup, liveness, readiness, restart, lỗi cục bộ.
- Service-level: tỷ lệ request thành công, latency, throughput, saturation, backlog và kết quả nghiệp vụ.
- Dependency-level: availability, latency, error rate, connection pool, timeout, quota và trạng thái của từng dependency.

## 5. Degraded mode: tiếp tục phục vụ khi dependency suy giảm

Degraded mode (chế độ phục vụ suy giảm có kiểm soát) cho phép ứng dụng tiếp tục xử lý phần chức năng còn an toàn khi một dependency không khả dụng hoặc hoạt động kém. Đây là quyết định nghiệp vụ và kiến trúc, không chỉ là một cờ kỹ thuật.

Ví dụ:

| Dependency bị lỗi | Hành vi suy giảm có thể chọn | Điều kiện cần bảo đảm |
|---|---|---|
| Dịch vụ ảnh | Hiển thị placeholder hoặc bỏ ảnh | Nội dung chính vẫn chính xác |
| Dịch vụ đề xuất | Ẩn gợi ý hoặc dùng kết quả mặc định | Không làm chậm request chính bằng retry kéo dài |
| Cache | Đọc từ nguồn chính nếu còn capacity | Không tạo tải dồn lên database |
| Dịch vụ thống kê | Tạm hoãn hoặc xếp hàng cập nhật | Không làm mất dữ liệu nếu thống kê bắt buộc |
| Message broker | Từ chối request cần ghi bền vững hoặc lưu vào outbox an toàn | Không trả thành công khi chưa bảo đảm yêu cầu được ghi nhận |
| Cổng thanh toán | Tạm ngừng giao dịch thanh toán | Không giả lập trạng thái thanh toán thành công |

Degraded mode cần xác định rõ chức năng nào vẫn được cung cấp, chức năng nào bị giới hạn, dữ liệu nào có thể cũ và thông báo nào cần hiển thị. Nếu ứng dụng dùng cache khi database lỗi, cần có giới hạn độ cũ dữ liệu và quy tắc không dùng cache cho thao tác cần tính nhất quán mạnh.

Không phải lúc nào tiếp tục phục vụ cũng tốt hơn ngừng nhận traffic. Với giao dịch ghi tiền, quyền truy cập hoặc dữ liệu nhạy cảm, nếu không thể xác minh trạng thái chính xác, từ chối có kiểm soát có thể an toàn hơn trả kết quả suy đoán.

### Readiness trong degraded mode

Nếu ứng dụng có thể tiếp tục phục vụ một tập request đã xác định an toàn, readiness có thể vẫn đạt. Dependency health đồng thời chuyển sang degraded và hệ thống ghi nhận tính năng bị ảnh hưởng. Nếu dependency lỗi khiến phần lớn request không thể hoàn thành hoặc có nguy cơ trả kết quả sai, readiness nên thất bại để ngừng gửi traffic mới.

Khi chỉ có một readiness boolean, hãy định nghĩa nó theo hợp đồng phục vụ của instance. Không nên cho readiness thất bại chỉ vì một tính năng phụ không khả dụng, trừ khi chính sách dịch vụ yêu cầu mọi tính năng phải sẵn sàng trước khi nhận bất kỳ request nào.

Với ứng dụng có endpoint hoặc pool traffic tách biệt, có thể dùng readiness riêng cho từng nhóm năng lực. Ví dụ, API đọc có thể tiếp tục phục vụ từ cache trong khi API ghi bị loại khỏi routing. Cách làm này cần định tuyến rõ ràng và kiểm tra nhất quán để tránh client gửi request ghi đến endpoint chỉ hỗ trợ đọc.

## 6. Timeout, retry, circuit breaker và bulkhead

Các cơ chế bảo vệ request path giúp ứng dụng phản ứng với dependency chậm hoặc lỗi mà không làm cạn tài nguyên của chính nó.

### Timeout

Mỗi lời gọi dependency cần timeout phù hợp với ngân sách độ trễ của request tổng. Nếu request có deadline 2 giây, không thể để một dependency chờ 10 giây rồi mới trả lỗi. Timeout giới hạn thời gian giữ thread, connection và tài nguyên chờ.

Cần phân biệt connect timeout, read timeout và deadline tổng của request. Deadline nên được truyền xuyên qua các dịch vụ để tầng dưới không tiếp tục xử lý khi caller đã bỏ cuộc.

### Retry có giới hạn

Retry phù hợp với lỗi tạm thời và thao tác an toàn khi lặp. Retry cần giới hạn số lần, dùng backoff và jitter, đồng thời tính vào deadline tổng. Retry không phù hợp với mọi lỗi: lỗi xác thực, lỗi dữ liệu hoặc request ghi không idempotent có thể tạo tác dụng phụ nếu gửi lại.

Nếu nhiều tầng cùng retry, số lần gọi thực tế có thể nhân lên. Ví dụ, ba tầng mỗi tầng thử lại ba lần có thể tạo số lời gọi lớn hơn nhiều so với dự kiến. Nên quy định retry budget ở request path và tránh retry đồng thời ở mọi tầng.

### Circuit breaker

Circuit breaker theo dõi lỗi hoặc timeout của dependency. Khi tỷ lệ lỗi vượt ngưỡng, breaker chuyển sang trạng thái open và tạm ngăn lời gọi mới đến dependency trong một khoảng thời gian. Sau đó, half-open cho phép một số request thử để xác định dependency đã phục hồi chưa.

Circuit breaker giúp tránh tiếp tục gửi lượng lớn request đến hệ thống đang lỗi. Nó cần ngưỡng và thời gian phù hợp; nếu quá nhạy, breaker có thể mở khi có một đợt lỗi ngắn. Khi breaker open, ứng dụng có thể dùng fallback nếu an toàn hoặc trả lỗi có kiểm soát.

### Bulkhead

Bulkhead giới hạn tài nguyên dành cho từng dependency hoặc nhóm request. Nếu một dịch vụ ngoài bị treo, pool riêng và giới hạn concurrency giúp nó không chiếm hết thread hoặc connection của toàn ứng dụng. Nhờ đó, các request không phụ thuộc vào dịch vụ đó vẫn có cơ hội được xử lý.

Các cơ chế này giúp duy trì khả năng phục vụ trong tình huống dependency suy giảm. Chúng không thay thế readiness; readiness vẫn cần phản ánh khả năng nhận request tại thời điểm kiểm tra.

## 7. Tránh cascading failure và restart storm

Một dependency lỗi có thể lan thành sự cố toàn hệ thống nếu mọi service phụ thuộc phản ứng giống nhau. Ví dụ, database chậm làm API timeout; liveness của API kiểm tra database nên thất bại; nền tảng khởi động lại toàn bộ API; các instance mới đồng loạt tạo connection và tải dữ liệu; database càng quá tải. Đây là một dạng cascading failure.

Để hạn chế:

- Không gắn liveness trực tiếp với trạng thái của dependency bên ngoài nếu tiến trình vẫn có thể phục hồi mà không restart.
- Dùng timeout và giới hạn concurrency cho lời gọi dependency.
- Retry có backoff, jitter và budget.
- Dùng circuit breaker để giảm áp lực khi dependency lỗi.
- Giới hạn số instance restart đồng thời và tránh rollout trong lúc hệ thống mất ổn định.
- Dùng readiness để ngừng gửi traffic tới instance không thể phục vụ, không dùng restart như phản ứng cho mọi lỗi phụ thuộc.
- Theo dõi backlog, connection pool và saturation để phát hiện lan truyền áp lực.

Nếu tất cả instance đồng thời not ready, load balancer có thể không còn backend. Cần theo dõi tỷ lệ replica ready và có cảnh báo ở cấp service. Một readiness check phụ thuộc vào database có thể khiến toàn bộ fleet bị loại khỏi routing khi database gián đoạn. Trong một số kiến trúc, giữ một số instance nhận request để trả lỗi nhanh hoặc phục vụ fallback có thể tốt hơn, nhưng quyết định phải dựa trên hợp đồng nghiệp vụ và khả năng an toàn.

## 8. Triển khai probe và health endpoint

Một ứng dụng có thể cung cấp endpoint riêng cho startup, liveness và readiness. Tên endpoint chỉ là quy ước; nền tảng cần được cấu hình gọi đúng endpoint và hiểu mã phản hồi theo chính sách.

Ví dụ minh họa:

~~~text
GET /health/startup
GET /health/live
GET /health/ready
GET /health/dependencies
~~~

Ý nghĩa có thể được định nghĩa như sau:

| Endpoint | Phản hồi thành công khi | Không nên làm |
|---|---|---|
| /health/startup | Các bước khởi tạo bắt buộc đã hoàn tất | Chạy kiểm tra sâu lặp lại vào mọi dependency |
| /health/live | Tiến trình còn tiến triển, không bị treo nội bộ | Thất bại chỉ vì API ngoài hoặc database đang gián đoạn |
| /health/ready | Instance có thể nhận loại request được định tuyến đến nó | Yêu cầu mọi dependency phụ đều hoàn hảo |
| /health/dependencies | Trả trạng thái từng dependency, mức ảnh hưởng và thời điểm kiểm tra | Dùng một kết quả tổng hợp duy nhất làm lý do restart mọi instance |

Endpoint dependency health có thể chỉ dành cho hệ thống giám sát hoặc yêu cầu quyền truy cập nội bộ. Không nên để endpoint công khai tiết lộ hostname, tên database, phiên bản phần mềm, thông tin cấu hình hoặc chi tiết hạ tầng nhạy cảm.

### Ví dụ payload dependency health

~~~json
{
  "status": "degraded",
  "checkedAt": "2026-12-02T09:00:00Z",
  "dependencies": {
    "database": {
      "status": "healthy",
      "latencyMs": 18,
      "impact": "critical"
    },
    "recommendation-service": {
      "status": "unavailable",
      "impact": "optional",
      "fallback": "disabled"
    },
    "object-storage": {
      "status": "degraded",
      "latencyMs": 850,
      "impact": "optional"
    }
  }
}
~~~

Payload chỉ minh họa cấu trúc và không đại diện cho một chuẩn bắt buộc. Không đưa credential, connection string hoặc thông tin nội bộ nhạy cảm vào phản hồi. Hệ thống cần xác định rõ status theo từng dependency, thời điểm kiểm tra và ảnh hưởng đến tính năng.

### Cấu hình probe và ngưỡng

Khi cấu hình probe, cần xem xét:

- Initial delay hoặc cơ chế startup để tránh kiểm tra quá sớm.
- Period và timeout phù hợp với thời gian phản hồi bình thường.
- Failure threshold để tránh chuyển trạng thái vì một lỗi đơn lẻ.
- Success threshold nếu cần nhiều lần thành công liên tiếp trước khi đưa instance trở lại.
- Grace period khi startup hoặc shutdown.
- Tải phát sinh từ probe trên ứng dụng và dependency.
- Hành vi khi endpoint không truy cập được hoặc phản hồi không hợp lệ.

Không có một bộ ngưỡng phù hợp cho mọi dịch vụ. Cần đo startup, latency và mức biến động thực tế để chọn giá trị. Probe nên ngắn, ổn định và có timeout thấp hơn giới hạn chờ tổng thể của nền tảng.

## 9. Quan sát service health và dependency health

Một dashboard vận hành nên tách tín hiệu instance, service và dependency để người trực hiểu được mức ảnh hưởng.

### Instance-level signals

- Startup duration và startup failures.
- Liveness failures, restart count và exit reason.
- Readiness state và thời gian not ready.
- CPU, memory, file descriptor, thread và connection pool.
- Request concurrency và queue nội bộ.

### Service-level signals

- Request rate, error rate và latency percentile.
- Tỷ lệ request thành công theo endpoint hoặc nghiệp vụ.
- Throughput, saturation và backlog.
- Tỷ lệ instance ready, số replica khả dụng và phân bố theo zone.
- Synthetic transaction hoặc kiểm tra luồng đầu cuối.

### Dependency-level signals

- Availability, latency và error rate theo dependency.
- Timeout, retry, circuit breaker state và connection failures.
- Số connection đang dùng và số connection bị từ chối.
- Queue depth, consumer lag và tốc độ xử lý.
- Quota, rate limit, lỗi xác thực và trạng thái chứng thư.
- Thời điểm kiểm tra cuối cùng và độ mới của dữ liệu health.

Cần cảnh giác với dữ liệu health cũ. Nếu hệ thống giám sát không cập nhật được, trạng thái “healthy” từ lần kiểm tra trước có thể gây hiểu nhầm. Dashboard nên hiển thị timestamp và freshness; một tín hiệu quá cũ nên chuyển sang unknown thay vì tiếp tục coi là healthy.

### Alert theo tác động

Cảnh báo nên ưu tiên ảnh hưởng đến người dùng và nghiệp vụ. Một dependency optional có thể unavailable nhưng tỷ lệ request thành công vẫn ổn định nhờ fallback; đây có thể là cảnh báo cần xử lý nhưng không phải incident nghiêm trọng nhất. Ngược lại, database có latency tăng làm API vượt SLO dù mọi health endpoint vẫn trả 200; cần cảnh báo theo latency và error rate ở cấp service.

Không nên chỉ dựa vào health endpoint để đánh giá trải nghiệm người dùng. Health check thường là tín hiệu tổng quát và có thể không đại diện cho tất cả luồng nghiệp vụ. Kết hợp metrics, traces, logs và synthetic checks để hiểu tác động thực tế.

## 10. Readiness trong rollout và điều phối lưu lượng

Trong deployment, readiness là một trong các điều kiện để phiên bản mới nhận traffic. Quy trình thường diễn ra:

1. Tạo instance mới và chờ startup hoàn tất.
2. Kiểm tra readiness để xác nhận instance có thể nhận request.
3. Chỉ đăng ký instance ready vào backend hoặc endpoint phục vụ.
4. Theo dõi lỗi, latency và dependency health khi instance bắt đầu nhận traffic.
5. Nếu instance suy giảm, ngừng gửi request mới và cho các request đang chạy kết thúc theo chính sách.
6. Khi thay thế phiên bản cũ, thực hiện drain và graceful shutdown.

Một instance có thể đạt readiness nhưng vẫn cần được theo dõi sau khi nhận traffic. Readiness check có thể chỉ kiểm tra điều kiện cơ bản; tải thực tế mới bộc lộ vấn đề về connection pool, concurrency, cache hoặc dependency. Vì vậy, rollout nên tăng traffic theo từng bước và có checkpoint quan sát.

### Drain traffic và graceful shutdown

Khi instance cần dừng, nền tảng hoặc load balancer nên ngừng gửi request mới trước. Ứng dụng cần có thời gian xử lý request đang chạy, hoàn tất hoặc chuyển giao công việc nền và đóng connection một cách có kiểm soát.

Thứ tự thường gồm:

- Đánh dấu instance không còn nhận request mới.
- Chờ routing hoặc endpoint propagation cập nhật.
- Chờ request đang chạy hoàn tất trong giới hạn thời gian.
- Dừng nhận job mới và xử lý hoặc trả lại job chưa hoàn tất theo cơ chế queue.
- Đóng connection pool, flush dữ liệu cần thiết và kết thúc tiến trình.

Nếu chỉ gửi tín hiệu dừng ngay lập tức, request đang chạy có thể bị ngắt. Nếu readiness vẫn báo true trong lúc shutdown, load balancer có thể tiếp tục gửi request đến instance đang thoát. Trạng thái readiness và lifecycle cần phối hợp để quá trình thay phiên bản không làm mất yêu cầu.

## 11. Ví dụ: API vẫn sẵn sàng khi dịch vụ đề xuất bị lỗi

Một API catalog có ba dependency:

- Database chính lưu sản phẩm và giá.
- Recommendation service tạo danh sách sản phẩm gợi ý.
- Object storage cung cấp ảnh sản phẩm.

Hợp đồng API quy định dữ liệu sản phẩm và giá là bắt buộc. Gợi ý và ảnh có thể bị lược bỏ tạm thời; khi thiếu ảnh, API trả placeholder. Vì vậy, nhóm thiết kế chính sách:

| Thành phần | Dependency health | Readiness | Hành vi request |
|---|---|---|---|
| Database | Critical | Không đạt nếu không có đường phục vụ an toàn | Từ chối hoặc trả lỗi có kiểm soát cho request cần dữ liệu chính |
| Recommendation service | Optional | Có thể vẫn đạt | Bỏ phần gợi ý hoặc trả danh sách mặc định |
| Object storage | Optional với API catalog | Có thể vẫn đạt | Trả placeholder hoặc URL ảnh dự phòng |

Khi Recommendation service mất kết nối, endpoint dependency health báo unavailable, dashboard phát cảnh báo và circuit breaker ngừng gọi dịch vụ này trong thời gian ngắn. API catalog vẫn ready vì có thể trả dữ liệu sản phẩm chính xác. Tỷ lệ request thành công vẫn được theo dõi riêng cho endpoint có gợi ý và không có gợi ý.

Nếu database mất kết nối và cache không đủ điều kiện phục vụ, readiness chuyển not ready để load balancer ngừng gửi request mới đến instance đó. Liveness vẫn healthy nếu tiến trình không bị treo. Nhóm vận hành xử lý database mà không tạo restart storm trên toàn bộ API.

Ví dụ này cho thấy dependency health mô tả đầy đủ tình trạng các hệ thống phụ thuộc, còn readiness quyết định khả năng phục vụ an toàn của instance theo hợp đồng request.

## 12. Lỗi thường gặp và cách xử lý

| Lỗi thiết kế | Hậu quả | Cách cải thiện |
|---|---|---|
| Readiness yêu cầu mọi dependency đều healthy | Một dependency phụ lỗi làm toàn bộ instance bị loại khỏi traffic | Phân loại dependency theo ảnh hưởng đến request path |
| Liveness gọi database hoặc API ngoài | Dependency lỗi gây restart storm | Giữ liveness tập trung vào tiến trình và trạng thái nội bộ |
| Readiness chỉ kiểm tra cổng TCP | Instance nhận traffic trước khi ứng dụng sẵn sàng | Kiểm tra trạng thái ứng dụng và điều kiện phục vụ cần thiết |
| Probe gọi truy vấn nặng liên tục | Health check làm tăng tải dependency đang yếu | Dùng kiểm tra nhẹ, cache kết quả hợp lý và đặt chu kỳ phù hợp |
| Không có degraded mode | Một tính năng phụ lỗi làm hỏng toàn bộ request | Thiết kế fallback và xác định giới hạn dữ liệu |
| Retry không giới hạn | Tăng tải, giữ thread và làm sự cố lan rộng | Timeout, retry budget, backoff và circuit breaker |
| Dashboard chỉ có một trạng thái xanh/đỏ | Không xác định được dependency hay tính năng nào bị ảnh hưởng | Tách instance, service và dependency health |
| Không kiểm tra sau khi chuyển traffic | Instance đạt readiness nhưng lỗi dưới tải thực | Canary, observation window và metric theo endpoint |
| Không drain trước khi dừng | Request đang chạy bị ngắt | Phối hợp readiness, routing và graceful shutdown |
| Dữ liệu health quá cũ vẫn được coi là healthy | Che giấu tình trạng mất khả năng quan sát | Hiển thị freshness và trạng thái unknown |

## 13. Checklist thiết kế và vận hành health

**Phân loại và hợp đồng phục vụ:**

- [ ] Lập danh sách dependency theo từng request path và chức năng.
- [ ] Xác định dependency critical, optional, asynchronous và supporting.
- [ ] Mô tả chức năng nào còn an toàn khi từng dependency suy giảm.
- [ ] Xác định trường hợp readiness phải fail và trường hợp degraded mode vẫn được phép.
- [ ] Không gộp mọi dependency health thành một tín hiệu restart.

**Probe và endpoint:**

- [ ] Startup check phản ánh quá trình khởi tạo bắt buộc.
- [ ] Liveness chỉ phát hiện lỗi nội bộ khiến tiến trình không thể tiến triển.
- [ ] Readiness phản ánh khả năng nhận request mới an toàn.
- [ ] Dependency health có trạng thái riêng, timestamp và mức ảnh hưởng.
- [ ] Probe có timeout, period và failure threshold phù hợp với dữ liệu đo.
- [ ] Probe nhẹ và không tạo tải đáng kể lên dependency.
- [ ] Endpoint không tiết lộ secret hoặc thông tin hạ tầng nhạy cảm.

**Khả năng phục hồi:**

- [ ] Timeout và deadline được đặt cho lời gọi dependency.
- [ ] Retry có giới hạn, backoff, jitter và kiểm tra idempotency.
- [ ] Circuit breaker và bulkhead được dùng ở các request path cần thiết.
- [ ] Fallback có giới hạn và không làm sai dữ liệu hoặc trạng thái nghiệp vụ.
- [ ] Có cơ chế ngăn restart storm và cascading failure.

**Rollout và quan sát:**

- [ ] Instance chỉ nhận traffic sau khi đạt readiness.
- [ ] Theo dõi lỗi, latency và nghiệp vụ sau khi chuyển traffic.
- [ ] Có thể drain traffic và graceful shutdown.
- [ ] Dashboard tách instance, service và dependency health.
- [ ] Dữ liệu health có timestamp và freshness.
- [ ] Cảnh báo dựa trên tác động người dùng và SLO, không chỉ mã phản hồi của probe.
- [ ] Có runbook xác định dependency lỗi, phạm vi ảnh hưởng và hành động phục hồi.

## 14. Kết nối với chiến lược triển khai và độ tin cậy

Readiness và dependency health là hai tín hiệu bổ trợ nhau trong toàn bộ vòng đời triển khai. Readiness giúp điều phối traffic đến những instance có thể phục vụ; dependency health giúp nhóm hiểu các hệ thống phụ thuộc, nhận diện degraded mode và điều tra nguyên nhân. Liveness giúp phát hiện tiến trình bị treo, còn startup check bảo vệ giai đoạn khởi tạo.

Khi triển khai phiên bản mới, cần xác minh startup, readiness và hành vi dưới traffic thực tế. Khi dependency suy giảm, ứng dụng cần quyết định rõ chức năng nào tiếp tục, chức năng nào tạm dừng và khi nào instance phải rời khỏi routing. Khi dừng phiên bản cũ, readiness cần phối hợp với drain và graceful shutdown để không nhận thêm request mới trong lúc kết thúc.

Thiết kế các tín hiệu này theo đúng mục đích giúp tránh hai thái cực: tiếp tục gửi traffic đến instance không thể phục vụ, hoặc loại bỏ toàn bộ instance chỉ vì một dependency phụ đang lỗi. Nhóm vận hành có thể đưa ra quyết định dựa trên khả năng phục vụ thực tế, mức ảnh hưởng đến người dùng và bằng chứng sức khỏe ở từng lớp của hệ thống.
