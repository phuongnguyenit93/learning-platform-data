# Khởi động và sức khỏe

## Thiết kế kiểm tra sức khỏe theo mục đích sử dụng

Health check là phép kiểm tra có thể lặp lại để xác định một tiến trình hoặc instance có đáp ứng được một mục đích vận hành cụ thể hay không. Một ứng dụng có thể đã chạy nhưng chưa khởi tạo xong; có thể đã khởi tạo nhưng chưa sẵn sàng nhận request; hoặc có thể đang phục vụ bình thường dù một dịch vụ tùy chọn tạm thời gặp lỗi. Vì vậy, không nên dùng một phép kiểm tra duy nhất để đại diện cho mọi trạng thái.

Thiết kế health check tốt bắt đầu từ câu hỏi: hệ thống cần đưa ra quyết định nào dựa trên kết quả kiểm tra? Bộ điều phối có nên khởi động lại tiến trình, load balancer có nên gửi traffic đến instance, hay nhóm vận hành chỉ cần biết một dependency đang suy giảm? Mỗi quyết định cần một tín hiệu riêng với điều kiện thành công, ngưỡng và hành động phù hợp.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, health check là cơ chế xác minh trạng thái khởi động và khả năng phục vụ của phiên bản mới trước, trong và sau rollout. Các tín hiệu này giúp bộ điều phối quản lý vòng đời instance, định tuyến traffic và phát hiện lỗi sớm mà không tạo ra vòng lặp restart hoặc loại bỏ traffic ngoài ý muốn.

### 1. Xác định mục đích trước khi chọn phép kiểm tra

Một health check chỉ hữu ích khi kết quả của nó dẫn đến hành động rõ ràng. Hãy phân biệt ít nhất bốn mục đích:

- **Kiểm tra khởi động (startup):** ứng dụng đã hoàn tất các bước khởi tạo cần thiết và có thể chuyển sang giai đoạn phục vụ chưa?
- **Kiểm tra sống (liveness):** tiến trình còn hoạt động và có khả năng tiếp tục chạy không, hay đã bị treo hoặc rơi vào trạng thái không thể tự phục hồi?
- **Kiểm tra sẵn sàng (readiness):** instance có thể nhận và xử lý request mới một cách an toàn tại thời điểm này không?
- **Kiểm tra sức khỏe dependency:** database, broker, cache, API hoặc dịch vụ phụ trợ đang ở trạng thái nào?

Ba phép kiểm tra startup, liveness và readiness thường được bộ điều phối dùng để điều khiển vòng đời workload. Dependency health cung cấp thông tin chẩn đoán và có thể là một đầu vào của readiness khi dependency đó thực sự quyết định khả năng phục vụ.

| Mục đích | Câu hỏi | Khi thất bại nên làm gì? |
|---|---|---|
| Startup | Ứng dụng đã khởi tạo xong chưa? | Tiếp tục chờ trong giới hạn; nếu vượt giới hạn, coi lần khởi động thất bại và xử lý theo chính sách |
| Liveness | Tiến trình có còn khả năng hoạt động không? | Khởi động lại instance nếu lỗi kéo dài và restart có cơ hội phục hồi |
| Readiness | Instance có nên nhận request mới không? | Ngừng gửi traffic mới đến instance cho đến khi sẵn sàng trở lại |
| Dependency health | Dịch vụ phụ thuộc có đáp ứng được không? | Cảnh báo, ghi trạng thái suy giảm hoặc áp dụng hành vi dự phòng theo thiết kế |

Không nên để một endpoint trả về “healthy” chung chung rồi dùng cùng kết quả cho tất cả quyết định. Một tiến trình có thể sống nhưng chưa sẵn sàng; một instance có thể chưa sẵn sàng vì đang nạp cache nhưng không cần restart; một database có thể đang lỗi trong khi tiến trình ứng dụng vẫn hoạt động bình thường.

### 2. Startup check: phân biệt khởi động chậm với tiến trình bị lỗi

Một số ứng dụng cần nhiều thời gian để khởi tạo: nạp cấu hình, tải model, mở kết nối, dựng cache, kiểm tra schema, đăng ký service hoặc thực hiện warm-up. Nếu liveness bắt đầu kiểm tra quá sớm, bộ điều phối có thể kết luận ứng dụng bị treo và restart liên tục trước khi ứng dụng có cơ hội hoàn tất.

Startup check trả lời câu hỏi ứng dụng đã vượt qua giai đoạn khởi tạo cần thiết chưa. Trong Kubernetes, `startupProbe` cho phép dành một khoảng thời gian khởi động riêng; liveness và readiness probe chưa được thực thi cho đến khi startup probe thành công.

Startup check nên xác minh các điều kiện khởi tạo thực sự cần thiết, ví dụ:

- Cấu hình bắt buộc đã được đọc và xác thực.
- Runtime và các module cần thiết đã được nạp.
- Schema hoặc phiên bản dữ liệu đã đạt điều kiện tương thích đã định.
- Listener chính đã được tạo.
- Tài nguyên bắt buộc đã được khởi tạo.
- Ứng dụng đã sẵn sàng chuyển sang bước kiểm tra readiness.

Không nên bắt startup check chờ tất cả tác vụ nền hoặc dependency tùy chọn. Nếu một tác vụ warm-up không ảnh hưởng đến khả năng phục vụ, có thể để nó chạy nền và thể hiện trạng thái riêng. Nếu database bắt buộc phải truy cập để ứng dụng hoạt động, startup có thể kiểm tra khả năng khởi tạo kết nối; nhưng cần đặt timeout và giới hạn rõ ràng để lỗi dependency không khiến ứng dụng khởi động vô hạn.

Startup check không phải bộ đếm thời gian cố định. Nó cần phản ánh điều kiện khởi tạo đã hoàn tất. Một ứng dụng khởi động nhanh có thể đạt ngay; ứng dụng khởi động chậm có thể tiếp tục ở trạng thái starting trong cửa sổ cho phép.

### 3. Liveness check: chỉ restart khi tiến trình không thể tự phục hồi

Liveness check xác định tiến trình có còn hoạt động theo cách có thể tiếp tục phục vụ hay không. Mục tiêu là phát hiện trạng thái treo, deadlock, event loop bị khóa hoặc lỗi nội bộ khiến ứng dụng không thể tiến triển.

Một liveness check tốt thường:

- Rất nhẹ và chạy nhanh.
- Kiểm tra trạng thái nội bộ của tiến trình hoặc event loop.
- Không gọi chuỗi dependency bên ngoài.
- Không thực hiện truy vấn nặng hoặc thao tác có side effect.
- Chỉ thất bại khi restart thực sự là một biện pháp phục hồi hợp lý.

Ví dụ, một endpoint `/health/live` có thể trả thành công khi tiến trình HTTP vẫn xử lý được request kiểm tra và vòng lặp chính không bị kẹt. Nếu ứng dụng có watchdog nội bộ, endpoint có thể xác nhận watchdog vẫn nhận được heartbeat.

Không nên để liveness phụ thuộc trực tiếp vào database, Redis hoặc API bên ngoài. Nếu database gặp sự cố, mọi instance ứng dụng có thể đồng loạt fail liveness rồi restart. Điều này không sửa được database và còn làm mất các kết nối, cache cục bộ hoặc tiến trình đang phục hồi. Khi dependency trở lại, một đợt restart đồng loạt có thể tạo tải kết nối tăng đột biến.

Nếu tiến trình vẫn hoạt động nhưng không thể phục vụ vì dependency bị lỗi, readiness nên phản ánh điều đó. Liveness chỉ nên thất bại khi bản thân tiến trình bị kẹt hoặc ở trạng thái không thể phục hồi bằng cách chờ hay retry có giới hạn.

### 4. Readiness check: quyết định instance có nhận traffic hay không

Readiness check trả lời liệu instance có thể nhận request mới và xử lý chúng theo hợp đồng dịch vụ hay không. Kết quả thường được dùng bởi load balancer hoặc bộ điều phối để thêm hoặc loại instance khỏi tập endpoint nhận traffic.

Readiness có thể kiểm tra:

- Ứng dụng đã hoàn tất startup.
- Listener và router đã sẵn sàng.
- Cấu hình bắt buộc có hiệu lực.
- Các dependency cốt lõi đang truy cập được nếu thiếu chúng ứng dụng không thể phục vụ.
- Connection pool hoặc tài nguyên quan trọng đã sẵn sàng.
- Instance không trong giai đoạn shutdown, drain hoặc bảo trì.
- Phiên bản schema và giao thức tương thích với luồng request hiện tại.

Khi readiness thất bại, hành động thông thường là ngừng gửi request mới đến instance, không restart nó. Khi điều kiện được khôi phục, instance có thể trở lại nhận traffic. Đây là điểm khác biệt quan trọng với liveness.

Readiness cần phản ánh khả năng phục vụ của instance, không phải sức khỏe tổng thể của mọi hệ thống trong tổ chức. Nếu một dịch vụ phân tích hoặc email tùy chọn tạm thời lỗi nhưng API vẫn có thể xử lý giao dịch cốt lõi, readiness không nhất thiết phải thất bại. Ứng dụng có thể ghi trạng thái degraded riêng và đưa tác vụ phụ vào queue để xử lý sau.

Ngược lại, nếu database chính không thể truy cập và API không thể hoàn thành bất kỳ thao tác cốt lõi nào, instance có thể không sẵn sàng. Cần cân nhắc cách xử lý khi dependency dùng chung bị lỗi: nếu tất cả instance cùng fail readiness, traffic có thể bị ngừng hoàn toàn. Đây có thể là hành vi đúng khi không thể phục vụ an toàn, nhưng cần được thiết kế có chủ đích và kết hợp cảnh báo ở cấp dependency.

### 5. Dependency health: quan sát riêng từng dịch vụ phụ thuộc

Dependency health cung cấp trạng thái của từng dependency để nhóm vận hành biết lỗi nằm ở đâu. Một endpoint tổng hợp có thể trả trạng thái database, cache, broker và API bên ngoài, nhưng không nên mặc định rằng tất cả trạng thái đó đều quyết định liveness hoặc readiness.

Ví dụ một báo cáo nội bộ:

~~~json
{
  "status": "degraded",
  "dependencies": {
    "database": "healthy",
    "cache": "healthy",
    "message_broker": "unavailable",
    "payment_api": "healthy"
  }
}
~~~

Đây là dữ liệu minh họa; endpoint thực tế cần tránh trả hostname nội bộ, credential, query, stack trace hoặc thông tin có thể hỗ trợ tấn công. Có thể chỉ hiển thị trạng thái và mã lỗi tổng quát cho người có quyền.

Dependency check nên có timeout, giới hạn tần suất và tránh tạo tải đáng kể. Nếu mọi instance cùng gọi một health endpoint của dependency mỗi giây, chính hệ thống kiểm tra có thể làm dependency quá tải khi đang gặp sự cố. Có thể dùng cache ngắn, jitter, circuit breaker và một probe tập trung để thu thập trạng thái.

Nếu dependency health được dùng làm đầu vào readiness, chỉ nên đưa dependency bắt buộc cho khả năng phục vụ vào phép tính. Với dependency tùy chọn, ghi trạng thái degraded và cảnh báo riêng thường phù hợp hơn.

### 6. Chọn kiểu probe phù hợp

Bộ điều phối thường hỗ trợ một số cách thực hiện health check. Mỗi kiểu có phạm vi xác minh khác nhau:

| Kiểu probe | Cách kiểm tra | Có thể xác nhận | Giới hạn |
|---|---|---|---|
| HTTP/HTTPS | Gửi request đến endpoint và đọc status code | Ứng dụng xử lý được request HTTP, endpoint có thể kiểm tra trạng thái nội bộ | Endpoint quá nông hoặc quá nặng đều gây kết quả sai lệch |
| TCP socket | Thử mở kết nối đến port | Có tiến trình đang lắng nghe trên port | Không chứng minh ứng dụng xử lý request, TLS hoặc xác thực được |
| Exec/command | Chạy lệnh bên trong container/host | Điều kiện cụ thể trong filesystem hoặc trạng thái process | Tốn tài nguyên, phụ thuộc command và môi trường; dễ kiểm tra sai tiến trình |
| gRPC health | Gọi giao thức health checking của gRPC | Service báo trạng thái theo chuẩn gRPC health | Cần service triển khai đúng health protocol và cấu hình probe tương ứng |

**HTTP probe** phù hợp với web app và API. Endpoint cần trả status code được nền tảng quy định là thành công (thường là 2xx; một số nền tảng chấp nhận thêm 3xx); các mã còn lại được xem là thất bại theo quy tắc probe. Với HTTPS, cần kiểm tra cấu hình chứng chỉ và hành vi probe của nền tảng. Endpoint không nên thực hiện công việc nặng hoặc truy vấn dữ liệu lớn.

**TCP probe** hữu ích khi ứng dụng không có HTTP endpoint, ví dụ một broker hoặc dịch vụ TCP thuần. Tuy nhiên, một port mở chỉ chứng minh socket đang lắng nghe; tiến trình có thể vẫn không xử lý được giao thức hoặc không xác thực được.

**Exec probe** có thể kiểm tra file pid, socket, trạng thái worker hoặc một lệnh health nội bộ. Cần bảo đảm lệnh kết thúc nhanh, có exit code rõ ràng và không tạo tác động. Một shell script phức tạp có thể thất bại vì thiếu binary trong image tối giản, quyền filesystem hoặc khác biệt môi trường.

**gRPC health check** phù hợp dịch vụ gRPC triển khai health checking protocol. Có thể báo trạng thái cho toàn bộ server hoặc từng service. Cần phân biệt server process còn sống với service cụ thể đã sẵn sàng.

Hãy chọn phép kiểm tra nhỏ nhất nhưng đủ chứng minh điều kiện cần. Không dùng TCP probe thay cho kiểm tra nghiệp vụ nếu quyết định cần biết instance có xử lý được request thật hay không.

### 7. Thiết kế endpoint health rõ ràng và an toàn

Nếu ứng dụng cung cấp endpoint HTTP, nên phân chia theo mục đích thay vì dùng một endpoint chung:

| Endpoint ví dụ | Mục đích | Nội dung nên kiểm tra |
|---|---|---|
| `/health/startup` | Xác nhận hoàn tất khởi tạo | Cấu hình bắt buộc, module và tài nguyên khởi tạo |
| `/health/live` | Xác nhận tiến trình còn hoạt động | Event loop, watchdog hoặc trạng thái nội bộ tối thiểu |
| `/health/ready` | Xác nhận có thể nhận traffic | Listener, trạng thái shutdown và dependency cốt lõi |
| `/health/dependencies` | Chẩn đoán dependency | Trạng thái riêng của database, cache, broker và API |

Tên endpoint là quy ước minh họa; có thể chọn tên khác miễn là ý nghĩa nhất quán và cấu hình probe trỏ đúng nơi.

Một endpoint health nên:

- Trả lời nhanh và có timeout thấp.
- Không tạo dữ liệu nghiệp vụ hoặc gửi thông điệp thật.
- Không trả secret, token, connection string, stack trace hoặc chi tiết nội bộ nhạy cảm.
- Không cần quyền quản trị rộng để gọi.
- Có thể được truy cập từ probe hoặc load balancer theo network policy đã định.
- Có định dạng ổn định để automation phân tích.
- Không làm lộ thông tin về phiên bản hoặc cấu hình nếu endpoint công khai không cần cung cấp.

Endpoint nội bộ chi tiết có thể yêu cầu xác thực hoặc chỉ mở trong network quản trị. Endpoint công khai nên trả thông tin tối thiểu. Không nên dùng một endpoint công khai để liệt kê tất cả dependency và cấu hình nội bộ.

### 8. Thiết lập chu kỳ, timeout và ngưỡng probe

Một phép kiểm tra đúng nhưng cấu hình thời gian không phù hợp vẫn có thể gây restart hoặc loại traffic sai. Các tham số quan trọng gồm:

- **Initial delay:** thời gian chờ trước lần probe đầu tiên, nếu nền tảng dùng tham số này.
- **Period:** khoảng thời gian giữa các lần kiểm tra.
- **Timeout:** thời gian tối đa chờ một lần kiểm tra.
- **Failure threshold:** số lần thất bại liên tiếp trước khi kết luận không đạt.
- **Success threshold:** số lần thành công liên tiếp cần có để phục hồi trạng thái, nếu nền tảng hỗ trợ.
- **Startup budget:** tổng thời gian cho phép startup probe thất bại trước khi coi khởi động không thành công.

Ví dụ cấu hình khái niệm cho một ứng dụng HTTP:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36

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
  successThreshold: 2
~~~

Đây là ví dụ Kubernetes để minh họa cách tách mục đích; giá trị thực tế phải dựa trên thời gian startup, độ trễ và SLO của ứng dụng. Với startup probe trên, failure threshold và period cho một cửa sổ chờ xấp xỉ ba phút, cộng thêm thời gian timeout và lịch thực thi thực tế. Không nên sao chép nguyên các con số này cho mọi workload.

Khi đặt tham số:

1. Đo thời gian khởi động bình thường và ở điều kiện xấu nhưng vẫn hợp lệ.
2. Chọn timeout lớn hơn độ trễ bình thường của chính endpoint probe, nhưng đủ thấp để phát hiện treo.
3. Chọn period sao cho phát hiện đủ nhanh mà không tạo tải không cần thiết.
4. Dùng failure threshold để tránh một lỗi ngắn gây thay đổi trạng thái ngay lập tức.
5. Chọn success threshold phù hợp để instance không dao động liên tục giữa ready và not ready.
6. Kiểm tra tổng thời gian phát hiện và hành động có phù hợp mục tiêu phục hồi hay không.

Một probe chạy quá thường xuyên có thể tạo tải lên ứng dụng và dependency. Probe chạy quá thưa có thể làm chậm phát hiện lỗi. Timeout quá thấp gây false positive khi hệ thống chịu tải; timeout quá cao kéo dài thời gian phát hiện lỗi. Cần đo thực tế và điều chỉnh dựa trên dữ liệu vận hành.

### 9. Tránh false positive và false negative

**False positive** xảy ra khi probe báo lỗi dù ứng dụng vẫn có thể phục vụ. Nguyên nhân có thể là timeout quá ngắn, endpoint phụ thuộc vào một dịch vụ tùy chọn, probe bị nghẽn bởi tải hoặc kiểm tra quá phức tạp.

**False negative** xảy ra khi probe báo thành công dù ứng dụng thực tế không phục vụ được. Ví dụ, endpoint chỉ kiểm tra tiến trình HTTP còn sống nhưng request nghiệp vụ không thể kết nối database; hoặc TCP port mở nhưng worker xử lý request đã bị treo.

Để giảm cả hai loại:

- Đặt mỗi probe đúng mục đích và chỉ kiểm tra điều kiện liên quan.
- Đo endpoint probe dưới tải đại diện.
- Không dùng liveness để kiểm tra dependency bên ngoài.
- Dùng readiness để kiểm tra điều kiện phục vụ thực sự cần thiết.
- Bổ sung smoke test nghiệp vụ ở pipeline hoặc sau rollout thay vì nhồi tất cả vào probe tần suất cao.
- Theo dõi số lần probe thất bại, thời gian phản hồi và số lần restart/loại endpoint.
- Thử tình huống dependency lỗi, startup chậm và shutdown trong kiểm thử.

Health check là tín hiệu vận hành, không thay thế monitoring, alerting hoặc synthetic test. Một endpoint có thể luôn trả thành công trong khi latency p99 tăng cao hoặc tỷ lệ giao dịch nghiệp vụ giảm. Cần kết hợp health check với metric và kiểm tra từ góc nhìn người dùng.

### 10. Tích hợp health check với rollout và traffic management

Trong rolling update, bộ điều phối thường chờ instance mới đạt readiness trước khi tiếp tục thay instance cũ. Nếu readiness được thiết kế đúng, traffic chỉ được gửi đến phiên bản mới sau khi nó sẵn sàng.

Trong blue-green hoặc canary, readiness giúp xác nhận instance mới có thể phục vụ; metric và smoke test giúp xác minh chất lượng dưới traffic thực tế. Không nên coi readiness pass là đủ để tăng traffic lên 100%. Readiness chủ yếu cho biết instance có thể nhận request; nó không chứng minh mọi luồng nghiệp vụ và hiệu năng đều đạt SLO.

Một luồng triển khai có thể gồm:

1. Tạo instance mới.
2. Chờ startup probe thành công.
3. Chờ readiness probe thành công liên tiếp theo ngưỡng.
4. Gửi một phần traffic hoặc chạy smoke test có kiểm soát.
5. Theo dõi lỗi, latency, saturation và chỉ số nghiệp vụ.
6. Tăng traffic nếu đạt ngưỡng; dừng hoặc chuyển traffic về phiên bản ổn định nếu không đạt.
7. Khi dừng hoặc thay thế instance cũ, chuyển sang trạng thái draining và ngừng nhận request mới.

Khi shutdown, ứng dụng nên làm readiness thất bại trước hoặc đồng thời với quá trình drain để load balancer ngừng gửi request mới. Sau đó, tiến trình hoàn tất request đang xử lý trong thời hạn cho phép, đóng kết nối và dừng worker an toàn. Nếu liveness vẫn chạy trong giai đoạn shutdown, cần cấu hình để nó không hiểu quá trình dừng có kiểm soát là một lỗi cần restart.

### 11. Ví dụ thiết kế cho orders-api

Giả sử `orders-api` cần khoảng 45 giây để nạp cấu hình, khởi tạo connection pool và đăng ký route. Ứng dụng dùng PostgreSQL để lưu đơn hàng, Redis để cache và một dịch vụ email tùy chọn.

**Startup:** endpoint `/health/startup` chỉ trả thành công sau khi cấu hình bắt buộc hợp lệ, route đã được đăng ký và connection pool đã hoàn tất khởi tạo. Nếu startup kéo dài hơn ngân sách đã định, bộ điều phối đánh dấu lần khởi động thất bại để nhóm điều tra log.

**Liveness:** endpoint `/health/live` xác nhận event loop và tiến trình chính vẫn phản hồi. Nó không gọi PostgreSQL, Redis hoặc dịch vụ email. Nếu database mất kết nối, liveness vẫn có thể pass để tránh restart hàng loạt.

**Readiness:** endpoint `/health/ready` xác nhận ứng dụng đã khởi tạo xong, không trong quá trình shutdown và có thể truy cập database bằng pool đã thiết lập. Redis có thể được xem là tùy chọn nếu ứng dụng vẫn phục vụ được khi cache unavailable. Dịch vụ email không làm readiness fail vì tác vụ gửi email có thể được xếp hàng.

**Dependency health:** endpoint nội bộ hoặc metric riêng ghi nhận PostgreSQL, Redis và email service. Khi Redis lỗi, trạng thái có thể là degraded và cảnh báo được phát; khi PostgreSQL lỗi, readiness fail vì luồng ghi đơn hàng không thể phục vụ an toàn.

Sau khi instance mới pass startup và readiness, rollout bắt đầu chuyển traffic. Nhóm tiếp tục theo dõi tỷ lệ lỗi database, latency và tỷ lệ tạo đơn thành công. Nếu readiness pass nhưng giao dịch vẫn lỗi do một thay đổi schema, smoke test hoặc metric nghiệp vụ sẽ phát hiện vấn đề và rollout có thể dừng.

### 12. Các trạng thái trong vòng đời instance

Một instance có thể trải qua nhiều trạng thái. Tách rõ trạng thái giúp tránh hiểu nhầm kết quả probe:

| Trạng thái | Ý nghĩa | Hành động của nền tảng |
|---|---|---|
| Pending/Creating | Tài nguyên đang được tạo | Chưa gửi traffic |
| Starting | Tiến trình đã chạy nhưng startup chưa hoàn tất | Chờ startup probe trong ngân sách |
| Running, not ready | Tiến trình đang chạy nhưng chưa đủ điều kiện phục vụ | Không đưa vào endpoint nhận traffic |
| Ready | Đã khởi tạo và có thể nhận request | Có thể được đưa vào load balancing |
| Unready/Degraded | Không thể phục vụ một phần hoặc toàn bộ chức năng theo chính sách | Ngừng hoặc hạn chế traffic; phát cảnh báo |
| Terminating/Draining | Đang rời khỏi tập instance phục vụ | Ngừng nhận request mới, hoàn tất request hiện tại |
| Failed | Startup hoặc liveness thất bại vượt ngưỡng | Restart hoặc thay instance theo chính sách |

Tên trạng thái cụ thể khác nhau giữa Kubernetes, PaaS và load balancer. Bảng mô tả vòng đời khái niệm để nhóm thiết kế hành vi ứng dụng và quyết định định tuyến nhất quán.

### 13. Quan sát và bảo trì health check

Sau khi triển khai, cần theo dõi chính health check như một thành phần vận hành:

- Tỷ lệ startup thành công và phân bố thời gian startup.
- Tỷ lệ readiness fail theo instance, revision và dependency.
- Số lần liveness fail và restart theo cửa sổ thời gian.
- Độ trễ của endpoint probe và số timeout.
- Tỷ lệ instance ready so với tổng instance mong muốn.
- Thời gian từ khi deploy đến khi instance ready.
- Số lần traffic bị loại khỏi instance và thời gian phục hồi.
- Mối tương quan giữa probe fail, lỗi nghiệp vụ và dependency health.

Nếu một release làm thời gian startup tăng gấp đôi, đó có thể là dấu hiệu dependency mới hoặc bước khởi tạo nặng. Nếu readiness chập chờn khi tải cao, endpoint có thể đang tranh tài nguyên với request nghiệp vụ hoặc timeout quá thấp. Nếu liveness fail cùng lúc với database outage, probe có thể đang phụ thuộc sai vào database.

Khi thay đổi runtime, framework, cấu hình mạng hoặc cách quản lý dependency, cần xem lại probe. Một endpoint cũ có thể không còn phản ánh trạng thái ứng dụng sau khi kiến trúc thay đổi.

### 14. Những sai lầm thường gặp

**Dùng chung một endpoint cho startup, liveness và readiness.** Một tín hiệu không thể biểu đạt chính xác ba quyết định khác nhau. Tách endpoint hoặc ít nhất tách logic theo mục đích.

**Kiểm tra database trong liveness.** Database lỗi có thể khiến tất cả instance restart liên tục. Liveness nên kiểm tra khả năng tiến triển của tiến trình; readiness mới xét dependency bắt buộc đối với khả năng phục vụ.

**Dùng TCP probe và coi đó là bằng chứng ứng dụng khỏe.** Port mở không chứng minh TLS, authentication, giao thức hoặc logic nghiệp vụ hoạt động. Chọn HTTP, gRPC hoặc smoke test phù hợp với mục đích.

**Readiness quá nghiêm ngặt.** Đưa mọi dịch vụ tùy chọn vào readiness có thể loại toàn bộ instance khi một tính năng phụ gặp sự cố. Phân biệt hard dependency với soft dependency.

**Readiness quá nông.** Chỉ kiểm tra listener có thể bỏ sót việc ứng dụng không có quyền truy cập database hoặc chưa nạp cấu hình. Kiểm tra những điều kiện thật sự quyết định khả năng phục vụ.

**Probe quá nặng hoặc chạy quá thường xuyên.** Truy vấn lớn, gọi nhiều API hoặc quét toàn bộ dependency trong mỗi lần probe tạo tải và làm kết quả kém ổn định. Dùng kiểm tra nhẹ, cache hợp lý và kiểm tra sâu theo lịch hoặc bằng synthetic test.

**Không dành ngân sách cho startup.** Liveness bắt đầu quá sớm khiến ứng dụng khởi động chậm bị restart liên tục. Dùng startup probe hoặc cấu hình grace period phù hợp.

**Không thiết kế shutdown và drain.** Instance bị dừng khi còn request đang xử lý, gây lỗi một phần trong rollout. Cần chuyển readiness về false, ngừng nhận request mới và hoàn tất request hiện tại trong giới hạn.

**Coi health check là monitoring đầy đủ.** Probe pass không bảo đảm latency, throughput hoặc kết quả nghiệp vụ đạt yêu cầu. Kết hợp metric, log, trace và smoke test.

### 15. Danh sách kiểm tra thiết kế health check

Trước khi đưa probe vào production, nhóm nên xác nhận:

- [ ] Mỗi health check gắn với một quyết định cụ thể: startup, restart, routing hoặc chẩn đoán.
- [ ] Startup check phản ánh điều kiện khởi tạo và có ngân sách thời gian rõ ràng.
- [ ] Liveness chỉ phát hiện trạng thái tiến trình không thể tự phục hồi.
- [ ] Liveness không phụ thuộc trực tiếp vào database hoặc dịch vụ bên ngoài.
- [ ] Readiness kiểm tra các điều kiện thực sự cần để nhận request mới.
- [ ] Dependency tùy chọn có trạng thái degraded riêng và không tự động làm toàn bộ instance unready.
- [ ] Kiểu probe HTTP, TCP, exec hoặc gRPC phù hợp với giao thức và mục đích.
- [ ] Endpoint nhanh, ổn định, không có side effect và không làm lộ thông tin nhạy cảm.
- [ ] Period, timeout, failure threshold và success threshold được chọn dựa trên dữ liệu đo.
- [ ] Probe được kiểm thử khi startup chậm, dependency lỗi, tải cao và shutdown.
- [ ] Readiness được tích hợp với load balancer/rollout; liveness được tích hợp với restart policy.
- [ ] Ứng dụng hỗ trợ drain và graceful shutdown.
- [ ] Có metric cho probe latency, failure, restart và thời gian đến trạng thái ready.
- [ ] Smoke test và metric nghiệp vụ bổ sung cho health check ở các giai đoạn rollout.

### Kết luận

Thiết kế health check theo mục đích giúp nền tảng đưa ra đúng hành động cho từng trạng thái của ứng dụng. Startup xác nhận quá trình khởi tạo đã hoàn tất; liveness chỉ ra tiến trình cần được phục hồi bằng restart; readiness quyết định instance có nhận traffic mới hay không; dependency health giúp chẩn đoán các dịch vụ phụ trợ. Khi chọn đúng kiểu probe, đặt timeout và ngưỡng dựa trên dữ liệu, tách dependency bắt buộc khỏi tùy chọn và kết hợp health check với rollout cùng monitoring, nhóm có thể phát hiện lỗi sớm mà không gây restart hoặc gián đoạn traffic không cần thiết.
