# Dependency phục hồi nhưng ứng dụng chưa kết nối lại

Một dịch vụ phụ thuộc có thể đã hoạt động trở lại nhưng ứng dụng gọi nó vẫn tiếp tục gặp lỗi. Database đã nhận kết nối mới, broker đã nhận publish, hoặc API bên ngoài đã trả lời bình thường, trong khi ứng dụng vẫn dùng socket cũ đã chết, giữ connection pool ở trạng thái lỗi, lưu địa chỉ IP cũ hoặc còn mở circuit breaker. Đây là khoảng cách giữa **dependency recovery** và **client reconnection**.

Trong kiểm thử độ tin cậy, cần kiểm tra cả hai mốc. Một health check từ phía nhà cung cấp chỉ chứng minh phụ thuộc có thể phục vụ một phép kiểm tra tại thời điểm đó. Nó không chứng minh mọi client đã phát hiện sự phục hồi, làm mới kết nối, cập nhật định tuyến và xử lý lại công việc đang chờ. Dịch vụ chỉ thực sự phục hồi với người dùng khi đường gọi từ ứng dụng đến phụ thuộc hoạt động lại và các luồng nghiệp vụ liên quan đạt SLI/SLO.

## 1. Vì sao dependency khỏe nhưng ứng dụng vẫn lỗi?

Khi phụ thuộc gặp sự cố, nhiều trạng thái ở phía ứng dụng có thể trở nên cũ hoặc không hợp lệ. Việc phụ thuộc khởi động lại không tự động sửa mọi trạng thái đó.

Các nguyên nhân phổ biến:

- **Socket cũ:** kết nối TCP được thiết lập trước sự cố nhưng đã bị peer, firewall, NAT hoặc load balancer đóng. Pool vẫn giữ tham chiếu đến socket và chỉ phát hiện lỗi khi request tiếp theo sử dụng.
- **Connection pool không loại kết nối lỗi:** driver không xác thực connection khi lấy ra khỏi pool, hoặc validation chỉ chạy theo chu kỳ quá dài.
- **DNS cache hoặc service discovery cũ:** phụ thuộc chuyển sang IP mới nhưng runtime, resolver hoặc client vẫn dùng địa chỉ cũ.
- **Circuit breaker còn OPEN:** phụ thuộc đã khỏe nhưng bộ ngắt mạch chưa hết thời gian chờ hoặc chưa thực hiện probe để chuyển sang HALF-OPEN/CLOSED.
- **Retry hoặc reconnect bị dừng:** ứng dụng chỉ thử lại một số lần rồi giữ trạng thái lỗi, không có cơ chế phục hồi nền.
- **Backoff quá dài:** client đang chờ thời gian retry lớn dù phụ thuộc đã phục hồi.
- **TLS hoặc xác thực:** kết nối TCP đã thông nhưng handshake, chứng thư, token hoặc credential không còn hợp lệ.
- **Giới hạn tài nguyên:** pool cạn, thread chờ, semaphore hoặc hàng đợi bị kẹt; ứng dụng không còn tài nguyên để mở kết nối mới.
- **Trạng thái client không đồng bộ:** một instance đã kết nối lại nhưng instance khác vẫn dùng endpoint, route hoặc cấu hình cũ.
- **Công việc chưa được tiếp tục:** kết nối mới đã hoạt động nhưng message, transaction hoặc request thất bại trước đó chưa được retry hoặc đối soát.

Do đó, cần quan sát cả trạng thái phụ thuộc, trạng thái kết nối ở client và kết quả nghiệp vụ. Không thể kết luận ứng dụng đã phục hồi chỉ từ dashboard của database, broker hoặc API bên ngoài.

## 2. Phân biệt các lớp phục hồi

Một lời gọi qua mạng thường đi qua nhiều lớp. Mỗi lớp có thể phục hồi ở thời điểm khác nhau:

| Lớp | Điều gì được phục hồi? | Bằng chứng phù hợp |
| --- | --- | --- |
| Process của dependency | Tiến trình đã chạy và sẵn sàng nhận yêu cầu | Process health, readiness và log khởi động |
| Endpoint/network | Đường mạng và định tuyến đến endpoint hoạt động | DNS lookup, TCP connect và kiểm tra route |
| Protocol/security | TLS handshake, xác thực và thương lượng giao thức thành công | Kết quả handshake, xác thực và kiểm tra quyền |
| Client connection | Ứng dụng tạo hoặc lấy được kết nối dùng được | Connection pool metrics, connection validation và request thử |
| Application operation | Lời gọi phụ thuộc hoàn tất đúng hợp đồng | Kết quả truy vấn/RPC/publish và mã lỗi |
| Business workflow | Luồng nghiệp vụ tiếp tục đúng, dữ liệu nhất quán | Giao dịch đầu cuối, đối soát và SLI |

Một endpoint có thể trả health check thành công nhưng ứng dụng vẫn không truy cập được vì thiếu quyền hoặc dùng credential cũ. Một TCP connect thành công cũng chưa chứng minh truy vấn database hoặc thao tác publish hoạt động. Cần đặt probe ở đúng lớp cần xác minh và có một phép thử đầu cuối đại diện cho luồng nghiệp vụ.

## 3. Vòng đời kết nối và những trạng thái dễ bị mắc kẹt

Ứng dụng thường quản lý kết nối qua connection pool hoặc client dùng lâu dài. Một kết nối có thể trải qua các trạng thái:

1. **Created:** socket hoặc session được tạo.
2. **Validated:** client kiểm tra kết nối có thể sử dụng.
3. **In use:** request đang sử dụng kết nối.
4. **Idle:** kết nối nằm trong pool để tái sử dụng.
5. **Stale/broken:** kết nối đã bị đóng hoặc không còn hợp lệ nhưng client chưa phát hiện.
6. **Evicted:** kết nối lỗi bị loại khỏi pool.
7. **Reconnecting:** client tạo kết nối mới hoặc làm mới session.
8. **Ready:** kết nối mới vượt qua kiểm tra và có thể phục vụ request.

Sự cố có thể khiến nhiều kết nối idle trở thành stale cùng lúc. Nếu pool chỉ phát hiện từng kết nối khi request sử dụng, nhiều request đầu tiên sau phục hồi có thể cùng thất bại. Nếu pool không loại kết nối lỗi, lỗi có thể lặp lại lâu hơn dù endpoint đã khỏe.

Một pool đáng tin cậy cần xác định:

- Khi nào xác thực kết nối: lúc tạo, lúc lấy ra, khi trả về pool hoặc theo chu kỳ.
- Kết nối nào bị loại khi gặp lỗi mạng, lỗi protocol hoặc lỗi xác thực.
- Giới hạn tuổi tối đa và thời gian idle của connection.
- Số kết nối tối thiểu/tối đa và cách tạo lại sau khi pool bị cạn.
- Hành vi khi tất cả kết nối hiện có đều stale.
- Cách giới hạn số kết nối mới để tránh tạo reconnect storm.

Không nên kiểm tra một kết nối bằng cách chỉ xem socket còn mở ở phía client. Một socket có thể trông như còn mở nhưng peer đã đóng hoặc đường mạng không còn chuyển dữ liệu. Cần một phép validation phù hợp với protocol hoặc một request nhẹ có timeout.

## 4. Phát hiện phụ thuộc đã phục hồi

Client cần một cách xác định khi nào có thể thử kết nối lại. Có thể kết hợp:

- Health/readiness endpoint của phụ thuộc.
- DNS hoặc service discovery trả về endpoint hiện hành.
- TCP connect và TLS handshake thử.
- Probe protocol nhẹ như ping database hoặc metadata request.
- Kết quả của một lời gọi nghiệp vụ có thể xác định và an toàn.
- Sự kiện từ control plane hoặc bộ điều phối khi endpoint được khôi phục.

Probe cần kiểm tra đúng khả năng mà ứng dụng phụ thuộc vào. Ví dụ, database readiness có thể yêu cầu primary sẵn sàng ghi, không chỉ một replica đọc được. Broker health có thể cần xác nhận metadata và quyền publish đến đúng topic. API bên ngoài có thể trả health 200 nhưng token của ứng dụng vẫn hết hạn.

Tránh probe quá thường xuyên hoặc để mọi instance thăm dò cùng lúc. Nếu có hàng trăm client cùng gửi probe ngay khi phụ thuộc phục hồi, chính hoạt động kiểm tra có thể tạo tải đột biến. Có thể phân tán thời điểm probe bằng jitter, giới hạn concurrency và dùng tín hiệu phục hồi đáng tin cậy từ lớp điều phối.

## 5. DNS, địa chỉ endpoint và service discovery

Sau failover, endpoint của phụ thuộc có thể đổi địa chỉ. Client cần làm mới DNS hoặc service discovery theo chính sách. Một số runtime lưu DNS cache lâu hơn TTL của record; một số HTTP client hoặc connection pool giữ kết nối đến IP cũ dù DNS đã thay đổi.

Khi kiểm thử:

- Ghi lại hostname, IP và thời điểm phân giải ở client.
- Xác minh TTL được áp dụng đúng theo runtime và resolver.
- Kiểm tra client có phân giải lại sau khi connection lỗi hoặc hết tuổi hay không.
- Xác minh connection pool cũ được drain hoặc loại bỏ khi endpoint đổi.
- Kiểm tra nhiều instance có cập nhật endpoint trong thời gian tương đương không.
- Đảm bảo resolver hoặc service discovery không trả địa chỉ của vùng đã ngừng phục vụ.

Không nên chỉ giảm DNS TTL rồi giả định client lập tức dùng địa chỉ mới. DNS TTL không bắt buộc mọi thư viện bỏ cache theo cùng cách; kết nối đang mở cũng không tự chuyển sang IP mới. Cần kiểm tra hành vi thực tế của resolver, runtime, HTTP client và pool.

## 6. Circuit breaker và thời điểm cho phép gọi lại

Circuit breaker có thể vẫn ở trạng thái OPEN sau khi phụ thuộc đã phục hồi. Đây là hành vi có chủ đích để tránh gọi lại quá sớm. Khi hết open duration, breaker chuyển sang HALF-OPEN và chỉ cho phép một số probe giới hạn. Nếu probe thành công đủ điều kiện, breaker mới về CLOSED.

Các điểm cần xác minh:

- Open duration có phù hợp với thời gian phục hồi của phụ thuộc không.
- Sau khi hết thời gian, breaker có thực sự chuyển sang HALF-OPEN không.
- Probe có đi đến endpoint hiện hành và dùng credential hợp lệ không.
- Probe thành công có được ghi nhận để đóng breaker không.
- Probe lỗi hoặc quá chậm có làm breaker mở lại đúng cách không.
- Nhiều instance có trạng thái breaker riêng hay dùng trạng thái chia sẻ.
- Request bị chặn trong OPEN có được trả lỗi nhanh hoặc dùng fallback phù hợp không.

Nếu breaker dùng trạng thái cục bộ, một instance có thể đã CLOSED trong khi instance khác vẫn OPEN. Điều này không nhất thiết là lỗi nếu thiết kế cho phép, nhưng cần đo thời gian hội tụ và tải tổng lên phụ thuộc. Không nên ép tất cả breaker đóng cùng lúc nếu phụ thuộc chỉ vừa đủ năng lực phục vụ một lượng nhỏ request.

## 7. Retry, reconnect và backoff có giới hạn

Retry giúp phục hồi các lỗi tạm thời, nhưng retry không có giới hạn có thể tạo ra reconnect storm. Khi dependency vừa khởi động lại, hàng loạt client cùng mở connection, xác thực, tạo pool và gửi lại request. Tải tăng đột biến có thể làm phụ thuộc vừa phục hồi lại quá tải.

Một chính sách reconnect cần xác định:

- Số lần thử hoặc thời gian retry tối đa.
- Backoff tăng dần, có thể kèm jitter để phân tán các lần thử.
- Timeout riêng cho DNS, TCP connect, TLS handshake và request.
- Giới hạn concurrency cho kết nối mới và probe.
- Điều kiện dừng retry khi lỗi không thể khắc phục như credential sai hoặc cấu hình không hợp lệ.
- Cách đưa client vào trạng thái thử lại nền sau khi hết số lần retry của request.
- Cách thông báo cho request đang chờ hoặc client bên ngoài.

Ví dụ, một client có thể thử reconnect theo các khoảng tăng dần có jitter và giới hạn thời gian tổng. Khi đạt giới hạn, request hiện tại trả lỗi có thể thử lại; bộ quản lý kết nối tiếp tục kiểm tra ở nền với tốc độ thấp hơn. Khi kết nối mới được xác minh, client cho phép lưu lượng tăng dần.

Không retry mọi lỗi giống nhau. DNS NXDOMAIN, chứng thư không hợp lệ, quyền bị từ chối hoặc schema không tương thích thường cần sửa cấu hình hoặc quyền, không phải retry liên tục. Timeout hoặc reset kết nối có thể tạm thời, nhưng với thao tác ghi cần idempotency key hoặc cơ chế tra cứu trạng thái trước khi gửi lại.

## 8. Trạng thái request và tác vụ bị gián đoạn

Khi kết nối bị mất, client có thể không biết phụ thuộc đã thực hiện thao tác hay chưa. Ví dụ, database có thể commit transaction rồi mất phản hồi; broker có thể nhận message nhưng producer không nhận được ack; API bên ngoài có thể hoàn tất thanh toán nhưng response bị mất.

Vì vậy, reconnect thành công không tự giải quyết các request đã thất bại trong thời gian outage. Cần phân loại:

- **Chưa gửi:** có thể thử lại khi kết nối phục hồi.
- **Đã gửi nhưng chưa có xác nhận:** kết quả chưa xác định; cần tra cứu theo operation ID hoặc idempotency key.
- **Đã commit/được xác nhận:** không thực hiện lại hiệu ứng nghiệp vụ.
- **Bị từ chối rõ ràng:** xử lý theo loại lỗi và hợp đồng API.
- **Message chưa ack:** có thể được giao lại; handler phải an toàn với duplicate delivery.

Đối với database, kiểm tra transaction commit/rollback và trạng thái dữ liệu. Với broker, kiểm tra producer confirmation, consumer offset, ack và redelivery. Với API ghi bên ngoài, dùng idempotency key hoặc endpoint tra cứu trạng thái nếu có. Mọi thao tác chưa xác định cần được đối soát trước khi coi luồng nghiệp vụ đã phục hồi.

## 9. Kiểm thử khi dependency phục hồi nhưng client chưa kết nối lại

Một kịch bản kiểm thử nên tái tạo sự cố, khôi phục phụ thuộc và đo thời gian từ lúc phụ thuộc khỏe đến lúc ứng dụng gọi thành công trở lại.

Quy trình tổng quát:

1. Khởi động ứng dụng và phụ thuộc ở trạng thái khỏe; ghi baseline về connection pool, DNS, breaker và SLI.
2. Tạo tải đại diện để hình thành kết nối đang dùng và kết nối idle trong pool.
3. Tạo lỗi có kiểm soát: dừng dependency, reset kết nối, thay endpoint hoặc chặn mạng.
4. Xác minh client phát hiện lỗi, loại kết nối hỏng hoặc chuyển breaker sang OPEN theo tiêu chí.
5. Khôi phục dependency và xác nhận readiness ở phía dependency.
6. Giữ lại hoặc tạo điều kiện để kiểm tra trạng thái client cũ: socket stale, DNS cache, breaker OPEN hoặc pool lỗi.
7. Gửi request qua đường ứng dụng thực; quan sát DNS, connect, TLS, pool, probe và request đầu tiên thành công.
8. Xác minh các instance đều kết nối lại, lưu lượng tăng trong giới hạn và SLI trở về ngưỡng.
9. Đối soát request, transaction và message trong khoảng outage để phát hiện mất hoặc trùng.

Không nên chỉ kiểm tra bằng cách restart ứng dụng sau khi dependency phục hồi. Restart có thể xóa trạng thái stale và che đi lỗi reconnect cần phát hiện. Cần có kịch bản giữ nguyên tiến trình client qua suốt sự cố, trừ khi restart chính là hành vi cần kiểm thử.

## 10. Ma trận kịch bản theo nguyên nhân

| Kịch bản | Cách tạo tình huống | Bằng chứng mong đợi |
| --- | --- | --- |
| Socket stale trong pool | Dừng hoặc reset dependency khi client đang giữ kết nối | Client phát hiện socket lỗi, loại connection và tạo connection mới |
| Endpoint đổi IP | Chuyển dependency sang địa chỉ mới sau failover | DNS/service discovery được làm mới; pool không tiếp tục gọi IP cũ |
| Circuit breaker còn OPEN | Khôi phục dependency trước khi hết open duration | Breaker chuyển HALF-OPEN đúng lúc, probe thành công rồi CLOSED |
| Credential/TLS lỗi | Khôi phục process nhưng thay certificate hoặc thu hồi credential cũ | Client phát hiện lỗi xác thực, reload credential hợp lệ và handshake lại |
| Pool cạn | Tạo nhiều request chờ trong lúc dependency gián đoạn | Request chờ có giới hạn; pool tạo lại kết nối và giải phóng waiter |
| Reconnect storm | Khôi phục nhiều client cùng lúc | Backoff/jitter và concurrency limit phân tán tải kết nối |
| Một instance không phục hồi | Làm một instance bỏ lỡ sự kiện service discovery | Metric theo instance phát hiện version/endpoint cũ và cảnh báo |
| Message chưa xác nhận | Ngắt kết nối broker sau khi publish hoặc consume | Message được retry/đối soát an toàn, không mất hoặc tạo hiệu ứng trùng |
| Phụ thuộc chỉ phục hồi một phần | Endpoint sống nhưng chưa sẵn sàng ghi hoặc chưa đủ replica | Probe theo chức năng phát hiện chưa sẵn sàng; client chưa mở toàn bộ traffic |

Mỗi kịch bản cần có điều kiện dừng an toàn, phạm vi target, thời gian tối đa và cách gỡ lỗi. Thực hiện trong môi trường kiểm thử có kiểm soát, nhất là với lỗi có thể ảnh hưởng dữ liệu hoặc tài nguyên dùng chung.

## 11. Đo thời gian phục hồi ở cả hai phía

Không nên chỉ ghi thời điểm dependency báo healthy. Cần có các mốc:

- t_failure: thời điểm bắt đầu tạo lỗi.
- t_detected: thời điểm client phát hiện lỗi.
- t_dependency_ready: thời điểm dependency đạt readiness theo chức năng cần dùng.
- t_client_reconnect: thời điểm client tạo được kết nối mới hợp lệ.
- t_first_success: thời điểm request nghiệp vụ đầu tiên hoàn tất thành công sau sự cố.
- t_service_recovered: thời điểm SLI và các luồng liên quan trở lại tiêu chí phục vụ.

Từ các mốc này có thể tính:

- Thời gian phát hiện ở client = t_detected - t_failure.
- Thời gian dependency phục hồi = t_dependency_ready - t_failure.
- Độ trễ reconnect sau dependency ready = t_client_reconnect - t_dependency_ready.
- Thời gian đến request thành công sau dependency ready = t_first_success - t_dependency_ready.
- Thời gian phục hồi dịch vụ = t_service_recovered - t_failure.

Khoảng t_client_reconnect - t_dependency_ready cho thấy client chậm phát hiện hoặc làm mới kết nối đến mức nào. Khoảng từ dependency ready đến service recovered còn bao gồm backlog, retry, đối soát và các công việc khác. Các mốc phải dùng đồng hồ đồng bộ và cùng quy ước timestamp; duration trong một tiến trình nên đo bằng monotonic clock.

Đối với SLI/SLO, đo tỷ lệ request thành công đúng hạn từ góc nhìn người dùng, số lần timeout, độ trễ p95/p99 và thời gian dịch vụ trở lại ngưỡng. Một số request đầu tiên có thể thất bại khi stale connection bị loại; cần so sánh số lượng và tác động với tiêu chí đã định trước.

## 12. Quan sát và chẩn đoán

Để tìm đúng lớp bị kẹt, thu thập tín hiệu theo từng instance và từng phụ thuộc:

- Trạng thái dependency readiness và thời điểm chuyển trạng thái.
- Số connection active, idle, stale, validation failure, create failure và pool waiters.
- DNS lookup result, endpoint/IP hiện hành và tuổi cache nếu có thể quan sát.
- TCP connect, TLS handshake, authentication và protocol errors.
- Circuit breaker state, thời điểm chuyển trạng thái, probe result và số request bị chặn.
- Retry/reconnect attempts, backoff duration, số kết nối mới mỗi giây và lỗi cuối.
- Request success/error/timeout, latency và queue backlog.
- Số transaction hoặc message chưa xác định, redelivery và kết quả đối soát.

Log nên liên kết bằng service, instance, dependency, connection generation hoặc request/operation ID. Metric dùng nhãn có tập giá trị giới hạn; tránh gắn connection ID hoặc request ID làm nhãn có độ đa dạng cao. Trace giúp điều tra đường đi của request nhưng không nên dùng trace đã lấy mẫu làm bộ đếm đầy đủ.

Một dashboard chỉ hiển thị dependency healthy có thể bỏ sót client pool đang hỏng. Cần có góc nhìn từ phía caller và kiểm tra request thực qua đúng client library, credential và endpoint mà ứng dụng đang sử dụng.

## 13. Ví dụ: database đã phục hồi nhưng pool vẫn dùng socket cũ

Giả sử một API sử dụng pool 40 kết nối đến database. Trong một sự cố mạng, database mất kết nối trong hai phút rồi phục hồi. Readiness của database chuyển sang healthy, nhưng ứng dụng tiếp tục báo timeout.

Điều tra cho thấy pool vẫn giữ nhiều socket được tạo trước sự cố. Các socket này chỉ bị phát hiện hỏng khi request lấy chúng ra sử dụng. Một số request retry trên cùng kết nối; pool không loại bỏ connection sau lỗi protocol. Vì vậy, dù database đã nhận kết nối mới, request từ ứng dụng vẫn tiếp tục thất bại.

Biện pháp sửa có thể gồm xác thực connection khi lấy ra khỏi pool theo chính sách, loại connection khi gặp lỗi mạng phù hợp, giới hạn tuổi connection và tạo lại với backoff. Sau sửa, kiểm thử cần giữ nguyên ứng dụng qua sự cố, khôi phục database, rồi xác minh:

1. Connection hỏng được đánh dấu và loại khỏi pool.
2. Pool tạo connection mới đến endpoint hiện hành.
3. Số kết nối mới không vượt giới hạn và không tạo storm.
4. Request mới thành công trong thời gian mục tiêu.
5. Transaction có kết quả chưa xác định được tra cứu/đối soát.
6. Connection count, pool wait và latency trở về vùng bình thường.

Nếu chỉ restart API sau khi database khỏe, bài test có thể pass vì pool mới không còn socket stale. Kết quả đó không chứng minh cơ chế tự phục hồi của ứng dụng đang chạy.

## 14. Những lỗi thiết kế và kiểm thử thường gặp

- Coi dependency readiness là bằng chứng mọi client đã kết nối lại.
- Chỉ kiểm tra TCP connect mà bỏ qua TLS, xác thực và thao tác protocol.
- Không loại socket stale khỏi pool sau reset mạng.
- Dùng DNS TTL thấp nhưng client hoặc pool vẫn giữ IP/kết nối cũ.
- Để circuit breaker OPEN quá lâu hoặc đóng lại quá sớm khi dependency chưa đủ năng lực.
- Cho tất cả instance reconnect cùng lúc, gây áp lực lên dependency vừa phục hồi.
- Retry vô hạn hoặc retry cả lỗi cấu hình, credential và quyền.
- Restart ứng dụng trong test, vô tình xóa trạng thái client lỗi cần được kiểm tra.
- Không đo thời gian từ dependency ready đến request đầu tiên thành công.
- Không đối soát transaction/message đã gửi nhưng chưa nhận xác nhận.
- Chỉ kiểm tra một instance trong khi các instance khác vẫn chưa kết nối lại.
- Đánh dấu phục hồi khi một probe nhẹ thành công dù luồng nghiệp vụ vẫn lỗi.

## 15. Checklist xác minh client reconnect

- [ ] Dependency đã được kiểm tra readiness theo đúng chức năng cần sử dụng.
- [ ] Client phát hiện socket hoặc session lỗi và loại kết nối không hợp lệ.
- [ ] Connection pool tạo lại kết nối trong giới hạn và không giữ waiter vô hạn.
- [ ] DNS/service discovery được làm mới khi endpoint thay đổi.
- [ ] TLS, credential và protocol handshake hoạt động với cấu hình hiện hành.
- [ ] Circuit breaker chuyển OPEN → HALF-OPEN → CLOSED theo kết quả probe.
- [ ] Retry/reconnect có giới hạn, backoff, jitter và concurrency control.
- [ ] Mọi instance đều kết nối đến endpoint hiện hành.
- [ ] Request đầu cuối thành công và SLI trở lại ngưỡng trong thời gian mục tiêu.
- [ ] Transaction, message và thao tác chưa xác định trong outage được đối soát.
- [ ] Không có reconnect storm, pool exhaustion hoặc backlog tăng không kiểm soát.
- [ ] Bằng chứng ghi được mốc dependency ready, client reconnect và service recovered.

Dependency phục hồi chỉ là một mốc trong quá trình phục hồi. Ứng dụng còn phải phát hiện trạng thái mới, loại bỏ kết nối cũ, làm mới endpoint và xác thực, mở lại lưu lượng có kiểm soát rồi xử lý các công việc bị gián đoạn. Khi kiểm thử cả đường đi từ dependency readiness đến client reconnect và kết quả nghiệp vụ, nhóm có thể đo đúng khoảng trễ phục hồi và chứng minh dịch vụ thực sự hoạt động trở lại.
