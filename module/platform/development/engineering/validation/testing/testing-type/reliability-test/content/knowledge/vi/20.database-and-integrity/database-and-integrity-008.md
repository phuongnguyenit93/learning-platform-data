# Khôi phục connection pool sau khi database hoạt động lại

Database có thể đã khởi động lại, nhận kết nối mới và báo trạng thái sẵn sàng, trong khi ứng dụng vẫn liên tục gặp lỗi truy vấn. Một nguyên nhân thường gặp là connection pool ở phía ứng dụng còn giữ các kết nối được tạo trước sự cố. Những kết nối đó có thể đã bị database, proxy, firewall hoặc load balancer đóng; pool chưa phát hiện chúng không còn dùng được và tiếp tục cấp cho request.

Khôi phục connection pool là quá trình phát hiện và loại bỏ kết nối hỏng, tạo kết nối mới đến endpoint và vai trò database hiện hành, xác minh kết nối có thể thực hiện thao tác cần thiết, rồi đưa lưu lượng trở lại có kiểm soát. Kiểm thử độ tin cậy cần đo khoảng thời gian từ khi database phục hồi đến khi ứng dụng thực sự truy vấn thành công, đồng thời xác minh transaction, request và dữ liệu trong thời gian gián đoạn không bị mất hoặc thực hiện trùng.

## 1. Connection pool hoạt động như thế nào?

Connection pool giữ một tập kết nối database đã được tạo trước để request có thể mượn và trả lại thay vì thiết lập kết nối mới cho mỗi truy vấn. Việc tái sử dụng giúp giảm chi phí TCP handshake, TLS, xác thực và khởi tạo session. Pool thường quản lý:

- Số kết nối tối thiểu và tối đa.
- Kết nối đang được request sử dụng (active/in-use).
- Kết nối nhàn rỗi có thể được cấp lại (idle).
- Request đang chờ lấy kết nối (waiters).
- Thời gian chờ lấy kết nối và thời gian tối đa cho một kết nối.
- Việc kiểm tra, làm mới và loại bỏ kết nối không còn hợp lệ.

Vòng đời đơn giản của một kết nối:

    Tạo kết nối -> Xác thực -> Idle trong pool
                       |
                       v
                Request mượn kết nối
                       |
                 Thực hiện truy vấn
                       |
              Trả kết nối về pool
                       |
             Kiểm tra hoặc loại bỏ

Khi database gặp sự cố, trạng thái kết nối ở pool có thể không còn phản ánh trạng thái thực tế. Một kết nối đang idle có thể đã bị đóng từ xa nhưng client chưa nhận được tín hiệu. Đây là tình huống stale connection. Lỗi chỉ lộ ra khi request mượn kết nối và gửi truy vấn.

Pool cần có chính sách phát hiện và loại bỏ stale connection. Nếu không, request mới có thể liên tục nhận cùng kết nối hỏng, hoặc pool giữ đủ số lượng kết nối trên danh nghĩa nhưng không có kết nối nào thực sự dùng được.

## 2. Vì sao database hoạt động lại nhưng pool vẫn lỗi?

Database recovery và pool recovery là hai sự kiện riêng. Database có thể sẵn sàng nhận kết nối mới, nhưng client còn giữ trạng thái cũ ở nhiều lớp:

- **Socket stale:** TCP connection đã bị reset hoặc đóng trong thời gian database ngừng hoạt động. Ứng dụng chỉ phát hiện khi đọc/ghi tiếp.
- **Connection pool giữ kết nối lỗi:** driver không loại connection sau lỗi hoặc chỉ xác thực khi tạo, không xác thực khi mượn lại.
- **Pool bị cạn:** nhiều request đang giữ connection hoặc chờ vô hạn; pool không còn permit để tạo kết nối mới.
- **DNS hoặc endpoint cũ:** database failover sang IP/hostname khác nhưng resolver hoặc client vẫn cache địa chỉ cũ.
- **Sai vai trò database:** endpoint mới đang là replica chỉ đọc, trong khi ứng dụng cần ghi vào primary.
- **Session không hợp lệ:** kết nối TCP còn hoạt động nhưng session database đã bị reset, transaction aborted hoặc trạng thái session không còn đúng.
- **Credential hoặc TLS thay đổi:** database phục hồi với chứng thư, token hoặc chính sách xác thực mới; pool tiếp tục dùng thông tin cũ.
- **Circuit breaker còn OPEN:** ứng dụng không thử kết nối dù database đã sẵn sàng.
- **Retry và reconnect không phối hợp:** request retry quá nhanh hoặc mọi instance tạo kết nối đồng thời, gây reconnect storm.
- **Tài nguyên phía ứng dụng cạn:** thread, semaphore, file descriptor hoặc giới hạn socket khiến client không thể tạo connection mới.

Vì vậy, một probe từ database hoặc một kết nối quản trị độc lập không chứng minh pool của ứng dụng đã phục hồi. Cần kiểm tra qua đúng driver, credential, endpoint, TLS và cấu hình mà workload thật đang dùng.

## 3. Phân biệt trạng thái database, network và pool

Để chẩn đoán chính xác, cần tách các lớp:

| Lớp | Trạng thái cần xác minh | Ví dụ bằng chứng |
| --- | --- | --- |
| Database process | Tiến trình đang chạy và hoàn tất recovery nội bộ | Readiness, log recovery, trạng thái primary/replica |
| Database service | Có thể thực hiện loại thao tác ứng dụng cần | Kết nối thử, truy vấn đọc/ghi theo quyền và vai trò |
| Network/endpoint | Client có thể phân giải và kết nối đến endpoint hiện hành | DNS lookup, TCP connect, route và TLS handshake |
| Driver/session | Driver tạo được session hợp lệ và thực hiện protocol | Kết quả xác thực, ping/query nhẹ, lỗi protocol |
| Connection pool | Pool loại kết nối lỗi, tạo mới và cấp được kết nối | Active/idle/total, validation failures, create failures, waiters |
| Application operation | Request hoàn tất đúng hợp đồng | Query kết quả, transaction, dữ liệu và SLI đầu cuối |

Database có thể báo healthy nhưng chưa sẵn sàng ghi. Ví dụ, sau failover, replica mới được nâng thành primary nhưng quá trình recovery hoặc đồng bộ chưa hoàn tất. Probe chỉ đọc có thể thành công trong khi transaction ghi bị từ chối. Tiêu chí readiness phải tương ứng với loại thao tác mà ứng dụng cần.

## 4. Phát hiện và loại bỏ stale connection

Pool có thể phát hiện kết nối hỏng ở nhiều thời điểm:

1. **Khi tạo:** nếu handshake hoặc xác thực thất bại, connection không được đưa vào pool.
2. **Khi mượn:** pool chạy validation hoặc kiểm tra tuổi trước khi cấp connection cho request.
3. **Khi trả về:** nếu request kết thúc bằng lỗi được xác định là lỗi kết nối, pool loại bỏ connection thay vì tái sử dụng.
4. **Theo chu kỳ:** pool kiểm tra các kết nối idle và loại kết nối đã quá tuổi hoặc không còn hợp lệ.
5. **Khi có tín hiệu sự cố:** driver hoặc lớp quản lý kết nối đánh dấu toàn bộ connection thuộc generation cũ là nghi ngờ và drain theo chính sách.

Không phải mọi lỗi truy vấn đều chứng minh connection hỏng. Lỗi cú pháp SQL, constraint violation hoặc dữ liệu đầu vào không hợp lệ thường không nên làm pool loại bỏ kết nối. Ngược lại, connection reset, protocol error hoặc lỗi session có thể yêu cầu loại bỏ. Phân loại lỗi phải dựa trên driver và hệ quản trị database cụ thể.

### Validation khi mượn kết nối

Validation giúp tránh cấp một kết nối đã hỏng, nhưng cũng có chi phí. Nếu mỗi lần mượn đều chạy một truy vấn kiểm tra, số round trip tăng và có thể làm tăng tải database. Một số pool chỉ kiểm tra khi connection đã idle quá một khoảng thời gian hoặc khi có dấu hiệu nghi ngờ.

Kiểm thử cần xác minh:

- Validation có timeout hữu hạn.
- Kết nối validation thất bại được loại bỏ và không trả cho request.
- Pool tạo connection thay thế trong giới hạn.
- Lỗi validation được đo riêng để phát hiện sự cố kéo dài.
- Validation không tạo tải quá lớn khi nhiều connection cùng được kiểm tra.

### Giới hạn tuổi và thời gian idle

Các tham số như max lifetime, idle timeout và keepalive có thể giảm khả năng tái sử dụng kết nối đã bị hạ tầng đóng. Tuy nhiên, chúng không thay thế việc xử lý lỗi bất ngờ. Nếu database hoặc network reset tất cả socket cùng lúc, pool vẫn cần phát hiện và tạo lại kết nối.

Nên phối hợp tuổi tối đa của connection với timeout của database, proxy, firewall và load balancer. Nếu hạ tầng đóng kết nối sau một thời gian idle nhưng pool giữ lâu hơn, stale connection có thể xuất hiện thường xuyên. Thêm jitter vào thời điểm retire connection giúp tránh nhiều connection hết tuổi cùng lúc.

## 5. Tạo lại kết nối đến endpoint và vai trò hiện hành

Sau restart hoặc failover, endpoint database có thể thay đổi. Pool không nên chỉ tạo lại kết nối đến địa chỉ cũ đã được cache.

Quy trình reconnect cần:

- Phân giải lại hostname hoặc truy vấn service discovery theo chính sách.
- Xác nhận endpoint thuộc cụm và vùng được phép.
- Xác định vai trò hiện hành: primary, replica đọc hoặc endpoint chỉ phục vụ một nhóm thao tác.
- Thiết lập TCP và TLS với chứng thư hiện hành.
- Xác thực bằng credential hợp lệ và quyền tối thiểu cần thiết.
- Tạo session mới và xác minh có thể thực hiện thao tác ứng dụng yêu cầu.
- Đưa connection vào pool chỉ sau khi các bước cần thiết thành công.

Nếu DNS đổi IP, một số runtime hoặc driver có thể cache kết quả lâu hơn TTL; một số connection pool cũng giữ socket đến IP cũ sau khi DNS đã cập nhật. Kiểm thử phải quan sát hostname, IP thực tế và thời điểm phân giải ở phía ứng dụng.

Không nên mở toàn bộ lưu lượng ghi khi chưa xác minh quyền ghi duy nhất. Trong failover, cần chắc chắn primary cũ đã bị fencing hoặc không còn khả năng nhận ghi trước khi ứng dụng gửi ghi đến primary mới. Nếu hai node cùng nhận ghi, split-brain có thể gây xung đột dữ liệu mà việc pool reconnect thành công không thể giải quyết.

## 6. Phục hồi pool có kiểm soát, tránh reconnect storm

Khi database vừa hoạt động lại, nhiều instance có thể đồng thời cố tạo lại toàn bộ pool. Nếu mỗi instance có pool lớn, hàng trăm hoặc hàng nghìn connection handshake có thể dồn vào database trong thời gian ngắn. Database vừa phục hồi có thể bị quá tải ngay bởi chính các client đang reconnect.

Các biện pháp kiểm soát:

- Giới hạn số connection được tạo đồng thời trên mỗi instance.
- Dùng backoff tăng dần và jitter cho các lần reconnect.
- Giới hạn tổng số probe và request thử trong giai đoạn phục hồi.
- Không lập tức tăng pool đến max size nếu tải chưa cần.
- Tạo kết nối theo nhu cầu hoặc warm-up từng phần.
- Giới hạn request chờ lấy connection và trả lỗi có kiểm soát khi pool không sẵn sàng.
- Phối hợp circuit breaker, retry và rate limit để không khuếch đại tải.

Ví dụ, nếu 20 instance cùng có pool tối đa 50 connection, việc tất cả cùng mở đủ 50 connection ngay sau failover có thể tạo 1.000 handshake gần như đồng thời. Một chiến lược an toàn hơn là giới hạn tốc độ tạo connection, phân tán thời điểm thử và tăng pool dần khi database chứng minh đủ năng lực.

Backoff không nên khiến client chờ quá lâu sau khi database đã sẵn sàng. Cần đo khoảng trễ reconnect và chọn chính sách phù hợp với mục tiêu phục hồi. Có thể kết hợp backoff cho lỗi lặp lại với tín hiệu phục hồi đáng tin cậy để cho phép một số probe sớm nhưng vẫn giới hạn concurrency.

## 7. Phối hợp timeout, retry và circuit breaker

Các cơ chế này xử lý những phần khác nhau:

| Cơ chế | Vai trò trong phục hồi pool | Điều cần kiểm tra |
| --- | --- | --- |
| Connect timeout | Giới hạn thời gian thiết lập kết nối mới | Không để thread chờ kết nối vô hạn |
| Validation timeout | Giới hạn thời gian kiểm tra connection cũ | Kết nối nghi ngờ được loại khi validation hết hạn |
| Query timeout | Giới hạn thời gian truy vấn | Request không giữ connection vô hạn khi database chậm |
| Retry/backoff | Thử lại lỗi tạm thời | Số lần và thời gian retry có giới hạn, có jitter |
| Circuit breaker | Tạm ngăn gọi database khi lỗi vượt ngưỡng | Probe phục hồi và đóng breaker đúng điều kiện |
| Pool acquisition timeout | Giới hạn thời gian chờ mượn connection | Request nhận kết quả rõ ràng khi pool cạn |

Ngân sách thời gian cần nhất quán. Nếu client deadline là 2 giây, pool acquisition timeout, connect timeout, validation và query timeout phải được phân bổ trong ngân sách đó. Không nên để mỗi tầng retry độc lập mà không tính tổng số lần gọi và tổng thời gian.

Khi breaker OPEN, request mới có thể bị chặn nhanh. Sau open duration, breaker chuyển HALF-OPEN và cho phép số probe giới hạn. Probe nên sử dụng đúng đường kết nối và quyền của ứng dụng. Nếu probe chỉ kiểm tra database process mà không kiểm tra primary ghi được, breaker có thể đóng quá sớm.

## 8. Transaction và request có kết quả chưa xác định

Khi database mất kết nối, một request có thể bị ngắt trước commit, trong lúc commit hoặc sau commit nhưng trước khi client nhận response. Không thể suy ra kết quả giao dịch chỉ từ lỗi kết nối.

| Thời điểm mất kết nối | Trạng thái có thể có | Cách xử lý |
| --- | --- | --- |
| Trước khi gửi câu lệnh | Chưa có thay đổi | Có thể thử lại nếu request còn hạn |
| Trong transaction trước commit | Transaction có thể rollback hoặc bị database hủy | Xác minh trạng thái transaction; không giả định đã commit |
| Trong lúc commit | Kết quả có thể chưa xác định ở client | Tra cứu bằng operation ID/idempotency key hoặc đối soát |
| Sau commit, trước response | Dữ liệu đã ghi nhưng client không nhận xác nhận | Không thực hiện lại hiệu ứng; truy vấn trạng thái |
| Sau khi trả connection về pool | Connection có thể hỏng sau đó | Pool phải phát hiện trước lần cấp tiếp theo hoặc xử lý lỗi khi sử dụng |

Với thao tác ghi quan trọng, nên dùng idempotency key hoặc mã giao dịch ổn định để client có thể tra cứu kết quả. Không retry mù một thao tác ghi chỉ vì connection reset. Nếu transaction đã commit nhưng response bị mất, retry không có idempotency có thể tạo bản ghi trùng.

Sau khi pool phục hồi, cần kiểm tra connection cũ không còn được sử dụng, transaction mở đã được rollback hoặc xác định, lock được giải phóng và dữ liệu nghiệp vụ được đối soát.

## 9. Quy trình kiểm thử pool recovery

Một bài kiểm thử nên giữ ứng dụng chạy xuyên suốt sự cố để kiểm tra khả năng tự phục hồi của pool, thay vì restart ứng dụng và vô tình xóa trạng thái lỗi.

1. Khởi động ứng dụng và database ở trạng thái khỏe; ghi baseline pool, DNS, endpoint, breaker và SLI.
2. Tạo tải đại diện để hình thành cả connection active lẫn idle.
3. Tạo lỗi có kiểm soát: dừng database, reset network, đóng socket, chuyển primary hoặc làm endpoint cũ không còn phục vụ.
4. Xác minh client phát hiện lỗi, phân loại connection và xử lý request đang chạy theo deadline.
5. Khôi phục database; xác nhận process, vai trò primary/replica, endpoint và quyền ghi theo tiêu chí.
6. Giữ nguyên tiến trình ứng dụng; quan sát pool loại connection stale và tạo kết nối mới.
7. Theo dõi số connection tạo mỗi giây, validation failures, pool waiters, retry, breaker và database load.
8. Gửi request đọc và ghi thử qua đúng ứng dụng; xác minh kết quả dữ liệu.
9. Xác minh mọi instance kết nối đến endpoint hiện hành và pool trở về trạng thái ổn định.
10. Đối soát transaction và request trong khoảng outage; kiểm tra không mất hoặc thực hiện trùng.
11. Giảm tải, quan sát backlog và xác nhận SLI/SLO trở lại ngưỡng.

Ghi riêng thời điểm database ready, thời điểm pool tạo connection hợp lệ, thời điểm query đầu tiên thành công và thời điểm dịch vụ phục hồi. Sự chênh lệch giữa các mốc cho biết thời gian client phát hiện, làm mới kết nối và khôi phục luồng nghiệp vụ.

## 10. Ma trận tình huống cần kiểm tra

| Tình huống | Cách tạo | Kết quả mong đợi |
| --- | --- | --- |
| Database restart giữ nguyên endpoint | Dừng rồi khởi động lại database | Pool loại socket cũ và tạo session mới |
| Database failover đổi endpoint | Chuyển primary sang node/IP khác | Client phân giải endpoint mới và kết nối đúng vai trò |
| Network reset nhưng database vẫn chạy | Reset các kết nối giữa ứng dụng và database | Pool phát hiện connection stale, không cấp lại vô hạn |
| Idle connection bị firewall đóng | Để connection nhàn rỗi vượt idle timeout của mạng | Validation hoặc max lifetime loại connection trước khi gây lỗi kéo dài |
| Database chỉ đọc sau phục hồi | Khôi phục replica nhưng chưa có primary ghi | Probe ghi không đạt; ứng dụng không tuyên bố pool sẵn sàng cho thao tác ghi |
| Credential hoặc certificate đổi | Cập nhật thông tin xác thực trong lúc phục hồi | Pool tạo session với credential/certificate hiện hành |
| Pool cạn sau outage | Giữ nhiều request chờ hoặc connection đang treo | Acquisition timeout giới hạn; pool tạo lại connection có kiểm soát |
| Reconnect storm | Khôi phục đồng thời nhiều instance | Backoff, jitter và giới hạn tạo connection bảo vệ database |
| Breaker còn OPEN | Database ready nhưng breaker chưa hết thời gian | HALF-OPEN probe đúng lúc và đóng khi đủ điều kiện |
| Mất response sau commit | Ngắt kết nối sau khi transaction commit | Client tra cứu trạng thái; không tạo giao dịch trùng |
| Một instance bị kẹt | Một ứng dụng giữ endpoint hoặc pool cũ | Metric theo instance phát hiện và cảnh báo |

Mỗi tình huống cần ghi target, thời gian tối đa, điều kiện dừng và cách gỡ fault. Thực hiện trên môi trường thử nghiệm có dữ liệu kiểm soát; không tạo lỗi trên database dùng chung nếu chưa có phạm vi và cơ chế bảo vệ rõ ràng.

## 11. Đo thời gian phục hồi

Để đánh giá pool recovery, cần phân biệt các mốc:

- t_failure: thời điểm bắt đầu sự cố database hoặc network.
- t_detected: thời điểm ứng dụng phát hiện connection lỗi.
- t_database_ready: thời điểm database sẵn sàng theo chức năng cần dùng.
- t_endpoint_updated: thời điểm client biết endpoint/primary hiện hành.
- t_pool_recovered: thời điểm pool có đủ số connection hợp lệ theo tiêu chí.
- t_first_query_success: thời điểm truy vấn ứng dụng đầu tiên thành công sau sự cố.
- t_service_recovered: thời điểm SLI và luồng nghiệp vụ trở lại ngưỡng.

Các khoảng đo hữu ích:

- Thời gian phát hiện lỗi = t_detected - t_failure.
- Thời gian database phục hồi = t_database_ready - t_failure.
- Độ trễ cập nhật endpoint = t_endpoint_updated - t_database_ready.
- Độ trễ phục hồi pool = t_pool_recovered - t_database_ready.
- Thời gian đến query thành công = t_first_query_success - t_database_ready.
- Thời gian phục hồi dịch vụ = t_service_recovered - t_failure.

Pool không nhất thiết phải đạt max size mới được coi là phục hồi. Tiêu chí nên dựa trên số connection hợp lệ và năng lực cần thiết cho tải mục tiêu, đồng thời xác minh waiters và lỗi đã trở về mức chấp nhận được. Ghi rõ định nghĩa pool recovered trước khi chạy để tránh thay đổi cách tính sau khi thấy kết quả.

Timestamp giữa các máy cần được đồng bộ; thời lượng bên trong cùng tiến trình nên dùng monotonic clock. Nếu clock skew hoặc telemetry gap làm không xác định được mốc, báo cáo phải nêu giới hạn thay vì ước lượng thời gian phục hồi.

## 12. Metric, log và bằng chứng cần thu thập

Theo dõi cả pool, database và luồng request:

- Total, active, idle và pending/waiting connections.
- Connection creation rate, validation failure, acquisition timeout và connection error.
- Connection age, idle duration, max lifetime eviction và số connection bị loại.
- DNS resolution, endpoint/IP, database role và thời điểm thay đổi.
- TCP connect, TLS handshake, authentication và protocol error.
- Query latency, query timeout, transaction commit/rollback và database connection count.
- Circuit breaker state, probe result, retry count và backoff duration.
- Request success/error/timeout, throughput, p95/p99 và queue backlog.
- Giao dịch chưa xác định, idempotency lookup và kết quả đối soát dữ liệu.

Metric nên dùng nhãn có tập giá trị giới hạn như service, instance group, database cluster, kết quả và loại lỗi. Tránh dùng connection ID, request ID hoặc user ID làm nhãn metric có độ đa dạng cao. Log và trace có thể chứa ID tương quan để điều tra một request cụ thể.

Dashboard cần cho thấy sự khác biệt giữa database ready và pool recovered. Ví dụ, database connection count có thể tăng nhưng pool active connection vẫn bằng không; hoặc pool báo total connection cao nhưng validation failure cũng cao. Chỉ số tổng không đủ nếu không biết bao nhiêu connection thực sự dùng được.

## 13. Ví dụ: pool 40 connection sau database restart

Giả sử một API có pool tối đa 40 connection. Database bị restart trong hai phút. Khi database báo ready, ứng dụng vẫn timeout vì pool giữ socket cũ. Các request liên tục lấy connection stale và trả lỗi; một số connection chỉ được loại sau khi truy vấn thất bại.

Một cấu hình phục hồi có thể đặt:

- Validation timeout hữu hạn khi connection idle vượt ngưỡng.
- Loại bỏ connection khi driver nhận lỗi mạng/protocol được phân loại là connection-fatal.
- Max lifetime thấp hơn giới hạn idle của hạ tầng, có jitter.
- Giới hạn số connection mới được tạo đồng thời.
- Backoff có jitter khi kết nối mới thất bại.
- Acquisition timeout để request không chờ vô hạn.

Trong diễn tập, ghi lại số connection hợp lệ trước outage, số stale bị loại, số connection mới, thời điểm pool đạt năng lực phục vụ mục tiêu và số request thất bại trong giai đoạn chuyển tiếp. Sau đó chạy truy vấn đọc/ghi mẫu, kiểm tra transaction và đối soát dữ liệu.

Nếu database ready ở phút thứ 2 nhưng pool chỉ có connection hợp lệ ở phút thứ 5, độ trễ pool recovery là 3 phút. Nếu request nghiệp vụ chỉ đạt SLI ở phút thứ 7 do backlog và retry, service recovery là 7 phút kể từ mốc sự cố. Các mốc này cần được báo cáo riêng.

## 14. Những lỗi thiết kế và kiểm thử thường gặp

- Coi database readiness là bằng chứng pool đã có connection hợp lệ.
- Restart ứng dụng trong bài test, làm mất trạng thái stale cần kiểm tra.
- Không phân loại lỗi kết nối với lỗi SQL/nghiệp vụ nên loại connection sai hoặc giữ connection hỏng.
- Validation không có timeout, làm request chờ vô hạn.
- Không làm mới DNS hoặc endpoint sau failover.
- Không xác minh primary/replica role và quyền ghi.
- Tạo lại toàn bộ pool cùng lúc, gây reconnect storm.
- Retry ở nhiều tầng không có ngân sách tổng.
- Để pool giữ connection cũ sau khi credential hoặc certificate đổi.
- Chỉ đo pool total thay vì số connection thực sự hợp lệ.
- Không xử lý transaction có kết quả chưa xác định sau khi mất kết nối.
- Tuyên bố phục hồi khi query nhẹ thành công nhưng workload ghi và SLI vẫn lỗi.

## 15. Checklist xác minh connection pool recovery

- [ ] Database đã sẵn sàng theo đúng loại thao tác cần dùng, gồm cả vai trò và quyền ghi.
- [ ] Client phân giải đúng endpoint hiện hành sau restart hoặc failover.
- [ ] Connection stale được phát hiện, loại bỏ và không cấp lại cho request.
- [ ] Validation và connect timeout có giới hạn.
- [ ] Pool tạo lại kết nối trong giới hạn, có backoff/jitter và không tạo reconnect storm.
- [ ] Circuit breaker và retry chuyển trạng thái theo kết quả probe và ngân sách thời gian.
- [ ] Mọi instance có pool hoạt động với endpoint và credential hiện hành.
- [ ] Pool có đủ connection hợp lệ cho tải mục tiêu; waiters và acquisition timeout ở mức chấp nhận được.
- [ ] Request đọc/ghi đầu cuối thành công và SLI trở lại ngưỡng trong mục tiêu.
- [ ] Transaction, request và giao dịch có kết quả chưa xác định được đối soát.
- [ ] Không có connection leak, thread chờ hoặc backlog tăng không kiểm soát.
- [ ] Bằng chứng ghi được database ready, pool recovered, query success và service recovered.

Database hoạt động lại chỉ tạo điều kiện để client kết nối; connection pool còn phải loại bỏ trạng thái cũ, làm mới endpoint và session, tạo kết nối trong giới hạn, rồi chứng minh truy vấn và giao dịch hoạt động đúng. Khi kiểm thử cả thời gian pool phục hồi lẫn tính toàn vẹn dữ liệu sau outage, nhóm có thể xác định chính xác khoảng gián đoạn mà người dùng còn chịu ảnh hưởng và cải thiện khả năng phục hồi của dịch vụ.
