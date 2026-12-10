# Dependency không sẵn sàng, phản hồi chậm hoặc lỗi từng phần

## Mục tiêu bài học

Trong kiểm thử độ tin cậy (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), một ứng dụng hiếm khi hoạt động độc lập. Các hành trình nghiệp vụ thường gọi cơ sở dữ liệu, dịch vụ thanh toán, hệ thống định danh, API đối tác, message broker, object storage hoặc dịch vụ tìm kiếm. Khi một dependency không sẵn sàng, phản hồi chậm hoặc chỉ hoàn thành một phần công việc, lỗi có thể lan truyền qua nhiều lớp và làm suy giảm toàn bộ hành trình.

Bài học này hướng dẫn cách nhận diện và kiểm thử ba nhóm sự cố phổ biến: dependency không thể truy cập hoặc từ chối phục vụ; dependency phản hồi chậm hoặc timeout; dependency trả dữ liệu thiếu, sai định dạng, không nhất quán hoặc chỉ hoàn tất một phần. Trọng tâm là xác định kết quả nghiệp vụ thực tế, giới hạn thời gian chờ, phân loại lỗi, kiểm soát retry và fallback, bảo vệ tài nguyên, rồi thu thập bằng chứng để đánh giá SLI/SLO và khả năng phục hồi.

Sau bài học, bạn có thể:

- Phân loại lỗi kết nối, lỗi giao thức, lỗi HTTP, timeout và phản hồi nghiệp vụ bất thường.
- Phân biệt dependency không sẵn sàng, phản hồi chậm và lỗi từng phần.
- Thiết kế timeout theo ngân sách thời gian của toàn hành trình.
- Xác định lỗi nào có thể retry, lỗi nào cần fallback và lỗi nào phải đối soát.
- Kiểm tra dữ liệu trả về về cấu trúc, tính đầy đủ, tính hợp lệ và tính nhất quán.
- Xây dựng fault injection và dependency simulation để tái hiện lỗi có kiểm soát.
- Đánh giá tác động đến latency, error rate, throughput, backlog, dữ liệu và SLI/SLO.
- Xác minh hệ thống phục hồi sau khi dependency trở lại bình thường.

## 1. Vai trò của dependency và phạm vi lỗi

Dependency là thành phần mà một dịch vụ cần gọi hoặc cần nhận dữ liệu để hoàn thành một hành trình. Dependency có thể nằm trong cùng hệ thống hoặc thuộc nhà cung cấp bên ngoài. Một dependency có thể cung cấp dữ liệu, thực hiện thao tác ghi, xác thực danh tính, lưu trữ tệp, chuyển tiếp sự kiện hoặc xử lý một bước nghiệp vụ.

Ví dụ, hành trình đặt hàng có thể gồm:

1. API nhận yêu cầu và xác thực người dùng.
2. Inventory service kiểm tra và giữ hàng.
3. Payment service yêu cầu cổng thanh toán xử lý giao dịch.
4. Order service ghi nhận đơn.
5. Message broker chuyển sự kiện đến hệ thống thông báo và phân tích.
6. Search service cập nhật dữ liệu tra cứu.

Mỗi dependency có cách lỗi và mức độ quan trọng khác nhau. Nếu dịch vụ gợi ý sản phẩm không sẵn sàng, ứng dụng có thể bỏ phần gợi ý mà vẫn cho phép đặt hàng. Nếu hệ thống kiểm tra tồn kho không thể xác nhận số lượng, ứng dụng có thể không được phép xác nhận đơn. Nếu cổng thanh toán timeout sau khi đã nhận yêu cầu, kết quả có thể chưa xác định và cần đối soát trước khi gửi lại.

Vì vậy, không nên áp dụng một hành vi lỗi chung cho mọi dependency. Cần xác định dependency nào là bắt buộc, dependency nào có thể thay thế, dependency nào có thể xử lý bất đồng bộ và dependency nào tạo side effect không thể lặp tùy tiện.

### 1.1 Ba nhóm tình huống chính

| Nhóm tình huống | Biểu hiện | Rủi ro chính |
|---|---|---|
| Không sẵn sàng | DNS lỗi, kết nối bị từ chối, connection reset, HTTP 5xx, service unavailable, circuit breaker mở | Request không thể hoàn tất hoặc lỗi lan truyền sang caller |
| Phản hồi chậm | Độ trễ tăng, request bị treo, queue chờ dài, timeout ở client hoặc gateway | Thread, connection và request tích tụ; retry khuếch đại tải |
| Lỗi từng phần | Thiếu trường, thiếu bản ghi, kết quả một phần, dữ liệu cũ, một partition lỗi, trạng thái nghiệp vụ chưa hoàn tất | Caller hiểu nhầm dữ liệu hoặc xác nhận sai kết quả nghiệp vụ |

Ba nhóm có thể xuất hiện đồng thời. Một dependency có thể phản hồi chậm rồi timeout, hoặc trả HTTP 200 nhưng nội dung chỉ có một phần dữ liệu. Cần phân loại dựa trên bằng chứng ở cả tầng giao tiếp lẫn tầng nghiệp vụ.

### 1.2 Phân biệt lỗi của dependency và lỗi của caller

Không phải mọi request thất bại đều chứng minh dependency bị lỗi. Caller có thể gửi dữ liệu không hợp lệ, hết thời gian chờ quá ngắn, hết connection pool cục bộ hoặc gặp lỗi DNS ở môi trường của chính nó.

Khi điều tra, so sánh:

- trạng thái health và metric của dependency;
- lỗi ở client gọi dependency;
- DNS, TLS, network path và gateway;
- số request đã gửi, số request dependency nhận và số response được trả;
- log/trace ở hai phía nếu có;
- các caller khác có gặp cùng lỗi không;
- lỗi có chỉ xảy ra với một route, một tenant hoặc một vùng không.

Nếu chỉ một caller gặp timeout trong khi dependency và caller khác bình thường, cần kiểm tra connection pool, network path, cấu hình timeout và tải cục bộ trước khi kết luận dependency mất khả dụng.

## 2. Dependency không sẵn sàng

Dependency không sẵn sàng có nghĩa caller không thể sử dụng dependency trong thời điểm cần thiết. Tình huống này có thể xuất hiện ở nhiều lớp.

### 2.1 Các dạng lỗi thường gặp

- **DNS resolution failure:** không phân giải được tên host hoặc nhận kết quả DNS không hợp lệ.
- **Connection refused:** đích từ chối kết nối, thường do không có listener hoặc cổng không nhận kết nối.
- **Connection reset:** kết nối bị đóng bất ngờ trong khi đang trao đổi dữ liệu.
- **TLS handshake failure:** không thiết lập được kênh TLS do chứng chỉ, cấu hình hoặc giao thức.
- **Network unreachable:** đường mạng không thể tiếp cận đích.
- **HTTP 5xx:** máy chủ hoặc gateway báo lỗi khi xử lý request.
- **HTTP 429:** dependency giới hạn lưu lượng hoặc quota đã bị vượt.
- **Service discovery failure:** registry hoặc endpoint discovery không trả về instance có thể dùng.
- **Circuit breaker OPEN:** caller chủ động từ chối gọi dependency vì lịch sử lỗi hoặc chậm vượt ngưỡng.
- **Credential hoặc authorization failure:** dependency từ chối do quyền hoặc thông tin xác thực không hợp lệ.

Các lỗi này không có cùng cách xử lý. Ví dụ, 429 có thể cần chờ theo Retry-After; 401/403 thường cần sửa credential hoặc quyền; 400 thường là lỗi request; 503 có thể là lỗi tạm thời; connection refused có thể phục hồi khi instance khởi động lại nhưng retry liên tục vẫn có thể làm tăng tải.

### 2.2 Kiểm tra khả năng xử lý khi dependency mất kết nối

Một kịch bản kiểm thử nên xác định trước:

- dependency nào bị làm mất kết nối;
- phạm vi ảnh hưởng: một instance, một endpoint, một vùng hoặc toàn bộ dependency;
- hành trình nào đang sử dụng dependency;
- tải nền và mức tải cần duy trì;
- hành vi mong đợi của caller;
- giới hạn thời gian và điều kiện dừng;
- cách xác minh dependency được phục hồi.

Ví dụ, làm Inventory API từ chối kết nối trong một khoảng thời gian. Xác minh rằng:

1. Caller nhận biết lỗi trong thời gian timeout đã định.
2. Request không giữ thread hoặc connection vô hạn.
3. Retry có giới hạn và chỉ áp dụng với lỗi được chọn.
4. Circuit breaker mở theo ngưỡng nếu lỗi kéo dài.
5. Hành trình không phụ thuộc inventory vẫn hoạt động.
6. Hành trình cần xác nhận tồn kho không báo thành công sai.
7. Khi dependency trở lại, caller phục hồi theo chính sách và không tạo tải đột biến.

### 2.3 Hành vi theo mức độ quan trọng

| Loại dependency | Hành vi có thể phù hợp | Điều cần bảo vệ |
|---|---|---|
| Bắt buộc để xác nhận giao dịch | Từ chối hoặc giữ trạng thái chờ xác minh | Không xác nhận nghiệp vụ khi chưa có dữ liệu cần thiết |
| Có thể thay thế bằng dữ liệu dự phòng | Dùng nguồn dự phòng có kiểm tra freshness | Không dùng dữ liệu cũ vượt giới hạn |
| Chức năng phụ | Bỏ qua có kiểm soát hoặc xử lý sau | Luồng chính vẫn đáp ứng SLO |
| Xử lý bất đồng bộ | Ghi công việc bền vững vào queue/outbox | Không trả accepted nếu chưa lưu được công việc |
| Nhà cung cấp tạo side effect | Chuyển sang UNKNOWN và đối soát | Không gửi lại thao tác gây tác động trùng |

Fallback không phải lúc nào cũng tốt hơn từ chối. Nếu fallback làm mất tính đúng đắn, gây sai lệch số dư hoặc xác nhận tồn kho không chính xác, từ chối có thông tin rõ ràng có thể là hành vi an toàn hơn.

## 3. Dependency phản hồi chậm

Một dependency chậm có thể nguy hiểm hơn một dependency từ chối nhanh. Khi lỗi nhanh, caller có thể giải phóng tài nguyên và trả lỗi có kiểm soát. Khi dependency giữ kết nối lâu, nhiều request cùng chờ có thể chiếm thread, connection, bộ nhớ và queue.

### 3.1 Nguồn gây chậm

- CPU hoặc bộ nhớ của dependency bị bão hòa.
- Database query chậm, lock wait hoặc I/O cao.
- Network latency tăng hoặc packet loss gây truyền lại.
- Queue nội bộ tăng và worker không xử lý kịp.
- Một downstream dependency khác của dependency đang chậm.
- Connection pool hoặc thread pool của dependency cạn.
- Tác vụ batch, backup hoặc compaction cạnh tranh tài nguyên.
- Request payload lớn hoặc truy vấn có độ phức tạp tăng theo dữ liệu.
- Retry ở nhiều tầng tạo ra nhiều request vật lý hơn.

Cần phân biệt thời gian chờ ở từng lớp: DNS, kết nối, TLS, gửi request, chờ response header, đọc response body và xử lý dữ liệu. Một timeout tổng không cho biết giai đoạn nào đang chiếm thời gian.

### 3.2 Timeout phải dựa trên ngân sách toàn hành trình

Timeout của một dependency cần nằm trong deadline tổng của hành trình. Nếu API có deadline 2 giây, không thể đặt ba dependency nối tiếp mỗi dependency timeout 2 giây rồi kỳ vọng toàn hành trình hoàn tất trong 2 giây.

Có thể phân bổ ngân sách như sau:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| Xác thực và xử lý đầu vào | 150 ms |
| Gọi Inventory API | 500 ms |
| Gọi Payment API | 700 ms |
| Ghi nhận và hoàn tất response | 250 ms |
| Dự phòng cho network/scheduling | 400 ms |
| Tổng | 2.000 ms |

Các con số chỉ minh họa. Cần dựa trên phân bố latency, SLO, hành trình thực tế và khả năng của dependency. Nếu một thao tác được retry, phải tính cả số lần gọi và thời gian backoff vào ngân sách.

Một quy tắc quan trọng là timeout của dependency phải ngắn hơn thời gian còn lại của request. Nếu request đã gần hết deadline, không nên bắt đầu một lần retry mới không thể hoàn tất trong thời gian còn lại.

### 3.3 Các loại timeout cần phân biệt

- **Connection timeout:** thời gian tối đa để thiết lập kết nối.
- **Read/response timeout:** thời gian chờ dữ liệu phản hồi.
- **Request/operation timeout:** giới hạn tổng thời gian cho một thao tác client.
- **Pool acquisition timeout:** thời gian chờ lấy connection từ pool.
- **Gateway timeout:** giới hạn ở proxy hoặc API gateway.
- **Application deadline:** thời hạn tổng của hành trình nghiệp vụ.

Nếu pool acquisition timeout xảy ra trước khi request được gửi, dependency có thể chưa nhận request. Nếu read timeout xảy ra sau khi request đã được gửi, dependency có thể đã xử lý side effect nhưng response chưa đến caller. Hai trường hợp này cần cách retry khác nhau.

### 3.4 Kiểm thử latency tăng dần và timeout

Không chỉ thử dependency phản hồi ngay hoặc treo vô hạn. Nên tạo nhiều mức latency:

1. Latency thấp hơn ngưỡng bình thường.
2. Latency gần p95/p99 mục tiêu.
3. Latency vượt timeout của client.
4. Latency vượt deadline tổng của hành trình.
5. Latency thay đổi theo burst hoặc chỉ một tỷ lệ request.

Quan sát p50/p95/p99, timeout rate, số request đang chờ, pool utilization và throughput. Xác minh caller không tạo queue không giới hạn và không giữ tài nguyên sau khi hết deadline.

### 3.5 Deadline propagation

Trong một chuỗi service-to-service, caller có thể truyền deadline hoặc thời gian còn lại đến downstream. Dependency không nên tiếp tục xử lý công việc không còn giá trị sau khi caller đã hết thời gian chờ, nếu thao tác có thể hủy an toàn.

Cần xác định:

- deadline được truyền qua header, context hoặc cơ chế RPC nào;
- downstream có tôn trọng deadline không;
- timeout cục bộ có bị dài hơn deadline upstream không;
- cancellation có truyền xuống tác vụ đang chạy không;
- side effect đã xảy ra trước cancellation được xử lý thế nào.

Cancellation không bảo đảm thao tác remote đã dừng. Với thao tác ghi hoặc thanh toán, caller vẫn phải đối soát kết quả nếu request đã được gửi trước khi timeout.

## 4. Lỗi từng phần và phản hồi không hợp lệ

Dependency có thể trả về HTTP 200 hoặc mã thành công khác nhưng nội dung không đủ để caller hoàn tất nghiệp vụ. Đây là nhóm lỗi dễ bị bỏ sót nếu test chỉ kiểm tra status code.

### 4.1 Các dạng lỗi từng phần

- Thiếu trường bắt buộc trong JSON.
- Một số bản ghi bị thiếu trong danh sách.
- Một số partition hoặc shard không trả dữ liệu.
- Response bị cắt giữa chừng hoặc không parse được.
- Schema version không tương thích.
- Dữ liệu có giá trị ngoài miền hợp lệ.
- Response có ID không khớp request.
- Timestamp quá cũ hoặc sequence lùi so với trạng thái đã biết.
- Một phần thao tác thành công, phần khác thất bại.
- Dependency trả HTTP 200 nhưng nhúng mã lỗi nghiệp vụ trong body.
- Một số bản ghi có trạng thái pending hoặc unknown.
- Tổng số lượng hoặc checksum không khớp với metadata.

### 4.2 Kiểm tra response theo nhiều lớp

Không nên dừng ở việc response parse được. Kiểm tra theo các lớp:

1. **Transport:** request có hoàn tất và body có được nhận đầy đủ không?
2. **Protocol:** status code, content type, encoding và header có hợp lệ không?
3. **Schema:** trường bắt buộc, kiểu dữ liệu và version có đúng không?
4. **Semantic validation:** giá trị có nằm trong miền nghiệp vụ hợp lệ không?
5. **Completeness:** có đủ bản ghi hoặc thành phần bắt buộc không?
6. **Consistency:** các trường và trạng thái có khớp nhau không?
7. **Freshness:** dữ liệu có đủ mới cho quyết định hiện tại không?
8. **Business outcome:** dữ liệu có cho phép hoàn tất hành trình không?

Ví dụ, Inventory API trả 200 với danh sách gồm 8 sản phẩm trong khi request yêu cầu 10 SKU. Caller cần xác định hợp đồng API có cho phép kết quả partial hay không. Nếu 2 SKU thiếu vì không tồn tại, response cần biểu diễn rõ. Nếu 2 SKU thiếu do shard không phản hồi, caller không được hiểu là sản phẩm không tồn tại.

### 4.3 Phân biệt “không có dữ liệu” và “không lấy được dữ liệu”

Đây là một khác biệt nghiệp vụ quan trọng:

- **Not found:** dependency xác nhận đối tượng không tồn tại.
- **Empty result:** truy vấn thành công và kết quả thực sự rỗng.
- **Unavailable:** không thể truy cập nguồn dữ liệu.
- **Partial:** một phần kết quả có sẵn, phần khác chưa lấy được.
- **Stale:** dữ liệu có sẵn nhưng cũ hơn giới hạn cho phép.
- **Unknown:** chưa đủ bằng chứng để kết luận.

Không chuyển lỗi kết nối thành empty result. Ví dụ, nếu API tra cứu tồn kho không khả dụng, trả về số lượng bằng 0 có thể làm caller từ chối đơn hàng sai; trả về số lượng mặc định lớn có thể gây bán vượt tồn. Hãy giữ trạng thái unavailable/unknown và áp dụng chính sách phù hợp.

### 4.4 Schema validation và contract testing

Contract test giúp kiểm tra caller và dependency thống nhất về cấu trúc, kiểu dữ liệu, trường bắt buộc, mã lỗi và ngữ nghĩa response.

Nên kiểm tra:

- trường bắt buộc có mặt;
- kiểu dữ liệu đúng;
- enum và version được hỗ trợ;
- trường nullable có quy tắc rõ;
- response tương ứng với request ID hoặc correlation ID;
- lỗi được biểu diễn theo schema đã thống nhất;
- trường mới hoặc trường không biết có được xử lý tương thích;
- response partial có metadata mô tả phần thiếu;
- timestamp/version không vi phạm freshness hoặc monotonicity nếu yêu cầu.

Contract test không thay thế fault injection. Contract test xác minh hợp đồng dữ liệu; fault test xác minh hành vi khi dependency vi phạm hoặc không thể đáp ứng hợp đồng.

## 5. Phân loại lỗi để chọn cách xử lý

Chọn retry, fallback hay từ chối dựa trên loại lỗi, khả năng phục hồi và side effect. Không nên retry mọi exception hoặc mọi mã lỗi.

| Loại lỗi | Ví dụ | Hành vi thường cần xem xét |
|---|---|---|
| Lỗi kết nối tạm thời | Connection reset, network interruption | Retry giới hạn nếu thao tác an toàn và còn deadline |
| Dependency quá tải | 429, 503, queue saturated | Backoff, Retry-After, rate limit hoặc fail fast |
| Timeout trước khi gửi request | Pool acquisition timeout | Có thể thử lại khi tài nguyên caller được giải phóng |
| Timeout sau khi gửi request | Read timeout sau khi upstream nhận request | Tra cứu/đối soát trước khi lặp side effect |
| Lỗi request | 400, schema validation failure | Không retry nếu payload không đổi |
| Lỗi quyền | 401, 403 | Không retry liên tục; sửa credential hoặc quyền |
| Không tìm thấy | 404 theo hợp đồng | Xử lý như kết quả nghiệp vụ đã xác định |
| Phản hồi sai schema | Thiếu trường hoặc kiểu sai | Cách ly response, ghi nhận contract violation; không tự tạo dữ liệu mặc định |
| Kết quả partial | Một phần shard hoặc bản ghi thất bại | Chỉ chấp nhận nếu hợp đồng và nghiệp vụ cho phép |
| Dữ liệu stale | Replica lag, cache cũ | Hiển thị freshness hoặc chuyển nguồn; chặn quyết định nhạy cảm nếu cần |

### 5.1 Retry có điều kiện

Retry phù hợp khi lỗi có khả năng tạm thời, thao tác có thể lặp an toàn và thời gian còn lại đủ để thử lại. Các điều kiện cần xác định:

- danh sách lỗi được retry;
- số lần thử tối đa;
- backoff và jitter;
- deadline tổng;
- retry budget theo dependency hoặc hành trình;
- idempotency key cho thao tác ghi;
- cách xử lý kết quả không xác định.

Retry có thể khuếch đại tải. Nếu nhiều tầng cùng retry, một request logic có thể tạo nhiều request vật lý. Ghi rõ tầng nào sở hữu retry và đo attempt count.

### 5.2 Fallback có giới hạn

Fallback phù hợp khi kết quả thay thế vẫn an toàn và có ý nghĩa nghiệp vụ. Ví dụ, trang sản phẩm có thể bỏ phần gợi ý khi Recommendation API lỗi. Tuy nhiên, không nên dùng cache cũ cho số dư hoặc tồn kho nếu dữ liệu stale có thể dẫn đến quyết định sai.

Fallback phải thể hiện trạng thái degraded, nguồn dữ liệu và freshness nếu điều đó ảnh hưởng người dùng hoặc caller. Không trả một giá trị mặc định giống kết quả thành công khi dependency không cung cấp đủ bằng chứng.

### 5.3 Fail fast và load shedding

Nếu dependency không sẵn sàng hoặc đang quá tải, từ chối nhanh có thể bảo vệ tài nguyên của caller. Cần trả mã lỗi có thể phân loại, kèm Retry-After nếu phù hợp. Không giữ request chờ vô hạn.

Khi một dependency không bắt buộc, caller có thể bỏ qua chức năng phụ. Khi dependency bắt buộc để bảo đảm tính đúng đắn, caller cần từ chối hoặc giữ trạng thái chờ. Quyết định phải xuất phát từ yêu cầu nghiệp vụ.

## 6. Phối hợp timeout, retry, circuit breaker và bulkhead

Các cơ chế bảo vệ cần phối hợp. Mỗi cơ chế giải quyết một phần khác nhau:

- Timeout giới hạn thời gian chờ.
- Retry xử lý lỗi tạm thời có thể lặp an toàn.
- Circuit breaker ngăn tiếp tục gọi dependency đang lỗi hoặc chậm.
- Bulkhead giới hạn số request đồng thời và cô lập tài nguyên.
- Rate limiter giới hạn tốc độ tạo request.
- Backpressure báo upstream giảm tốc độ khi năng lực xử lý không đủ.

Một cấu hình riêng lẻ có thể đúng nhưng kết hợp sai. Ví dụ, timeout 2 giây cộng ba lần retry và backoff có thể khiến tổng thời gian vượt deadline 3 giây. Retry nằm bên trong bulkhead có thể giữ permit trong suốt thời gian chờ. Circuit breaker đặt ở lớp ngoài có thể đếm cả chuỗi retry như một lần gọi, trong khi đặt ở lớp trong có thể đếm từng attempt.

Cần xác định thứ tự decorator và kiểm thử hành vi thực tế.

### 6.1 Bảng câu hỏi kiểm thử

| Cơ chế | Khi dependency không sẵn sàng | Khi dependency chậm | Khi response sai hoặc partial |
|---|---|---|---|
| Timeout | Lỗi được phát hiện trong giới hạn | Request không chờ vô hạn | Parse/validation có deadline rõ |
| Retry | Chỉ retry lỗi tạm thời an toàn | Không retry làm vượt deadline | Chỉ retry nếu hợp đồng cho biết lỗi có thể tạm thời |
| Circuit breaker | Mở khi lỗi vượt ngưỡng | Có thể tính slow-call rate | Không nên coi lỗi dữ liệu caller là dependency failure nếu chính sách không yêu cầu |
| Bulkhead | Giới hạn request đang chờ | Ngăn thread/connection bị chiếm hết | Giới hạn xử lý response lớn hoặc bất thường |
| Rate limiter | Hạn chế lưu lượng khi dependency phục hồi | Tránh tạo thêm tải | Hạn chế request gây tải validation không cần thiết |
| Fallback | Chỉ dùng phương án thay thế an toàn | Có thể trả dữ liệu dự phòng có freshness | Không biến response sai thành dữ liệu hợp lệ |

### 6.2 Ngân sách retry và deadline

Ví dụ, hành trình có deadline 1.500 ms, lời gọi dependency có timeout 400 ms và tối đa hai lần thử. Nếu lần đầu dùng hết 400 ms, backoff 100 ms và lần thứ hai dùng 400 ms, tổng đã là 900 ms, chưa kể xử lý và network overhead. Cần bảo đảm các lần thử còn lại vẫn nằm trong deadline tổng.

Nếu thời gian còn lại thấp hơn mức cần thiết cho một lần thử, hãy dừng retry và trả trạng thái phù hợp. Không bắt đầu một lần gọi mới chỉ để nhận timeout ngay sau đó.

## 7. Thiết kế dependency simulation và fault injection

Để kiểm thử có thể lặp lại, nên dùng dependency giả lập hoặc công cụ tiêm lỗi có thể điều khiển được. Có thể dùng mock server, service virtualization, proxy fault injection hoặc test double ở tầng client tùy phạm vi cần kiểm tra.

Dependency simulation nên hỗ trợ các hành vi:

- từ chối kết nối;
- đóng kết nối giữa chừng;
- chờ một khoảng thời gian rồi trả response;
- trả HTTP status cụ thể;
- trả body sai JSON hoặc sai schema;
- trả response thiếu trường;
- trả dữ liệu cũ hoặc sequence lùi;
- trả kết quả partial;
- trả thành công sau một số lần lỗi;
- thực hiện side effect rồi làm mất response;
- giới hạn tốc độ hoặc trả 429;
- thay đổi hành vi theo tỷ lệ request.

Không nên chỉ mock method trả exception nếu mục tiêu là kiểm tra HTTP client, connection pool, TLS, serialization hoặc gateway. Chọn lớp mô phỏng tương ứng với giả thuyết.

### 7.1 Ma trận fault

| Fault | Cách tạo | Bằng chứng cần xác minh |
|---|---|---|
| Dependency down | Dừng server giả lập hoặc từ chối kết nối | Connection error, timeout, breaker state |
| Connection reset | Đóng socket khi request/response đang chạy | Client nhận reset và giải phóng tài nguyên |
| Latency injection | Delay response theo phân bố đã chọn | p95/p99, timeout rate, queue và pool |
| HTTP 429 | Trả quota exceeded và Retry-After | Caller tuân thủ backoff, không retry dồn |
| HTTP 5xx | Trả lỗi server theo tỷ lệ | Retry/circuit breaker hoạt động theo chính sách |
| Invalid JSON | Trả body không parse được | Lỗi được phân loại, không tạo dữ liệu mặc định |
| Missing field | Bỏ trường bắt buộc | Contract validation phát hiện |
| Partial result | Chỉ trả một phần bản ghi hoặc shard | Caller biểu diễn partial/unavailable chính xác |
| Stale response | Trả version hoặc timestamp cũ | Freshness policy được áp dụng |
| Side effect then timeout | Ghi nhận thao tác rồi không trả response | UNKNOWN/reconciliation, không tạo tác động trùng |

### 7.2 Xác định phạm vi và điều kiện dừng

Trước khi tiêm fault, xác định target, thời lượng, tỷ lệ request chịu tác động, tải nền và điều kiện dừng. Dùng môi trường thử nghiệm cô lập hoặc phạm vi đã được cho phép. Có cơ chế cleanup và xác minh dependency đã trở lại trạng thái bình thường.

Dừng thử nghiệm nếu hành trình thiết yếu vượt ngưỡng an toàn, dữ liệu có dấu hiệu mất hoặc trùng, tài nguyên môi trường chạm giới hạn, hoặc công cụ tiêm lỗi mất khả năng xác minh trạng thái. Nếu trạng thái fault không rõ, không coi lần chạy là hợp lệ cho đến khi đối soát.

## 8. Kịch bản kiểm thử dependency không sẵn sàng

Ví dụ với Inventory API:

**Giả thuyết:** khi Inventory API không sẵn sàng, hệ thống không xác nhận đơn dựa trên tồn kho chưa được xác minh; request không giữ tài nguyên vô hạn; các chức năng không phụ thuộc inventory tiếp tục hoạt động.

Quy trình:

1. Đo baseline: request rate, latency, tỷ lệ xác nhận đơn, connection pool và thread.
2. Duy trì tải đại diện cho hành trình đặt hàng và các chức năng độc lập.
3. Làm Inventory API từ chối kết nối hoặc trả 503 theo tỷ lệ đã định.
4. Xác minh caller nhận lỗi trong timeout.
5. Xác minh retry có giới hạn và circuit breaker chuyển trạng thái theo cấu hình.
6. Kiểm tra bulkhead không để request inventory chiếm hết thread của các hành trình khác.
7. Kiểm tra đơn không được xác nhận khi điều kiện tồn kho bắt buộc chưa đạt.
8. Khôi phục dependency và theo dõi breaker, retry, backlog và SLI.
9. Đối soát các đơn ở trạng thái chờ để bảo đảm không mất hoặc nhân đôi thao tác.

Tiêu chí đạt không phải tất cả request đều thành công. Tiêu chí là hành vi suy giảm phù hợp với nghiệp vụ, tài nguyên được bảo vệ và hệ thống phục hồi sau khi dependency trở lại.

## 9. Kịch bản kiểm thử dependency phản hồi chậm

Giả sử Payment API có latency tăng từ mức bình thường lên cao hơn timeout của client.

Quy trình:

1. Đo phân bố latency và deadline của hành trình thanh toán.
2. Dùng dependency simulator tạo latency theo các mức dưới, gần và vượt timeout.
3. Duy trì tải ổn định và theo dõi số request đang chờ.
4. Xác minh timeout của client và gateway không mâu thuẫn.
5. Đếm số lần retry vật lý cho mỗi giao dịch logic.
6. Kiểm tra circuit breaker có tính slow calls theo ngưỡng đã cấu hình.
7. Xác minh thread, connection và queue không tăng không giới hạn.
8. Mô phỏng dependency xử lý giao dịch nhưng phản hồi về trễ hoặc bị mất.
9. Kiểm tra trạng thái UNKNOWN và quy trình reconciliation.
10. Giảm latency về bình thường và xác minh hệ thống phục hồi không tạo retry burst.

Đối với thanh toán, timeout không chứng minh giao dịch chưa xảy ra. Dùng transaction reference hoặc idempotency key để tra cứu trước khi gửi lại. Không chuyển trạng thái thành thất bại chắc chắn chỉ vì client không nhận được response.

## 10. Kịch bản kiểm thử lỗi từng phần và phản hồi sai

Giả sử Search API trả HTTP 200 nhưng thiếu một số kết quả, hoặc Inventory API trả dữ liệu không có trường version.

Quy trình:

1. Ghi lại request, tập dữ liệu kỳ vọng và contract version.
2. Cho simulator trả response đầy đủ để xác minh đường bình thường.
3. Bỏ một trường bắt buộc hoặc thay kiểu dữ liệu.
4. Trả danh sách thiếu một số phần tử và metadata partial.
5. Trả dữ liệu stale hoặc sequence thấp hơn trạng thái đã biết.
6. Xác minh schema validation và semantic validation phát hiện bất thường.
7. Kiểm tra caller không biến lỗi thành empty result hoặc giá trị mặc định có vẻ hợp lệ.
8. Xác minh phản hồi thể hiện partial, stale, unavailable hoặc unknown đúng trường hợp.
9. Khôi phục response hợp lệ và kiểm tra cache/index được cập nhật đúng.
10. Đối soát kết quả nghiệp vụ để phát hiện dữ liệu thiếu, trùng hoặc sai.

Nếu hợp đồng cho phép partial result, cần kiểm tra metadata cho biết số phần thành công, số phần lỗi và cách truy vấn lại phần thiếu. Nếu hợp đồng yêu cầu kết quả đầy đủ, caller cần từ chối kết quả không đầy đủ thay vì giả định phần thiếu không tồn tại.

## 11. Kiểm tra tính nhất quán và side effect

Một dependency có thể thực hiện side effect dù caller nhận timeout hoặc response lỗi. Ví dụ, Payment API đã ghi nhận thanh toán nhưng gateway mất response. Caller gửi lại và có thể tạo giao dịch thứ hai nếu không có idempotency.

Với thao tác ghi, cần kiểm tra:

- idempotency key hoặc business transaction ID;
- external reference được lưu bền vững;
- trạng thái operation khi timeout;
- cách tra cứu kết quả cuối;
- quy tắc retry và thời gian giữ key;
- xử lý callback đến trễ hoặc trùng;
- reconciliation khi không thể xác định kết quả;
- tính đúng đắn của trạng thái sau khi replay.

Với thao tác đọc, cần kiểm tra version, timestamp, freshness, consistency giữa các replica và hành vi khi nguồn dữ liệu không đồng bộ.

Không dùng retry để che giấu phản hồi sai schema. Một response lỗi dữ liệu có thể lặp lại vô hạn; cần phân loại là contract violation và ghi bằng chứng để điều tra.

## 12. Đo lường SLI/SLO và tác động của dependency

SLI cần phản ánh chất lượng của hành trình, không chỉ trạng thái của dependency hoặc mã HTTP.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa | Cách phân tích |
|---|---|---|
| Dependency availability | Tỷ lệ lời gọi dependency có kết quả hợp lệ | Tách lỗi kết nối, 4xx, 5xx và timeout |
| Dependency latency | Thời gian phản hồi theo percentile | Theo dõi p50/p95/p99 và slow-call rate |
| Timeout rate | Tỷ lệ lời gọi hết thời gian | Phân biệt pool acquisition, connect và read timeout |
| Valid response rate | Tỷ lệ response vượt schema và semantic validation | Phát hiện HTTP 2xx nhưng dữ liệu sai |
| Partial response rate | Tỷ lệ response thiếu một phần | Đánh giá khả năng hoàn tất nghiệp vụ |
| Retry amplification | Số request vật lý trên mỗi operation logic | Phát hiện tải tăng do retry |
| Caller saturation | Thread, connection, queue và CPU của caller | Xác định lỗi lan truyền sang caller |
| Business completion rate | Tỷ lệ hành trình hoàn tất đúng | Đối chiếu với SLO nghiệp vụ |
| Unknown outcome rate | Tỷ lệ giao dịch chưa xác định | Đánh giá reconciliation backlog |
| Recovery time | Thời gian từ khi fault kết thúc đến khi SLI ổn định | Xác minh khả năng phục hồi |

Ví dụ SLO cần được định nghĩa theo nghiệp vụ:

- Tỷ lệ hành trình tra cứu trả dữ liệu hợp lệ trong thời gian mục tiêu.
- Tỷ lệ đơn chỉ được xác nhận khi tồn kho và thanh toán đạt điều kiện.
- 95% request đọc hoàn tất trong deadline đã công bố.
- Các giao dịch UNKNOWN được đưa vào reconciliation trong thời hạn quy định.
- Không có side effect trùng do retry trong các kịch bản timeout đã thử.

Các con số cụ thể phải dựa trên yêu cầu sản phẩm, tải và năng lực thực tế. Một dependency có availability thấp hơn SLO của ứng dụng có thể cần fallback hoặc thiết kế bất đồng bộ; việc cộng availability của các dependency nối tiếp cũng cần được xét khi tính độ tin cậy đầu cuối.

## 13. Quan sát, log và trace

Để phân biệt lỗi ở dependency và lỗi ở caller, cần liên kết dữ liệu hai phía bằng trace ID, request ID hoặc correlation ID.

Ghi nhận tối thiểu:

- dependency name và instance;
- operation hoặc business transaction ID;
- request/response status;
- thời gian DNS, connect, TLS, wait, read và xử lý;
- retry attempt và backoff;
- timeout type;
- circuit breaker state;
- bulkhead rejection và pool wait;
- response validation result;
- partial/stale marker;
- fallback được sử dụng;
- trạng thái nghiệp vụ cuối và reconciliation result.

Không ghi token, credential, dữ liệu cá nhân nhạy cảm hoặc toàn bộ payload bí mật vào log. Có thể lưu fingerprint, mã tham chiếu và trường đã lọc để hỗ trợ truy vết.

Dashboard nên đặt cạnh nhau:

- request rate và dependency response rate;
- latency p50/p95/p99;
- timeout và error rate theo loại;
- valid response rate;
- retry attempts;
- breaker state;
- thread/connection pool utilization;
- queue depth và oldest age;
- business completion và unknown outcome.

Nếu chỉ nhìn error rate, response sai dữ liệu có thể không được phát hiện vì HTTP vẫn là 200. Nếu chỉ nhìn dependency latency, caller có thể đang cạn pool trước khi request đến dependency. Cần theo dõi cả hai phía.

## 14. Phân tích và chẩn đoán kết quả

Khi một kịch bản thất bại, hãy dựng timeline từ request đầu tiên đến khi hành trình kết thúc. Không kết luận nguyên nhân chỉ từ một log hoặc một biểu đồ.

Một trình tự phân tích:

1. Xác định request và operation ID bị ảnh hưởng.
2. Kiểm tra request có rời caller và đến dependency không.
3. Xác định lỗi xảy ra ở DNS, connect, TLS, server processing, response transfer hay validation.
4. So sánh thời điểm và trạng thái ở caller, gateway và dependency.
5. Kiểm tra timeout budget, retry attempt và deadline còn lại.
6. Xem resource saturation và queue ở caller.
7. Xác minh response có hợp lệ và đầy đủ không.
8. Kiểm tra side effect hoặc trạng thái nghiệp vụ đã được commit chưa.
9. Xác định fallback, circuit breaker hoặc bulkhead có hoạt động đúng không.
10. Kiểm tra phục hồi và đối soát dữ liệu sau fault.

Phân loại kết quả:

- **Valid pass:** fault được xác minh, công cụ và quan sát hoạt động, hệ thống đáp ứng tiêu chí.
- **Valid fail:** fault được xác minh và hệ thống vi phạm tiêu chí nghiệp vụ hoặc kỹ thuật.
- **Invalid test:** load generator, fault injector hoặc observability gặp lỗi làm kết quả không thể diễn giải.
- **Inconclusive:** có dấu hiệu sự cố nhưng thiếu bằng chứng để phân biệt nguyên nhân hoặc trạng thái cuối.

Không gọi một lần chạy là pass nếu dependency simulator không thực sự tạo fault hoặc dữ liệu quan sát bị thiếu đúng cửa sổ quan trọng.

## 15. Ví dụ tổng hợp: ba dạng lỗi của Payment API

Giả sử Order service gọi Payment API để xử lý thanh toán.

### Trường hợp A: Dependency không sẵn sàng

Payment API từ chối kết nối. Caller nhận lỗi kết nối, retry giới hạn nếu thao tác an toàn và có thể mở circuit breaker. Đơn không được xác nhận thanh toán. Nếu hệ thống đã lưu yêu cầu, operation có trạng thái chờ hoặc thất bại theo quy tắc rõ.

### Trường hợp B: Dependency phản hồi chậm

Payment API nhận request và xử lý nhưng response đến sau timeout của caller. Caller không thể biết chắc giao dịch đã được thực hiện hay chưa. Operation chuyển UNKNOWN, lưu external reference và chờ reconciliation. Client tra cứu trạng thái thay vì gửi một giao dịch mới.

### Trường hợp C: Dependency trả phản hồi từng phần hoặc sai

Payment API trả HTTP 200 nhưng thiếu transaction ID hoặc trạng thái giao dịch không nằm trong enum được hỗ trợ. Caller không được coi response là thành công. Response bị đánh dấu contract violation, lưu bằng chứng đã lọc và chuyển operation sang trạng thái cần xác minh.

**Kết quả kiểm thử mong đợi:**

- Không có đơn được xác nhận khi thanh toán chưa được xác minh.
- Không có thanh toán trùng khi response bị mất và retry xảy ra.
- Timeout nằm trong ngân sách hành trình.
- Circuit breaker và retry hoạt động đúng phân loại lỗi.
- Caller không cạn thread hoặc connection khi dependency chậm.
- Response sai schema không bị chuyển thành dữ liệu thành công mặc định.
- Reconciliation đưa operation UNKNOWN về trạng thái cuối có bằng chứng.
- SLI đầu cuối và thời gian phục hồi nằm trong mục tiêu đã thống nhất.

## 16. Sai lầm thường gặp

- **Chỉ kiểm thử HTTP 5xx:** bỏ qua connection failure, timeout, 429 và response sai dữ liệu. Kiểm thử nhiều lớp lỗi.
- **Coi HTTP 200 là dữ liệu hợp lệ:** response có thể thiếu trường hoặc chỉ chứa một phần. Kiểm tra schema, semantic và completeness.
- **Biến lỗi dependency thành empty result:** làm caller hiểu nhầm không có dữ liệu. Phân biệt not found, empty, unavailable và unknown.
- **Timeout bằng deadline toàn hành trình:** không còn thời gian cho bước tiếp theo hoặc xử lý response. Phân bổ ngân sách cho từng giai đoạn.
- **Retry mọi lỗi:** gây retry storm và lặp side effect. Phân loại exception, giới hạn attempt và dùng idempotency.
- **Retry khi kết quả ghi chưa rõ:** có thể tạo giao dịch trùng. Đối soát bằng operation ID hoặc external reference.
- **Fallback dữ liệu cũ mà không đánh dấu:** người dùng ra quyết định trên dữ liệu stale. Công bố freshness và giới hạn.
- **Không theo dõi pool và queue:** request chậm tích tụ dù dependency không quá tải. Đo tài nguyên ở caller.
- **Chỉ test một request:** không phát hiện hiệu ứng tích lũy và retry amplification. Duy trì tải có kiểm soát.
- **Không kiểm tra sau phục hồi:** breaker có thể không đóng, backlog không drain hoặc cache không đồng bộ. Theo dõi đến khi SLI ổn định.
- **Không đối soát side effect:** timeout có thể xảy ra sau khi thao tác đã commit. Kiểm tra trạng thái dữ liệu và giao dịch ngoài.
- **Kết luận từ một nguồn log:** có thể nhầm lỗi caller với lỗi dependency. Liên kết trace và timeline nhiều phía.

## 17. Checklist hoàn tất

Trước khi kết luận hệ thống xử lý dependency failure đúng cách, hãy xác nhận:

- [ ] Dependency và vai trò của nó trong từng hành trình đã được xác định.
- [ ] Đã phân biệt không sẵn sàng, phản hồi chậm và lỗi từng phần.
- [ ] Đã kiểm thử DNS, connection, TLS, HTTP status và timeout phù hợp phạm vi.
- [ ] Timeout của từng dependency nằm trong ngân sách deadline tổng.
- [ ] Đã kiểm thử latency tăng dần, timeout và request tích tụ.
- [ ] Response được kiểm tra schema, semantic, completeness, consistency và freshness.
- [ ] Not found, empty, unavailable, partial, stale và unknown có ngữ nghĩa riêng.
- [ ] Retry chỉ áp dụng cho lỗi phù hợp, có backoff, jitter và giới hạn.
- [ ] Thao tác ghi có idempotency hoặc reconciliation khi kết quả chưa rõ.
- [ ] Circuit breaker, bulkhead, rate limiter và fallback phối hợp đúng.
- [ ] Caller không cạn thread, connection hoặc bộ nhớ khi dependency chậm.
- [ ] Đã kiểm tra side effect trước và sau timeout.
- [ ] Metric, log và trace liên kết được caller với dependency.
- [ ] SLI/SLO đo kết quả nghiệp vụ và tỷ lệ response hợp lệ.
- [ ] Đã xác minh dependency phục hồi, backlog drain và dữ liệu nhất quán.
- [ ] Báo cáo nêu rõ bằng chứng, giới hạn và hành động khắc phục.

## Kết luận

Dependency không sẵn sàng, phản hồi chậm hoặc trả lỗi từng phần đều có thể làm suy giảm độ tin cậy của hành trình nghiệp vụ. Kiểm thử cần phân biệt lỗi giao tiếp với dữ liệu không hợp lệ, đặt timeout trong ngân sách tổng, chỉ retry khi an toàn và dùng fallback có giới hạn. Khi kết hợp fault injection, contract validation, quan sát hai phía và đối soát side effect, nhóm có thể chứng minh hệ thống phản ứng đúng với lỗi dependency, bảo vệ tài nguyên và phục hồi mà không làm sai trạng thái nghiệp vụ.

