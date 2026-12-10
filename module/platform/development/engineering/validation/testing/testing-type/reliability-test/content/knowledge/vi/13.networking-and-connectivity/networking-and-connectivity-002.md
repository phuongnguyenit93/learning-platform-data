# Connection reset, từ chối kết nối và kết nối treo

Khi một request không thể đến được dịch vụ hoặc không nhận được phản hồi, biểu hiện ở client có thể là connection reset, connection refused hoặc kết nối treo đến khi hết timeout. Ba biểu hiện này có thể cùng xuất hiện trong một sự cố mạng, nhưng chúng mô tả các tình huống khác nhau trong vòng đời kết nối. Nếu phân loại sai, nhóm vận hành có thể retry không đúng cách, bỏ qua nguyên nhân ở tầng mạng hoặc kết luận dịch vụ đã phục hồi trong khi một phần request vẫn bị treo.

Bài học thuộc chương **Mạng và kết nối**, trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Module tập trung vào kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khôi phục sau sự cố; người học cần xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Với chủ đề này, mục tiêu là tạo được lỗi kết nối có kiểm soát, phân biệt tín hiệu ở client và server, đo tác động lên luồng nghiệp vụ, rồi xác minh dịch vụ đã phục hồi sau khi phụ thuộc mạng hoặc endpoint được sửa.

Sau bài học, người học có thể:

- Phân biệt reset, refused và hang theo thời điểm, biểu hiện và bằng chứng quan sát.
- Xác định các lớp có thể gây lỗi: ứng dụng, socket, hệ điều hành, mạng, proxy, load balancer và dịch vụ đích.
- Thiết kế fault injection cho reset kết nối, từ chối kết nối, mất gói, độ trễ và blackhole.
- Đánh giá timeout, retry, connection pool, circuit breaker và tác động đến tải.
- Thu thập log, metric và trace để chứng minh kết nối cùng luồng nghiệp vụ đã phục hồi.

## 1. Ba biểu hiện kết nối cần phân biệt

Client thường chỉ nhìn thấy một lỗi ở API hoặc thư viện mạng. Để hiểu lỗi, cần xác định request đã đi đến giai đoạn nào: phân giải tên, thiết lập kết nối TCP, bắt tay TLS, gửi request, xử lý ở server hay đọc response.

| Biểu hiện | Ý nghĩa ở mức kết nối | Thời điểm thường gặp | Điều client có thể thấy |
| --- | --- | --- | --- |
| Connection refused | Kết nối TCP bị từ chối khi thiết lập; thường nhận phản hồi từ chối chủ động như TCP RST | Trước khi kết nối TCP được thiết lập | Lỗi connect ngay hoặc gần như ngay lập tức |
| Connection reset | Kết nối đang được thiết lập hoặc đã tồn tại bị đóng đột ngột bằng reset | Có thể trong lúc bắt tay, gửi request hoặc đọc response | Socket exception, lỗi đọc/ghi, response bị cắt |
| Connection hang | Không nhận được tiến triển hoặc phản hồi trong khoảng thời gian quan sát | Có thể trong connect, TLS handshake, gửi dữ liệu hoặc chờ response | Request chờ lâu rồi timeout, hoặc chờ vô hạn nếu thiếu timeout |

Các biểu hiện trên không tự xác định được nguyên nhân gốc. Một connection refused có thể do dịch vụ chưa lắng nghe, cổng sai hoặc một thiết bị mạng chủ động từ chối. Reset có thể đến từ server, proxy, load balancer hoặc thiết bị mạng trên đường đi. Hang có thể do gói tin bị mất, đường mạng bị blackhole, server quá tải, tiến trình bị treo hoặc request đang chờ một phụ thuộc.

### Connection refused

Khi client gọi connect đến một địa chỉ và cổng TCP nhưng không có tiến trình lắng nghe, hệ điều hành đích thường trả về tín hiệu từ chối. Client nhận lỗi nhanh thay vì phải chờ hết connect timeout. Tuy nhiên, không nên mặc định mọi lỗi refused đều chứng minh máy chủ đích đang hoạt động và không có listener: một firewall hoặc thiết bị mạng có thể chủ động trả gói từ chối thay cho đích.

Các nguyên nhân thường gặp:

- Dịch vụ chưa khởi động, khởi động thất bại hoặc chưa bind vào đúng địa chỉ/cổng.
- Cấu hình port, interface hoặc địa chỉ đích sai.
- Container hoặc pod chưa sẵn sàng, service endpoint chưa được đăng ký.
- Load balancer chuyển request đến backend chưa healthy.
- Chính sách firewall hoặc network policy chủ động reject kết nối.
- Dịch vụ vừa restart và listener chưa mở lại.

Điều cần xác minh là địa chỉ đích thực tế, trạng thái listener, endpoint được chọn và thời điểm lỗi so với vòng đời deploy hoặc restart.

### Connection reset

Reset cho biết một kết nối bị chấm dứt đột ngột. Nếu reset xảy ra sau khi client đã gửi request, client có thể không biết server đã xử lý request đến đâu. Server có thể chưa nhận đủ dữ liệu, đã nhận nhưng chưa xử lý, hoặc đã commit side effect nhưng response bị reset trên đường về.

Các nguyên nhân thường gặp:

- Tiến trình server đóng socket bất thường hoặc bị crash.
- Proxy hoặc load balancer đóng kết nối khi backend bị lỗi hoặc vượt giới hạn.
- Thiết bị mạng phát reset do chính sách, trạng thái phiên hoặc lỗi trung gian.
- Client gửi dữ liệu không đúng giao thức hoặc đóng kết nối trong khi server vẫn đọc.
- Kết nối trong pool đã quá cũ, bị server đóng nhưng client vẫn cố tái sử dụng.
- Server restart hoặc failover trong lúc request đang chạy.

Khi reset xảy ra sau khi gửi request, không được coi đó là bằng chứng thao tác nghiệp vụ thất bại. Cần tra cứu trạng thái theo operation ID hoặc idempotency key trước khi tạo một thao tác mới.

### Connection hang

Hang là biểu hiện quan sát khi không có tiến triển trong thời gian chờ. Có thể không có gói từ chối hay reset để client phát hiện ngay. Request có thể đang chờ trong connect, TLS handshake, ghi request, đọc response hoặc chờ một phụ thuộc ở server.

Các nguyên nhân thường gặp:

- Gói tin bị drop hoặc route không còn hoạt động.
- Firewall bỏ qua traffic thay vì trả reject.
- Mạng bị nghẽn, mất gói hoặc retransmission kéo dài.
- Server hết worker, thread, connection slot hoặc tài nguyên hệ thống.
- Server nhận request nhưng xử lý bị chặn bởi database, broker hoặc dịch vụ ngoài.
- Proxy giữ request trong hàng đợi hoặc chờ backend không phản hồi.
- Ứng dụng không đặt timeout cho một giai đoạn của request.

Hang thường cần nhiều timeout ở các lớp khác nhau để khoanh vùng. Connect timeout, TLS handshake timeout, write timeout, read timeout và deadline tổng thể có ý nghĩa khác nhau; một giá trị timeout duy nhất có thể không đủ để xác định giai đoạn bị kẹt.

## 2. Vòng đời request và vị trí lỗi

Một request đi qua nhiều giai đoạn. Lỗi xảy ra ở giai đoạn nào sẽ quyết định bằng chứng cần thu thập và cách xử lý:

1. **DNS hoặc service discovery:** client tìm địa chỉ của dịch vụ.
2. **TCP connect:** client thiết lập kết nối đến IP và port.
3. **TLS handshake:** hai phía thương lượng giao thức và xác thực chứng thư nếu dùng TLS.
4. **Gửi request:** client ghi header và body vào socket.
5. **Xử lý ở server:** ứng dụng đọc request, gọi phụ thuộc và thực hiện nghiệp vụ.
6. **Commit hoặc side effect:** thay đổi dữ liệu được ghi nhận theo ranh giới giao dịch.
7. **Gửi response:** server ghi phản hồi về socket, qua proxy và mạng đến client.
8. **Đọc response:** client nhận và giải mã phản hồi.

| Giai đoạn | Dấu hiệu có thể gặp | Bằng chứng nên thu thập |
| --- | --- | --- |
| DNS/service discovery | Lỗi phân giải, địa chỉ cũ, endpoint không tồn tại | DNS response, TTL, cache, danh sách endpoint |
| TCP connect | Refused, connect timeout, SYN retransmission | Thời gian connect, socket error, trạng thái listener, flow log |
| TLS handshake | Handshake timeout, alert, reset | Phiên bản TLS, chứng thư, SNI, handshake log |
| Gửi request | Write timeout, reset, lỗi socket | Bytes gửi, request ID, trạng thái kết nối |
| Server xử lý | Read timeout hoặc response chậm | Access log, trace span, queue depth, thời gian phụ thuộc |
| Commit | Client có thể chưa nhận được phản hồi | Transaction ID, commit log, operation record |
| Gửi/đọc response | Reset, response bị cắt, read timeout | Server response log, proxy log, bytes trả về |

Một trace đầy đủ nên ghi thời gian bắt đầu và kết thúc của từng giai đoạn, địa chỉ endpoint đã chọn, ID request và kết quả. Nếu chỉ có log ở client, rất khó biết request đã đến server hay đã commit. Nếu chỉ có log server, khó biết response có quay lại client hay không.

## 3. Timeout, deadline và retry

Timeout giới hạn thời gian chờ ở một giai đoạn; deadline giới hạn tổng thời gian mà một thao tác được phép tiêu thụ. Nếu mỗi lớp tự đặt timeout dài mà không chia sẻ deadline, tổng thời gian có thể vượt giới hạn nghiệp vụ. Ngược lại, nếu timeout quá ngắn, hệ thống có thể tạo retry khi server vẫn đang xử lý.

Một chính sách thường cần phân biệt:

- **Connect timeout:** thời gian tối đa để thiết lập TCP.
- **TLS handshake timeout:** thời gian tối đa để hoàn thành bắt tay TLS.
- **Write timeout:** thời gian tối đa để ghi request.
- **Read timeout:** thời gian chờ dữ liệu response hoặc tiến triển đọc.
- **Request deadline:** tổng thời gian từ lúc bắt đầu đến khi hoàn tất hoặc hủy.

Ví dụ minh họa:

    total_deadline = 3 seconds
    connect_timeout = 500 milliseconds
    tls_timeout = 500 milliseconds
    read_timeout = remaining_deadline

Các giá trị thực tế phải dựa trên latency baseline và SLO của dịch vụ. Client nên truyền deadline hoặc thời hạn còn lại qua các dịch vụ nội bộ nếu giao thức hỗ trợ, để các tầng phụ thuộc không tiếp tục làm việc lâu hơn thời gian caller còn chờ.

### Retry theo loại lỗi

| Lỗi quan sát | Cách xử lý ban đầu | Điều kiện trước khi retry |
| --- | --- | --- |
| Connection refused | Kiểm tra listener, endpoint, deploy và policy | Xác nhận dịch vụ có thể nhận kết nối; retry có backoff khi lỗi tạm thời |
| Reset trước khi gửi request | Thiết lập kết nối mới sau khi kiểm tra endpoint | Xác nhận request chưa tạo side effect hoặc dùng cơ chế idempotency |
| Reset sau khi gửi request | Tra cứu trạng thái thao tác | Dùng cùng operation ID/idempotency key; không tạo ý định nghiệp vụ mới |
| Connect/read hang | Hủy theo deadline, ghi nhận giai đoạn timeout | Phân biệt mất mạng với server xử lý chậm; giới hạn retry |
| Lỗi xác thực hoặc chứng thư | Kiểm tra cấu hình và thời hạn chứng thư | Sửa nguyên nhân; retry không sửa được lỗi cấu hình cố định |

Retry nên có backoff tăng dần, jitter, giới hạn số lần và retry budget. Nếu nhiều client cùng retry ngay sau khi dịch vụ hồi phục, tải có thể tăng đột biến và gây ra một đợt lỗi mới. Với lỗi refused trong lúc rollout, retry có thể hợp lý nếu endpoint đang trong thời gian khởi động; với lỗi cấu hình cố định, retry liên tục chỉ lãng phí tài nguyên.

Một thao tác có side effect cần idempotency. Client tạo idempotency key trước lần gửi đầu tiên và dùng lại khóa đó cho mọi lần thử lại cùng một ý định nghiệp vụ. Nếu server đã commit nhưng response bị reset, request lặp phải trả lại kết quả đã ghi nhận thay vì thực hiện side effect lần nữa. Nếu cùng khóa được gửi với payload khác, dịch vụ nên trả lỗi xung đột.

## 4. Connection pool và kết nối cũ

Connection pool giúp giảm chi phí thiết lập kết nối, nhưng có thể giữ các socket đã bị server hoặc thiết bị mạng đóng. Nếu client lấy một socket cũ ra khỏi pool đúng lúc nó đã hết hiệu lực, request có thể gặp reset hoặc lỗi đọc/ghi.

Các nguyên tắc cần kiểm tra:

- Giới hạn tuổi tối đa của kết nối trong pool phải phù hợp với timeout và idle timeout của server, proxy và load balancer.
- Có thể kiểm tra tính hợp lệ của kết nối trước khi tái sử dụng, nhưng việc kiểm tra cũng có race condition; kết nối vẫn có thể bị đóng ngay sau đó.
- Khi phát hiện socket hỏng, loại bỏ socket đó khỏi pool và thiết lập kết nối mới theo chính sách.
- Giới hạn số kết nối đồng thời và hàng đợi chờ lấy kết nối để tránh cạn tài nguyên.
- Đo pool active, idle, pending, connection creation rate và số lần stale connection bị loại.
- Khi server restart hoặc failover, xác minh pool có thể loại bỏ kết nối cũ và tạo kết nối mới mà không gây retry storm.

Một dịch vụ có thể khỏe mạnh ở mức tiến trình nhưng pool phía client vẫn chứa socket cũ. Vì vậy, kiểm thử sau failover cần thực hiện request qua chính client library và pool được dùng trong môi trường thật, đồng thời quan sát tỷ lệ kết nối mới, reset và latency.

## 5. Proxy, load balancer và phụ thuộc mạng

Request có thể đi qua nhiều tầng: client, DNS, ingress, service mesh, load balancer, proxy, backend và các dịch vụ phụ thuộc. Một tầng có thể từ chối hoặc reset kết nối trong khi tầng khác vẫn hoạt động bình thường.

Khi điều tra, hãy so sánh log và metric ở cả hai phía của từng ranh giới:

- Client ghi nhận endpoint nào, lỗi ở giai đoạn nào và request ID nào.
- Load balancer chọn backend nào, backend có healthy không và lý do đóng kết nối.
- Proxy có áp dụng idle timeout, max connection age, request timeout hoặc giới hạn kích thước không.
- Backend có nhận request, bắt đầu xử lý và trả response không.
- Service mesh có retry, circuit breaking hoặc connection draining làm thay đổi số lần request không.
- Network policy hoặc firewall đang drop hay reject traffic.

Các timeout của proxy và backend cần tương thích. Nếu proxy đóng kết nối trước khi backend hoàn tất, client có thể nhận reset dù backend vẫn đang xử lý. Nếu backend bị restart trong lúc proxy đang chờ, proxy có thể trả lỗi upstream reset. Nếu load balancer tiếp tục gửi traffic đến endpoint chưa sẵn sàng, refused hoặc reset có thể tăng trong thời gian deploy.

Khi triển khai rolling update, cần kiểm tra readiness trước khi đưa backend vào pool và connection draining trước khi dừng backend. Draining cho phép request đang chạy hoàn tất trong giới hạn đã định; sau deadline, các kết nối còn lại có thể bị đóng theo chính sách. Hãy kiểm tra cả request ngắn và request dài để phát hiện việc đóng kết nối quá sớm.

## 6. Thiết kế fault injection cho ba loại lỗi

Fault injection nên tạo ra lỗi ở một lớp và một thời điểm xác định. Mỗi kịch bản cần có phạm vi ảnh hưởng, dữ liệu thử nghiệm, điều kiện dừng, tiêu chí thành công và cách khôi phục. Thực hiện trong môi trường thử nghiệm hoặc phạm vi được kiểm soát, với giới hạn tải và khả năng rollback rõ ràng.

| Kịch bản | Cách tạo lỗi có kiểm soát | Điều cần xác minh | Bằng chứng |
| --- | --- | --- | --- |
| Không có listener | Dừng service thử nghiệm hoặc bỏ đăng ký endpoint | Client nhận refused nhanh; readiness và cảnh báo phát hiện endpoint chưa sẵn sàng | Listener state, endpoint list, connect error rate |
| Reject bởi policy | Cấu hình policy thử nghiệm từ chối port cụ thể | Lỗi được phân biệt với server không có listener nếu telemetry cho phép | Firewall/network policy log, flow log |
| Reset trước khi server đọc hết request | Đóng socket thử nghiệm ở phía trung gian | Client ghi nhận reset; server không tạo side effect ngoài hợp đồng | Bytes gửi, server access log, operation record |
| Reset sau commit trước response | Fault proxy làm mất response sau khi server commit | Client có thể lỗi nhưng thao tác chỉ được thực hiện một lần | Transaction ID, operation ID, idempotency record |
| Drop gói để tạo connect hang | Làm rơi traffic thử nghiệm giữa client và endpoint | Connect timeout xảy ra trong deadline; cảnh báo phát hiện mất kết nối | Packet/flow telemetry, connect latency, timeout count |
| Drop response để tạo read hang | Server xử lý nhưng response không đến client | Read timeout được phân biệt với xử lý chậm; trạng thái thao tác tra cứu được | Server trace, client read timeout, operation state |
| Trì hoãn backend | Thêm độ trễ có giới hạn ở dịch vụ thử nghiệm | Deadline lan truyền đúng; không giữ tài nguyên vô hạn | Span duration, queue depth, request latency |
| Restart backend khi đang có request | Khởi động lại một backend trong thử nghiệm | Request đang chạy có kết quả xác định hoặc trạng thái unknown được xử lý an toàn | Restart event, reset rate, transaction log |
| Failover load balancer | Chuyển endpoint sang backend dự phòng | Kết nối mới hoạt động, pool loại bỏ socket cũ và lưu lượng hội tụ | Backend selection, connection creation, error rate |
| Cạn connection pool | Giới hạn pool trong tải thử nghiệm | Hàng đợi có giới hạn, deadline được tôn trọng và cảnh báo xuất hiện | Active/idle/pending pool, acquire timeout |
| Quá tải gây retry storm | Tạo tải vượt năng lực xử lý trong sandbox | Backoff, jitter, retry budget và circuit breaker giới hạn khuếch đại | Retry rate, request rate, queue depth, CPU |

### Trình tự kiểm thử

1. Ghi baseline về request rate, latency p50/p95/p99, error rate, số kết nối, pool usage và trạng thái backend.
2. Chọn một kịch bản và xác định chính xác vị trí tiêm lỗi.
3. Gắn request ID, trace ID và operation ID cho các thao tác thử nghiệm.
4. Xác nhận fault injection đã tạo đúng biểu hiện mong muốn.
5. Quan sát client, proxy, server và phụ thuộc để xác định request đã đi đến giai đoạn nào.
6. Kiểm tra dữ liệu nghiệp vụ để xác định side effect đã xảy ra hay chưa.
7. Khôi phục mạng hoặc endpoint, sau đó kiểm tra kết nối mới và pool.
8. Gửi request kiểm tra, bao gồm request có side effect và request đọc.
9. Theo dõi đến khi lỗi, backlog và metric trở về ngưỡng chấp nhận được.
10. Lưu bằng chứng và đánh giá theo SLI/SLO đã đặt trước.

Nếu lỗi không được tạo ra hoặc không quan sát được ở điểm tiêm, thử nghiệm không hợp lệ. Không được coi một lượt chạy không tạo được lỗi là bằng chứng resilience.

## 7. Quan sát và khoanh vùng nguyên nhân

Một hệ thống đáng tin cậy cần ghi nhận lỗi kết nối theo giai đoạn, endpoint và phụ thuộc. Chỉ đếm tổng số exception sẽ che mất sự khác biệt giữa refused, reset và timeout.

### Metric gợi ý

| Metric | Phân nhóm nên có | Mục đích |
| --- | --- | --- |
| Connect attempts và connect failures | Endpoint, error class, zone | Phát hiện lỗi thiết lập kết nối |
| Connection refused rate | Backend, port, deployment version | Phát hiện listener hoặc policy từ chối |
| Connection reset rate | Client/server side, proxy, endpoint | Phát hiện socket bị đóng bất thường |
| Connect timeout và read timeout | Request stage, dependency | Phân biệt không thiết lập được kết nối với không nhận response |
| Request latency | p50, p95, p99 và dependency | Phát hiện suy giảm trước khi timeout tăng |
| Active/idle/pending connections | Pool, backend, client | Phát hiện cạn pool hoặc kết nối tồn đọng |
| Retry rate | Error class, attempt number | Phát hiện retry khuếch đại tải |
| Circuit breaker state | Dependency, state transition | Xác định lúc dependency bị cô lập và phục hồi |
| Backend health và readiness | Node, zone, deployment | Phát hiện traffic đến backend chưa sẵn sàng |

Không nên gắn nhãn metric bằng request ID hoặc user ID có cardinality cao. Dùng nhãn có phạm vi giới hạn như dịch vụ, zone, endpoint, error class và deployment version; request ID nên nằm trong log hoặc trace.

### Log và trace

Log phía client nên ghi:

- Request ID, trace ID, operation ID và dependency được gọi.
- Host, port, địa chỉ IP thực tế sau service discovery.
- Giai đoạn thất bại: DNS, connect, TLS, write, read hoặc response parse.
- Loại lỗi, thời gian đã chờ và số lần retry.
- Trạng thái idempotency hoặc kết quả tra cứu nếu thao tác có side effect.

Log phía server hoặc proxy nên ghi:

- Request có đến hay không, backend nào được chọn.
- Thời điểm nhận, bắt đầu xử lý, commit và gửi response.
- Lý do đóng kết nối hoặc mã lỗi upstream nếu có.
- Trạng thái health, readiness, restart và connection draining.
- Trace span của các phụ thuộc được gọi trong quá trình xử lý.

Không ghi dữ liệu nhạy cảm, token hoặc nội dung bí mật vào log. Có thể ghi dấu vân tay request hoặc metadata đã được làm sạch để hỗ trợ đối chiếu.

## 8. SLI/SLO và tiêu chí phục hồi

Một dịch vụ có thể không có lỗi ở health check nhưng client vẫn không thể thiết lập kết nối đến một phần backend. Vì vậy cần đo theo góc nhìn người gọi và luồng nghiệp vụ.

| SLI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Tỷ lệ thiết lập kết nối thành công | Connect thành công / tổng connect attempt hợp lệ | Đo khả năng tiếp cận endpoint |
| Tỷ lệ request thành công | Request hoàn tất đúng hợp đồng / tổng request hợp lệ | Đo kết quả phía người dùng |
| Tỷ lệ reset/refused/timeout | Số lỗi theo loại / tổng request hoặc connect attempt | Phân biệt dạng lỗi mạng |
| Độ trễ request | p95/p99 theo endpoint và phụ thuộc | Phát hiện kết nối chậm hoặc server xử lý chậm |
| Tỷ lệ retry | Số request retry / tổng request logic | Đo mức khuếch đại do lỗi |
| Thời gian phục hồi kết nối | Từ lúc lỗi bắt đầu đến khi connect và request trở lại ngưỡng | Đo khả năng phục hồi sau sửa |
| Tỷ lệ thao tác nghiệp vụ được giải quyết | Thao tác đạt trạng thái cuối / tổng thao tác được tiếp nhận | Bảo đảm lỗi mạng không làm mất hoặc nhân đôi công việc |

SLO phải nêu rõ cửa sổ đo, mẫu số, loại request và ngưỡng. Ví dụ, nhóm có thể yêu cầu tỷ lệ request quan trọng thành công đạt mục tiêu trong cửa sổ sau failover, đồng thời tỷ lệ thao tác chưa rõ kết quả giảm về ngưỡng đã định. Ngưỡng cụ thể cần dựa trên baseline và cam kết sản phẩm, không dùng một con số chung cho mọi dịch vụ.

### Tiêu chí phục hồi

- Kết nối mới đến endpoint khỏe mạnh được thiết lập trong giới hạn đã định.
- Không còn traffic mới được gửi đến backend chưa sẵn sàng.
- Connection pool loại bỏ socket hỏng và không bị cạn hoặc tăng vô hạn.
- Reset, refused và timeout trở về mức baseline hoặc nằm trong SLO.
- Retry và circuit breaker trở lại trạng thái bình thường, không tạo retry storm.
- Request có side effect được đối chiếu; không có giao dịch bị mất hoặc tạo lặp ngoài quy tắc.
- Các phụ thuộc và zone dự phòng có thể tiếp nhận lưu lượng theo kế hoạch.

## 9. Failover và phục hồi sau sự cố

Khi backend hoặc đường mạng lỗi, failover có thể chuyển kết nối đến node hoặc zone khác. Việc chuyển vai trò không đảm bảo các socket hiện có còn hợp lệ. Kết nối TCP gắn với một endpoint và trạng thái phiên cụ thể; sau failover, client thường cần thiết lập kết nối mới.

Quy trình xác minh sau failover:

1. Ghi lại thời điểm phát hiện lỗi, endpoint lỗi và phạm vi client bị ảnh hưởng.
2. Xác nhận backend hoặc đường mạng dự phòng đã healthy và sẵn sàng nhận traffic.
3. Kiểm tra load balancer hoặc service discovery đã cập nhật endpoint.
4. Xác minh client tạo kết nối mới và loại bỏ socket cũ bị reset.
5. Kiểm tra request đang chạy tại thời điểm failover theo operation ID.
6. Đối chiếu dữ liệu và side effect trước khi retry các request không rõ kết quả.
7. Theo dõi request success, latency, connection errors, pool usage và retry rate.
8. Chạy soak test qua nhiều lần reconnect hoặc chu kỳ health check để phát hiện lỗi tái diễn.

RTO cần được đo đến khi luồng nghiệp vụ quan trọng trở lại mức hoạt động chấp nhận được, không chỉ đến khi backend dự phòng báo healthy. RPO cần xác minh các thay đổi đã được xác nhận bền vững còn nguyên vẹn sau failover hoặc restore. Nếu lỗi reset xảy ra sau commit nhưng trước response, phải tra cứu giao dịch để xác nhận kết quả; không thể suy ra RPO từ số lượng lỗi socket.

## 10. Những lỗi thiết kế thường gặp

- **Coi refused, reset và timeout là cùng một lỗi:** mất thông tin về giai đoạn xảy ra. Hãy phân loại theo phase và error class.
- **Retry mọi lỗi ngay lập tức:** có thể khuếch đại quá tải. Hãy dùng backoff, jitter, retry budget và deadline.
- **Retry request có side effect bằng khóa mới:** có thể tạo giao dịch trùng. Hãy giữ idempotency key cho cùng ý định nghiệp vụ.
- **Chỉ kiểm tra health check:** backend healthy không chứng minh client, proxy và connection pool đã hoạt động. Hãy chạy request end-to-end.
- **Không phân biệt connect timeout và read timeout:** khó xác định lỗi nằm ở thiết lập kết nối hay xử lý request. Hãy đo riêng từng giai đoạn.
- **Giữ socket cũ trong pool quá lâu:** client tiếp tục tái sử dụng kết nối đã bị đóng. Hãy đặt tuổi kết nối và idle timeout phù hợp.
- **Đưa backend vào load balancer trước readiness:** request bị refused hoặc reset trong lúc khởi động. Hãy kiểm tra readiness và connection draining.
- **Đặt timeout không nhất quán:** proxy đóng kết nối trong khi backend còn xử lý. Hãy thiết kế deadline xuyên suốt các tầng.
- **Không đối chiếu request sau reset:** thao tác có thể đã commit dù client không nhận response. Hãy tra cứu operation state và dữ liệu.
- **Chỉ kiểm tra một zone:** lỗi có thể chỉ xảy ra trên một đường mạng hoặc backend. Hãy phân nhóm theo zone và endpoint.

## 11. Bài tập vận dụng

Một API đặt hàng chạy sau load balancer với ba backend. Trong một lần triển khai, backend thứ ba chưa sẵn sàng nhưng vẫn nhận một phần traffic. Client ghi nhận connection refused và reset tăng; một số request khác chờ đến read timeout. Sau khi backend được khởi động lại, dashboard health chuyển xanh nhưng tỷ lệ retry vẫn cao và có một số đơn hàng chưa rõ kết quả.

Hãy xây dựng kế hoạch kiểm thử và trả lời:

1. Dấu hiệu nào giúp phân biệt refused trong giai đoạn connect với reset sau khi request đã được gửi?
2. Cần thu thập bằng chứng ở client, load balancer và backend nào để xác định request đã đến đâu?
3. Làm thế nào kiểm tra backend readiness và connection draining để ngăn traffic đến node chưa sẵn sàng?
4. Vì sao read timeout sau khi gửi request không đủ để kết luận đơn hàng chưa được tạo? Cần dùng operation ID hoặc idempotency key như thế nào?
5. Cần theo dõi những metric nào để xác nhận connection pool và retry đã trở lại bình thường?
6. Tiêu chí nào chứng minh hệ thống đã phục hồi sau failover theo SLO, RTO và RPO?

Một kế hoạch tốt phải phân loại lỗi theo giai đoạn, nối log bằng request/trace ID, kiểm tra side effect trước retry, xác minh pool và backend sau phục hồi, rồi theo dõi đủ lâu để chắc chắn lỗi không tái diễn.

## Kết luận

Connection refused thường cho thấy kết nối bị từ chối ngay ở giai đoạn thiết lập; connection reset cho thấy socket bị đóng đột ngột; connection hang cho thấy không có tiến triển cho đến khi timeout hoặc deadline kết thúc. Các biểu hiện này giúp khoanh vùng nhưng không tự xác định nguyên nhân hay kết quả nghiệp vụ. Kiểm thử độ tin cậy cần tạo từng lỗi có kiểm soát, đo riêng các giai đoạn kết nối, quan sát client và server, quản lý retry cùng idempotency, kiểm tra connection pool và failover. Chỉ khi request end-to-end, dữ liệu nghiệp vụ và SLI/SLO trở lại ngưỡng chấp nhận được, kèm bằng chứng phục hồi theo RTO/RPO, mới có thể xác nhận dịch vụ đã phục hồi.
