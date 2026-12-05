# Bật endpoint shutdown có chủ đích và kiểm tra giới hạn hỗ trợ

Endpoint `shutdown` của Spring Boot Actuator là thao tác quản trị làm đóng ứng dụng. Nó khác health, metrics hoặc startup snapshot: gọi đúng request có thể khiến instance đang phục vụ ngừng hoạt động.

Trong chương **Vòng đời vận hành**, bài học này giải thích cách quyết định bật endpoint, cấu hình theo phiên bản, kiểm tra giới hạn hỗ trợ và xác minh quá trình dừng. Ví dụ lấy Spring Boot 3.5 làm mốc; chỉ thực hành request shutdown trên instance kiểm thử có thể dừng.

## 1. Xác định lý do cần endpoint

Một công cụ quản trị nội bộ hoặc môi trường kiểm thử có thể cần lệnh HTTP dừng instance. Khi nền tảng đã có cơ chế dừng tiến trình/container chuẩn, cần đánh giá endpoint có bổ sung giá trị hay chỉ tạo thêm một đường điều khiển lifecycle.

Trước khi bật, xác định:

- Ai được phép gọi?
- Target là một instance cụ thể hay địa chỉ cân bằng tải?
- Ai ngừng cấp lưu lượng?
- Công việc đang chạy được xử lý thế nào?
- Sau khi dừng, ai khởi động lại?
- Bằng chứng nào xác nhận đã dừng đúng instance?

Không bật chỉ vì đã dùng các endpoint Actuator khác. Shutdown được tắt theo mặc định và tài liệu Boot nêu giới hạn **chỉ hoạt động với jar packaging**. Xem [Actuator: danh sách endpoint](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

## 2. Hiểu chính xác tác động

```mermaid
sequenceDiagram
    participant Operator as Công cụ vận hành
    participant Security as Kiểm soát truy cập
    participant Endpoint as Shutdown endpoint
    participant Context as ApplicationContext
    Operator->>Security: POST tới target đã chọn
    Security->>Endpoint: Cho phép request hợp lệ
    Endpoint-->>Operator: Phản hồi yêu cầu shutdown
    Endpoint->>Context: Khởi phát đóng context
    Context->>Context: Dừng thành phần và giải phóng tài nguyên
```

Ở Boot 3.5, endpoint khởi phát đóng ConfigurableApplicationContext trên một luồng riêng. Nó không phải API gọi trực tiếp System.exit với mã thoát do người gọi cung cấp. Xem [mã nguồn ShutdownEndpoint](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator/src/main/java/org/springframework/boot/actuate/context/ShutdownEndpoint.java).

Cần phân biệt:

| Kết quả | Bằng chứng |
|---|---|
| Request được chấp nhận | HTTP response |
| Spring context đã đóng | Log vòng đời, callback và tài nguyên đã giải phóng |
| Tiến trình đã kết thúc | Trạng thái PID/container từ nền tảng |
| Dịch vụ tiếp tục phục vụ | Routing, replica khác hoặc instance mới |

Response thành công không chứng minh ngay mọi kết quả. Thread không do Spring quản lý có thể còn giữ JVM sống; supervisor có thể tạo tiến trình mới; load balancer có thể chuyển request kiểm tra sang replica khác.

Đóng context giải phóng tài nguyên mà context quản lý theo vòng đời của nó. Tài nguyên tự tạo ngoài cơ chế quản lý cần ứng dụng xử lý đúng. Xem [ConfigurableApplicationContext.close](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/ConfigurableApplicationContext.html#close()).

## 3. Kiểm tra phạm vi hỗ trợ trước cấu hình

| Mô hình chạy | Cách đánh giá |
|---|---|
| Executable jar với embedded web server | Mô hình phù hợp để thực hành và kiểm chứng |
| WAR trong servlet container ngoài | Không thuộc giới hạn hỗ trợ jar packaging đã nêu |
| Chạy trực tiếp từ IDE | Hữu ích để thử, chưa thay kiểm chứng artifact triển khai |
| Nhiều ứng dụng chung JVM/container ngoài | Không coi đóng một context là quyền dừng toàn bộ môi trường |
| Native executable hoặc cách đóng gói khác | Đối chiếu phiên bản và kiểm thử riêng; không suy từ jar |

Cần biết artifact thực tế. Dự án chạy bằng java -jar trong phòng thử nhưng được đóng WAR ở môi trường khác không có cùng điều kiện.

Bật thuộc tính không mở rộng phạm vi hỗ trợ. Nếu mô hình không phù hợp, sử dụng quản lý lifecycle của nền tảng; không tạo controller gọi shutdown tùy tiện để lách giới hạn.

## 4. Ba lớp để endpoint khả dụng

Endpoint HTTP cần vượt qua:

1. **Access/enablement:** operation được cho phép theo phiên bản Boot.
2. **Exposure:** ID shutdown được công bố trên HTTP.
3. **Security và mạng:** danh tính, quyền, CSRF, route và kết nối phù hợp.

Trong Boot 3.5:

```yaml
management:
  endpoint:
    shutdown:
      access: unrestricted
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

Unrestricted ở đây là mức access của **Actuator operation**. Nó không có nghĩa nên cho người vô danh gọi shutdown. Lớp HTTP security vẫn cần giới hạn người được phép.

Những điểm dễ nhầm:

- Chỉ thêm shutdown vào include chưa đủ nếu access vẫn none.
- Read-only không đủ vì shutdown là write operation.
- Global max-permitted có thể tiếp tục giới hạn endpoint.
- Exclude có thể loại endpoint dù include có shutdown.
- Route tại proxy không tự tạo bean endpoint.

Auto-configuration chỉ tạo endpoint khi điều kiện khả dụng thỏa mãn; xem [ShutdownEndpointAutoConfiguration](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/context/ShutdownEndpointAutoConfiguration.java).

### Khác biệt với tài liệu cũ

Spring Boot 3.3 dùng ví dụ:

```yaml
management:
  endpoint:
    shutdown:
      enabled: true
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

Đây là tham chiếu cho dòng cũ, không phải khối cần cộng thêm vào ví dụ Boot 3.5. Khi nâng cấp, đọc tài liệu đúng phiên bản thay vì thử nhiều thuộc tính rồi không biết cái nào có hiệu lực. Xem [Boot 3.3: Enabling Endpoints](https://docs.spring.io/spring-boot/3.3/reference/actuator/endpoints.html#actuator.endpoints.enabling).

## 5. Bật giới hạn trong profile thực hành

Với executable jar chạy trực tiếp trên host, có thể dùng profile ops-lab:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  server:
    port: 8081
    address: 127.0.0.1
  endpoint:
    shutdown:
      access: unrestricted
  endpoints:
    web:
      exposure:
        include: health,shutdown
```

Điều kiện của ví dụ:

- Chỉ kích hoạt profile cho bài thực hành.
- Ứng dụng chạy trực tiếp trên máy cục bộ.
- Management port khác cổng nghiệp vụ để có thể bind address riêng.
- Loopback chỉ nhận kết nối trong môi trường cục bộ; cần thiết kế khác nếu công cụ ở máy/container khác.
- Spring Security, nếu có, tiếp tục áp dụng quy tắc của ứng dụng.

Endpoint ví dụ là http://127.0.0.1:8081/actuator/shutdown. Dừng qua management port sẽ đóng ứng dụng, không chỉ đóng cổng 8081.

Cổng, address và đường dẫn quản trị được mô tả trong [Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

Các đoạn YAML là các lựa chọn cần hợp nhất vào cấu hình hiện có, không chép nhiều khóa management hoặc spring trùng cấp vào cùng tệp.

### Khôi phục chính sách không cho shutdown

Sau phòng thử, bỏ profile và xác minh cấu hình nền không cho phép endpoint. Một chính sách rõ ràng cho Boot 3.5:

```yaml
management:
  endpoint:
    shutdown:
      access: none
  endpoints:
    web:
      exposure:
        include: health
```

Endpoint khác trong include phải theo nhu cầu thực tế. Không mở toàn bộ endpoint chỉ để tránh quản lý danh sách này.

## 6. HTTP method và response

API dùng:

```http
POST /actuator/shutdown
```

Response thường có dạng:

```json
{
  "message": "Shutting down, bye..."
}
```

Không dùng GET làm lệnh shutdown. Endpoint cũng không có GET dry-run để thử đóng ứng dụng mà không thực hiện.

GET bị 404 hoặc 405 không chứng minh chính sách shutdown đã đúng. Access, security và route có thể quyết định lỗi trước operation. Hợp đồng method và response nằm tại [Shutdown endpoint REST API](https://docs.spring.io/spring-boot/3.5/api/rest/actuator/shutdown.html).

Không so sánh chính xác chuỗi message rồi kết luận tiến trình đã thoát. Phải xác minh trạng thái sau response.

## 7. Xác thực, quyền và CSRF

Một ma trận quyền có thể là:

| Danh tính | Quyền |
|---|---|
| Người đọc chẩn đoán | Đọc endpoint được cấp; không shutdown |
| Hệ thống giám sát | Đọc health/metrics; không shutdown |
| Công cụ lifecycle được chỉ định | POST shutdown trong phạm vi instance được giao |
| Người dùng ứng dụng | Không truy cập chức năng shutdown |

Quyền đọc metrics không nên mặc nhiên bao gồm quyền dừng tiến trình.

Với truy cập từ xa, chọn cơ chế được hệ thống quản lý: tài khoản máy, token, mTLS, gateway và mạng quản trị. Không đặt mật khẩu thật trong script chia sẻ, URL hoặc log. Dùng TLS phù hợp khi truyền thông tin xác thực qua mạng.

Nếu ứng dụng tự khai báo SecurityFilterChain, phải quản lý cả Actuator và phần còn lại của ứng dụng. Không giả định auto-configuration tiếp tục bảo vệ những route chưa được viết.

### POST có thể bị CSRF chặn

Spring Security bảo vệ các HTTP method không an toàn như POST theo mặc định. Health GET thành công không suy ra shutdown POST thành công.

Khi gặp 403, kiểm tra:

1. Danh tính đã được xác thực chưa.
2. Có quyền gọi operation không.
3. Request có đáp ứng CSRF theo mô hình ứng dụng không.
4. Proxy/gateway có chặn không.

Không tắt CSRF toàn ứng dụng để làm ví dụ chạy được. Nếu API quản trị máy có cơ chế bảo vệ riêng, ngoại lệ cần được thiết kế đúng phạm vi và có biện pháp thay thế. Xem [Spring Security: CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html).

Một security chain chỉ bảo vệ Actuator nhưng bỏ quên phần còn lại của ứng dụng chưa phải cấu hình hoàn chỉnh.

## 8. Endpoint khác graceful shutdown

Ba khái niệm:

- **Shutdown endpoint:** yêu cầu đóng context qua Actuator.
- **Graceful shutdown:** hành vi dừng web server có thời gian cho xử lý đang diễn ra.
- **Termination của nền tảng:** quy trình quản lý tiến trình, lưu lượng và thời hạn kết thúc.

Có thể dùng graceful shutdown khi endpoint shutdown vẫn tắt. Một cơ chế dừng hợp lệ từ nền tảng cũng có thể đưa ứng dụng vào quy trình đóng bình thường.

Cấu hình explicit:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
```

Boot 3.5 hỗ trợ graceful shutdown với những embedded web server được tài liệu liệt kê. Trong thời gian chờ, request hiện có được cho cơ hội hoàn tất và request mới bị từ chối theo cách phụ thuộc server. Không giả định tất cả server trả cùng mã 503.

Timeout-per-shutdown-phase áp dụng theo phase, không bảo đảm toàn bộ tiến trình luôn kết thúc trong đúng 20 giây. Xem [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

## 9. Giới hạn với công việc đang chạy

Graceful web shutdown không tự giải quyết mọi công việc:

| Công việc | Cần kiểm tra |
|---|---|
| HTTP request | Thời gian hoàn tất và timeout |
| Tác vụ async | Executor được quản lý, chính sách chờ |
| Message consumer | Ngừng nhận mới, hoàn tất hoặc trả lại message |
| Scheduled task | Dừng lịch và tác vụ đang chạy |
| Thread tự tạo | Cơ chế dừng và join |
| Transaction nghiệp vụ | Commit/rollback, retry và dữ liệu ngoài ứng dụng |
| Telemetry | Thời gian flush và giới hạn mất dữ liệu |

Thành phần async có thể cần SmartLifecycle để quản lý thứ tự dừng và callback hoàn tất. Phase và dependency phải được thiết kế; endpoint không đoán được nghiệp vụ còn đang làm gì. Xem [SmartLifecycle API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/context/SmartLifecycle.html).

Không giữ request vô hạn để tránh mất dữ liệu, cũng không giả định timeout tự rollback một giao dịch bên ngoài đã commit. Cần tính idempotent và hợp đồng phục hồi cho từng thao tác.

## 10. Kiểm chứng trên artifact thực tế

Dùng executable jar và một instance có thể dừng. Không thử trên dịch vụ đang dùng chung chỉ để xác nhận thuộc tính.

### Bước 1: ghi nhận trạng thái trước request

Ghi:

- Phiên bản Boot và artifact.
- Profile thực sự có hiệu lực.
- PID/instance và thời điểm bắt đầu.
- Cổng nghiệp vụ và quản trị.
- Chính sách restart tự động.
- Một API kiểm tra đơn giản.

Ví dụ khởi động trong lab:

```powershell
java -jar .\orders-service.jar --spring.profiles.active=ops-lab
```

Tên jar là minh họa, cần thay bằng artifact thực tế của dự án.

### Bước 2: kiểm tra đọc

Ở terminal khác, nếu health được cho phép:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8081/actuator/health'
```

Lệnh này chỉ xác nhận một đường truy cập quản trị hoạt động. Nó không chứng minh quyền shutdown.

### Bước 3: gửi một yêu cầu dừng

Trong lab cục bộ không yêu cầu xác thực:

```powershell
$result = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8081/actuator/shutdown'
$result
```

Nếu có xác thực hoặc CSRF, dùng cơ chế hợp lệ của môi trường. Không biến kết quả thử thành thành công giả bằng cách bỏ mọi lớp bảo vệ.

### Bước 4: kiểm tra sau response

Quan sát:

- Log bắt đầu và kết thúc dừng.
- API nghiệp vụ ngừng xử lý.
- Tài nguyên được giải phóng.
- PID cũ đã kết thúc hoặc container đã dừng.
- Các replica khác vẫn có khả năng phục vụ nếu thuộc bài thử.

Lỗi kết nối tới API chưa đủ chứng minh JVM đã thoát: server có thể đã dừng nhưng thread khác còn sống. Cần kiểm tra tiến trình từ nền tảng.

## 11. Thử giới hạn graceful bằng lưu lượng kiểm soát

Chọn API có thời gian xử lý hữu hạn đã biết trong lab. Không thêm một endpoint sleep tùy ý vào sản phẩm chỉ để thử shutdown.

### Request ngắn hơn khoảng chờ

1. Bắt đầu request khoảng 3 giây.
2. Khi request đang chạy, gửi shutdown.
3. Quan sát request có hoàn tất không.
4. Kiểm tra hành vi với request mới.
5. Đo thời gian tới khi tiến trình cũ kết thúc.

### Request dài hơn khoảng chờ

1. Dùng tác vụ vượt khoảng chờ đã cấu hình.
2. Gửi shutdown.
3. Quan sát timeout và trạng thái tác vụ.
4. Đối chiếu dữ liệu nghiệp vụ, không chỉ response client.
5. Xác định cách retry hoặc phục hồi.

Kết quả phụ thuộc server, kết nối giữ sống và lifecycle. Ghi điều kiện thử để so sánh được.

Kiểm tra cả deadline của nền tảng bên ngoài. Nếu tiến trình bị cưỡng bức kết thúc sớm hơn thời gian cần, cấu hình graceful bên trong không tự cấp thêm thời gian.

## 12. Nhiều replica và supervisor

### Gọi qua load balancer

Một lệnh qua địa chỉ dịch vụ có thể dừng một replica bất kỳ. Request kiểm tra tiếp theo sang replica khác khiến người vận hành tưởng shutdown thất bại.

Khi cần dừng một instance:

- Chọn danh tính và địa chỉ quản trị cụ thể theo cơ chế nền tảng.
- Đối chiếu target trước request.
- Theo dõi chính tiến trình đã chọn.
- Không lặp POST qua load balancer để “chắc chắn”, vì có thể dừng thêm replica.

### Tự khởi động lại

Supervisor có thể tạo tiến trình mới sau khi tiến trình cũ kết thúc. URL sống lại không chứng minh instance cũ chưa dừng.

Đối chiếu PID, start time, container ID hoặc run ID được hệ thống quản lý. Phân biệt dừng một tiến trình với thay đổi số replica mong muốn.

Endpoint không thay API scale, deployment hoặc service management.

### Ngừng cấp lưu lượng

Khi cần giảm gián đoạn, nền tảng phải ngừng chuyển request mới và xử lý thời gian lan truyền route. Endpoint không tự biết mọi load balancer, DNS cache và consumer ngoài ứng dụng.

Shutdown thành công không tự chứng minh lưu lượng đã được drain ở mọi lớp.

## 13. Timeout và mất response

Client timeout có thể xảy ra sau khi server đã bắt đầu đóng context. Không kết luận chưa dừng chỉ vì không nhận được message.

Trước khi retry:

1. Kiểm tra PID/instance.
2. Xem log quản trị và lifecycle.
3. Kiểm tra supervisor có tạo instance mới không.
4. Xác định request trước đi tới target nào.
5. Chọn bước tiếp theo dựa trên trạng thái thật.

Retry qua địa chỉ cân bằng tải hoặc địa chỉ đã được tái sử dụng có thể dừng một instance khác. Công cụ vận hành cần xử lý trạng thái không rõ ràng, không chỉ lặp POST cho tới 200.

Endpoint không cung cấp lịch sử shutdown bền vững. Nếu cần truy vết, ghi audit ngoài tiến trình hoặc qua nền tảng theo quy trình hiện có.

## 14. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra |
|---|---|
| 404 | Access/enablement, exposure, path, cổng, artifact và profile |
| 401 | Danh tính hoặc credential |
| 403 | Role, CSRF, gateway hoặc policy |
| 405 | Method hoặc write operation bị giới hạn |
| 200 nhưng API vẫn chạy | Nhầm instance, replica khác hoặc chưa dừng xong |
| Cổng đóng nhưng JVM còn sống | Thread/worker ngoài quản lý, lifecycle chưa xong |
| Dừng rồi URL sống lại | Supervisor/nền tảng tạo instance mới |
| Request đang chạy bị cắt | Graceful setting, timeout, deadline ngoài, lỗi tác vụ |
| WAR không có hành vi mong đợi | Giới hạn hỗ trợ; lifecycle của container |
| Máy ngoài không tới cổng quản trị | Bind address, firewall và route |
| Thiếu log cuối | Logging/flush, cưỡng bức kết thúc hoặc thu sai nguồn log |

Không sửa 403 bằng cách mở mọi endpoint hoặc cấp quyền shutdown cho hệ thống giám sát. Xử lý đúng lớp gây lỗi.

## 15. Tiêu chí của việc bật có chủ đích

Một quyết định review được cần nêu:

1. Quy trình nào cần endpoint.
2. Artifact/runtime đã thử.
3. Môi trường được bật.
4. Danh tính được phép POST.
5. Đường mạng được truy cập.
6. Cách ngừng lưu lượng và xử lý tác vụ.
7. Deadline bên trong và bên ngoài ứng dụng.
8. Cách xác nhận tiến trình cũ kết thúc.
9. Ai khởi động lại hoặc điều chỉnh replica.
10. Cách tắt quyền/route khi không còn dùng.

Trong hệ thống đã có termination chuẩn của nền tảng, có thể giữ endpoint tắt và vẫn bật graceful shutdown. Một đường điều khiển lifecycle chính giúp giảm khả năng nhiều công cụ cùng phát lệnh mâu thuẫn.

## 16. Bài thực hành

Trên lab một instance:

- Chạy executable jar với profile riêng, management bind loopback.
- Kiểm tra health trước khi dừng.
- Gửi một POST shutdown.
- Ghi response, log và trạng thái PID.
- Thử request ngắn hơn rồi dài hơn khoảng chờ.
- Thử riêng với supervisor để phân biệt stop và restart.
- Bỏ profile và xác minh endpoint không còn được phép.

Cần trả lời được:

- Vì sao exposure chưa đủ để bật shutdown?
- Vì sao unrestricted của Actuator không đồng nghĩa cho phép người vô danh?
- Vì sao read-only không phải chế độ shutdown thử?
- Vì sao message thành công chưa chứng minh JVM thoát?
- Vì sao kết quả jar không được suy sang WAR?
- Vì sao graceful shutdown vẫn dùng được khi endpoint tắt?
- Vì sao retry qua load balancer có thể dừng thêm replica?
- Vì sao timeout-per-shutdown-phase không phải deadline tổng tuyệt đối?

Bật shutdown endpoint phải gắn với chủ sở hữu và quy trình đã thử trên artifact thực tế. Phân biệt quyền gọi, đóng context, graceful web shutdown và lifecycle do nền tảng quản lý giúp đánh giá đúng phạm vi và kết quả của thao tác này.
