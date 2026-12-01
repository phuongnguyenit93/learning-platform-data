# Thiết lập timeout theo chuỗi gọi và giới hạn thời gian xử lý

Một request đi qua nhiều dịch vụ có thể bị giữ lại rất lâu nếu mỗi thành phần chờ phụ thuộc theo timeout riêng mà không xét thời gian còn lại của toàn bộ giao dịch. API gateway có thể chờ 10 giây, service A chờ service B thêm 10 giây, còn service B tiếp tục chờ database 10 giây. Khi đó, người dùng đã bỏ cuộc nhưng các tầng phía sau vẫn tiêu thụ thread, connection và CPU để xử lý một công việc không còn giá trị.

Timeout cần được thiết kế theo **ngân sách thời gian đầu cuối (end-to-end deadline)**. Mỗi bước chỉ được sử dụng phần thời gian đã phân bổ; khi hết ngân sách, hệ thống dừng chờ, hủy công việc có thể hủy và trả kết quả phù hợp. Cách làm này giúp giới hạn thời gian xử lý, giảm request treo, tránh retry storm và bảo vệ các phụ thuộc khi hệ thống suy giảm.

## 1. Phân biệt timeout, deadline và cancellation

Ba khái niệm thường được dùng cùng nhau nhưng có ý nghĩa khác nhau:

- **Timeout** là giới hạn thời gian cho một thao tác hoặc một lần chờ. Ví dụ: chờ lấy connection tối đa 100 ms, thiết lập TCP tối đa 300 ms hoặc chờ phản hồi HTTP tối đa 800 ms.
- **Deadline** là thời điểm muộn nhất mà toàn bộ công việc còn được phép hoàn thành. Deadline bao gồm thời gian xử lý tại service hiện tại và thời gian dành cho các phụ thuộc.
- **Cancellation** là tín hiệu yêu cầu dừng công việc khi caller không còn cần kết quả, deadline đã hết hoặc thao tác bị hủy theo chính sách.

Timeout thường là một phần của deadline. Nếu request bắt đầu lúc 10:00:00 và có deadline 2 giây, mọi bước cần hoàn tất trước 10:00:02. Khi request đã dùng 1,4 giây, lời gọi downstream chỉ còn tối đa 600 ms, trừ phần thời gian cần giữ lại để xử lý kết quả và trả response.

Hết timeout không có nghĩa server tự động ngừng xử lý. Một thư viện có thể chỉ ngừng chờ response trong khi request vẫn chạy ở server, query vẫn thực hiện hoặc message đã được gửi. Vì vậy, cần kiểm tra cơ chế cancellation và khả năng truyền tín hiệu dừng đến các tầng bên dưới.

## 2. Vì sao phải có giới hạn thời gian đầu cuối?

Timeout quá dài khiến tài nguyên bị giữ trong lúc phụ thuộc đã chậm hoặc không phản hồi. Timeout quá ngắn tạo lỗi giả khi hệ thống chỉ có biến động tạm thời. Không có deadline chung khiến mỗi tầng tự chờ theo cấu hình riêng và tổng thời gian vượt xa điều người dùng chấp nhận.

Các vấn đề thường gặp khi thiếu deadline đầu cuối:

- **Giữ tài nguyên quá lâu:** thread, worker, connection pool, memory và request context bị chiếm bởi công việc không thể hoàn thành kịp.
- **Cascading failure:** một phụ thuộc chậm làm caller chờ; số request đồng thời tăng; pool cạn; các request khác cũng chậm và tiếp tục timeout.
- **Retry storm:** nhiều tầng cùng retry sau timeout, tạo thêm tải lên phụ thuộc đang gặp sự cố.
- **Kết quả không rõ ràng:** caller timeout nhưng thao tác ghi vẫn có thể đã hoàn tất, khiến client gửi lại và tạo giao dịch trùng.
- **Trải nghiệm không nhất quán:** gateway trả timeout nhưng worker phía sau tiếp tục xử lý, gửi thông báo hoặc ghi dữ liệu sau khi người dùng đã nhận lỗi.
- **Khó điều tra:** log chỉ ghi “request timeout” mà không chỉ ra thời gian đã dùng ở từng bước hoặc nơi deadline bị tiêu thụ.

Deadline giúp mọi tầng cùng tuân theo một giới hạn chung. Nó cũng tạo cơ sở để đặt timeout cho dependency, query, queue và tác vụ nền theo thời gian còn lại.

## 3. Xác định ngân sách thời gian từ nhu cầu người dùng

Không nên chọn timeout chỉ vì một thư viện có giá trị mặc định. Hãy bắt đầu từ thời gian mà người dùng hoặc hệ thống gọi chấp nhận được.

### Xác định giới hạn đầu cuối

Với mỗi hành trình quan trọng, xác định:

- Thời gian phản hồi mục tiêu và giới hạn tối đa mà caller chấp nhận.
- SLI latency cần theo dõi, ví dụ tỷ lệ request hoàn thành dưới 500 ms hoặc p95 dưới 400 ms.
- Thời gian dành cho gateway, xác thực, xử lý nghiệp vụ, các dependency, serialize và trả response.
- Thời gian dự phòng cho jitter, scheduling, network và các thao tác cleanup.
- Hành vi khi không thể hoàn tất trong ngân sách: trả lỗi, fallback, chấp nhận tác vụ bất đồng bộ hay thông báo trạng thái đang xử lý.

SLO latency và timeout không phải cùng một thứ. SLO mô tả mục tiêu chất lượng trong một cửa sổ đo; deadline giới hạn một request cụ thể. Timeout có thể được đặt dựa trên phân bố latency và SLO, nhưng không nên dùng một timeout duy nhất để thay thế SLI.

### Chọn timeout dựa trên phân bố latency

Dùng dữ liệu thực tế từ production hoặc môi trường đại diện để xem p50, p95, p99, tail latency và biến động theo tải. Timeout đặt quá sát p99 có thể tạo nhiều timeout giả khi traffic tăng hoặc mạng có jitter. Timeout cao hơn nhiều so với thời gian người dùng chấp nhận lại giữ tài nguyên quá lâu.

Nên phân tích theo endpoint, dependency, vùng và loại giao dịch. Một API đọc cache có thể cần timeout ngắn; một thao tác tạo báo cáo có thể được chuyển thành job bất đồng bộ với deadline riêng. Không sao chép timeout của một service khác nếu workload và yêu cầu khác nhau.

### Phân biệt deadline người dùng và deadline nội bộ

Một request có thể có nhiều giới hạn:

- **Client deadline:** thời gian caller chờ kết quả.
- **Gateway deadline:** giới hạn gateway giữ request trước khi trả response.
- **Service deadline:** ngân sách mà service nhận được để xử lý và gọi dependency.
- **Dependency timeout:** giới hạn cho một lời gọi hoặc thao tác cụ thể.
- **Operation deadline:** giới hạn riêng cho công việc dài hơn, ví dụ tạo báo cáo hoặc xử lý batch.

Các giới hạn phải được lồng nhau hợp lý. Một tầng bên trong không nên được phép chờ lâu hơn toàn bộ thời gian còn lại của tầng gọi nó. Cũng cần chừa thời gian để tầng ngoài xử lý lỗi, ghi nhận telemetry và trả response.

## 4. Phân bổ deadline theo chuỗi gọi

Với các bước chạy tuần tự, thời gian tổng gần bằng tổng thời gian của từng bước cộng thời gian xử lý cục bộ. Với các lời gọi chạy song song, thời gian chờ thường phụ thuộc vào nhánh chậm nhất và thời gian hợp nhất kết quả.

Mô hình đơn giản cho chuỗi tuần tự:

\[
T_{total} = T_{local} + \sum_{i=1}^{n} T_{dependency_i} + T_{response}
\]

Mô hình cho các nhánh song song độc lập:

\[
T_{total} \approx T_{local} + \max(T_1, T_2, \ldots, T_n) + T_{join} + T_{response}
\]

Các công thức là cách lập ngân sách ban đầu. Thời gian thực tế còn chịu ảnh hưởng của queueing, retry, connection setup, serialization, scheduler và phụ thuộc dùng chung.

### Ví dụ phân bổ cho API đặt hàng

Giả sử API đặt hàng cần trả response trong tối đa 2.000 ms. Nhóm phân bổ ngân sách minh họa như sau:

| Bước | Ngân sách | Ghi chú |
|---|---:|---|
| Gateway, xác thực và xử lý đầu vào | 200 ms | Bao gồm kiểm tra token và validation |
| Inventory Service | 500 ms | Lời gọi đồng bộ để kiểm tra/giữ hàng |
| Pricing Service | 350 ms | Hạn mức riêng; nếu chạy song song với Inventory, tính theo nhánh chậm nhất thay vì cộng cả hai |
| Database transaction | 450 ms | Bao gồm thời gian lấy connection và thực hiện transaction |
| Xử lý kết quả, phát event và serialize | 250 ms | Phần publish cần có ngữ nghĩa rõ ràng |
| Dự phòng và trả response | 250 ms | Dành cho biến động, cleanup và response |
| **Tổng** | **2.000 ms** | Ngân sách ví dụ, cần kiểm chứng bằng trace và tải thực tế |

Bảng dùng cách cộng tuần tự để minh họa việc phân bổ tổng ngân sách. Nếu Inventory và Pricing thực sự chạy song song, phải tính critical path theo nhánh chậm nhất, cộng thời gian join và phân bổ lại phần ngân sách còn dư; không cộng hai hạn mức song song như thể chúng chạy nối tiếp.

Nếu Inventory đã dùng 420 ms trong ngân sách 500 ms, service không nên bắt đầu một lần retry 500 ms mới. Nó chỉ còn tối đa khoảng 80 ms cho lần thử tiếp theo, và có thể không còn đủ thời gian để hoàn thành một lần gọi có ý nghĩa. Khi không còn đủ ngân sách, nên dừng chờ và áp dụng hành vi lỗi/fallback đã thiết kế.

Nếu Pricing và Inventory chạy song song, tổng thời gian không phải cộng toàn bộ 500 ms và 350 ms; cần đo nhánh chậm nhất, thời gian join và cách xử lý khi một nhánh thất bại. Tuy nhiên, chạy song song làm tăng concurrency và có thể tăng tải lên các dependency.

### Chừa thời gian cho tầng ngoài

Giới hạn nên giảm dần theo chiều đi vào chuỗi. Ví dụ, client chờ tối đa 2.500 ms, gateway giữ tối đa 2.300 ms, service có deadline 2.000 ms, còn dependency được cấp ngân sách nhỏ hơn tùy bước. Khoảng chênh lệch giúp tầng ngoài nhận lỗi, ghi log, đóng response và giải phóng tài nguyên trước khi caller hết thời gian.

Không có tỷ lệ cố định phù hợp cho mọi hệ thống. Hãy dựa trên overhead đo được và yêu cầu của từng tầng. Cấu hình gateway timeout dài hơn service deadline là hợp lý khi gateway cần chừa thời gian trả response; ngược lại, nếu gateway cắt request trước khi service có cơ hội xử lý timeout và trả lỗi có cấu trúc, telemetry có thể khó phân biệt.

## 5. Truyền deadline qua các service

Khi service A gọi B, rồi B gọi C, B cần biết request còn bao nhiêu thời gian. Có hai cách biểu diễn phổ biến:

- **Absolute deadline:** thời điểm hết hạn được truyền giữa các tiến trình. Cách này cần đồng hồ giữa các máy đủ đồng bộ và phải tính đến clock skew.
- **Remaining timeout/budget:** thời gian còn lại được truyền hoặc tính ở mỗi bước. Cần trừ thời gian đã trôi qua và không được reset lại toàn bộ timeout ở mỗi hop.

Một số RPC framework hỗ trợ deadline propagation. Với HTTP, hệ thống có thể dùng header nội bộ theo quy ước, nhưng cần thống nhất đơn vị, format, giới hạn tối đa và cách xử lý giá trị không hợp lệ. Không tin tưởng vô điều kiện deadline do client bên ngoài gửi; gateway nên xác thực hoặc áp dụng giới hạn tối đa của dịch vụ.

### Quy tắc truyền deadline

1. Tạo deadline tại ranh giới tin cậy đầu tiên dựa trên chính sách của API.
2. Khi gọi dependency, tính thời gian còn lại trừ phần dự phòng cho xử lý cục bộ và trả response.
3. Không đặt lại timeout đầy đủ ở mỗi hop.
4. Nếu thời gian còn lại bằng hoặc nhỏ hơn 0, không bắt đầu công việc mới.
5. Truyền cancellation khi caller hết hạn hoặc không còn quan tâm kết quả.
6. Ghi nhận deadline gốc và thời gian còn lại để điều tra, nhưng không ghi dữ liệu nhạy cảm.

Với deadline dạng thời điểm, nên dùng clock phù hợp cho phép đo thời gian trôi qua trong từng tiến trình và tính đến sai lệch đồng hồ khi truyền qua mạng. Monotonic clock phù hợp để đo duration trong một process; không nên serialize giá trị monotonic thô sang máy khác. Nếu dùng timestamp tuyệt đối, cần NTP/clock synchronization và một biên an toàn cho skew.

### Giới hạn deadline từ client

Client có thể gửi timeout quá lớn hoặc không có timeout. Server cần áp dụng maximum request duration theo loại API và quyền của caller. Không để một client giữ tài nguyên vô hạn chỉ bằng cách yêu cầu deadline rất dài.

Với API công khai, có thể không chấp nhận header deadline tùy ý từ client; gateway áp dụng policy. Với hệ thống nội bộ, các service cần chia sẻ quy ước và tránh cho phép service downstream kéo dài deadline vượt quá giới hạn ban đầu.

## 6. Cấu hình timeout theo từng pha kết nối

Một tham số tên `requestTimeout` có thể không giới hạn tất cả các pha. Cần xác định rõ timeout nào đang được cấu hình trong HTTP client, RPC client, database driver, message broker và proxy.

| Loại timeout | Giới hạn điều gì? | Rủi ro nếu thiếu |
|---|---|---|
| DNS timeout | Thời gian phân giải tên | Request chờ resolver quá lâu hoặc retry DNS không kiểm soát |
| Connection pool acquisition timeout | Thời gian chờ lấy connection rảnh | Request xếp hàng vô hạn khi pool cạn |
| TCP connect timeout | Thời gian thiết lập kết nối | Socket connect treo lâu khi endpoint không thể truy cập |
| TLS handshake timeout | Thời gian thương lượng TLS và xác minh chứng thư | Handshake chậm giữ socket và worker |
| Write timeout | Thời gian ghi request/body | Client bị treo khi peer không đọc hoặc đường truyền nghẽn |
| Read/response timeout | Thời gian chờ dữ liệu phản hồi | Caller chờ vô hạn khi server không trả dữ liệu |
| Total call timeout | Tổng thời gian của một lần gọi | Các pha riêng lẻ cộng dồn vượt deadline |
| Idle timeout | Thời gian connection không có hoạt động | Connection nhàn rỗi tồn tại quá lâu hoặc bị đóng bất ngờ |
| Statement/query timeout | Thời gian database xử lý câu lệnh | Query chạy lâu giữ lock và connection |
| Transaction timeout | Tổng thời gian transaction | Transaction mở quá lâu và giữ lock/resource |

Timeout giữa client, load balancer, ingress, service mesh và server cần được đối chiếu. Ví dụ, proxy có idle timeout 60 giây trong khi ứng dụng dự kiến stream 10 phút có thể đóng kết nối giữa chừng. Ngược lại, client read timeout 30 giây trong khi server có thể xử lý 2 phút khiến client bỏ cuộc nhưng server vẫn làm việc.

### Connection timeout và response timeout không thay thế nhau

Kết nối thành công không có nghĩa request sẽ hoàn tất. Một client có connect timeout ngắn nhưng read timeout vô hạn vẫn có thể giữ request mãi. Tương tự, response timeout không nhất thiết giới hạn thời gian chờ connection pool hoặc DNS.

Đặt từng pha theo nhu cầu, nhưng luôn có total call timeout hoặc deadline tổng thể để tổng thời gian không vượt ngân sách.

## 7. Timeout cho database và transaction

Database thường có nhiều lớp chờ: lấy connection từ pool, mở kết nối, thực thi statement, chờ lock, commit và trả kết quả. Cần đặt giới hạn phù hợp ở từng lớp.

- Pool acquisition timeout phải ngắn hơn phần ngân sách còn lại cho thao tác database.
- Statement/query timeout cần giới hạn câu lệnh chạy lâu.
- Lock timeout giới hạn thời gian chờ khóa nếu hệ quản trị hỗ trợ.
- Transaction timeout giới hạn tổng thời gian transaction và cần tính cả các statement bên trong.
- Driver/socket timeout giúp caller không chờ vô hạn khi kết nối hoặc response bị treo.

Timeout ở client không đảm bảo database đã hủy query. Cần kiểm tra driver có gửi cancel request hay đóng connection, database có dừng statement và transaction có rollback hay không. Nếu client bỏ kết nối nhưng query vẫn chạy, tải database có thể tiếp tục tăng.

Không nên giữ transaction mở trong lúc chờ một API bên ngoài. Điều đó giữ lock và connection trong thời gian không kiểm soát. Tách thao tác thành các bước có trạng thái, dùng outbox/saga hoặc quy trình bù trừ khi nghiệp vụ cần phối hợp nhiều hệ thống.

## 8. Kết hợp timeout với retry an toàn

Retry là một lần thử bổ sung sau lỗi tạm thời. Retry không được cấp một deadline mới độc lập; toàn bộ lần thử phải nằm trong deadline gốc.

### Retry budget

Giả sử một lời gọi có tổng ngân sách 700 ms, mỗi lần thử tối đa 250 ms và cần giữ 100 ms để xử lý kết quả. Không thể thực hiện ba lần thử 250 ms cộng backoff nếu tổng vượt 700 ms. Client cần tính thời gian còn lại trước mỗi lần thử và bỏ qua retry nếu không còn đủ ngân sách có ý nghĩa.

Retry policy nên quy định:

- Số lần thử tối đa và tổng thời gian retry.
- Loại lỗi được retry, ví dụ một số lỗi kết nối hoặc lỗi tạm thời.
- Backoff, jitter và mức delay tối đa.
- Thời gian tối thiểu cần có cho một attempt mới.
- Retry budget theo service hoặc dependency để giới hạn tổng tải bổ sung.
- Điều kiện ngừng retry khi deadline sắp hết hoặc circuit breaker đang mở.

### Chỉ retry thao tác an toàn

Với thao tác đọc, retry thường ít rủi ro nghiệp vụ hơn nhưng vẫn có thể tăng tải. Với thao tác ghi, timeout không cho biết server đã thực hiện hay chưa. Ví dụ, client gửi yêu cầu thanh toán, provider đã trừ tiền nhưng response bị mất. Nếu client gửi lại mà không có idempotency, khách hàng có thể bị trừ tiền hai lần.

Đối với thao tác có side effect:

- Dùng idempotency key ổn định qua các lần thử.
- Lưu trạng thái thao tác để truy vấn kết quả sau timeout.
- Phân biệt lỗi trước khi server nhận request với kết quả không xác định sau khi server đã nhận.
- Có quy trình đối soát hoặc bù trừ nếu kết quả không thể xác định ngay.
- Không tạo key mới cho mỗi lần retry của cùng một thao tác logic.

### Tránh retry ở mọi tầng

Nếu client, gateway, service mesh và ứng dụng đều retry độc lập, số request đến downstream có thể nhân lên rất nhanh. Chọn một tầng có đủ ngữ cảnh để quản lý retry, hoặc phân chia trách nhiệm rõ ràng. Ghi lại số lần thử ở mỗi tầng và tổng số attempt thực tế.

## 9. Cancellation và giải phóng tài nguyên

Khi deadline hết, service nên ngừng công việc không còn cần thiết. Việc hủy phải được truyền qua các tầng hỗ trợ cancellation:

- Hủy future/task đang chờ nếu thư viện hỗ trợ.
- Hủy HTTP/RPC call downstream và đóng hoặc tái sử dụng connection đúng cách.
- Gửi cancel query đến database driver khi khả thi.
- Ngừng tạo thêm retry hoặc công việc con.
- Dừng consumer xử lý message nếu thao tác chưa commit và semantics cho phép.
- Giải phóng semaphore, permit, lock và tài nguyên tạm.
- Giữ trạng thái nghiệp vụ nhất quán nếu side effect đã xảy ra.

Không nên hủy mù quáng một thao tác ghi sau khi nó đã commit. Cancellation của transport có thể chỉ ngừng chờ response, không đảo ngược side effect. Cần phân biệt “caller không còn chờ” với “operation chắc chắn chưa được thực hiện”.

### Kiểm tra cancellation thực tế

Trong test, tạo một dependency cố ý phản hồi chậm hơn deadline. Quan sát xem:

- Caller có trả lỗi đúng hạn không?
- Server có dừng xử lý hoặc tiếp tục làm việc sau khi caller timeout?
- Connection, thread và query có được giải phóng không?
- Có log/metric cho cancellation và nguyên nhân không?
- Có side effect phát sinh sau khi request bị hủy không?

Nếu công nghệ không hỗ trợ cancellation thực sự, cần giới hạn concurrency, đặt timeout ở tầng tài nguyên và thiết kế tác vụ có trạng thái để tránh tích tụ công việc mồ côi.

## 10. Timeout cho queue, message và tác vụ dài hạn

Không phải mọi công việc đều phù hợp với request-response ngắn. Tác vụ tạo báo cáo, import dữ liệu hoặc xử lý batch có thể kéo dài nhiều phút. Giữ HTTP request mở lâu không phải lúc nào cũng phù hợp.

### Tách thời gian nhận request khỏi thời gian xử lý job

Một mẫu phổ biến:

1. API xác thực và kiểm tra yêu cầu trong deadline ngắn.
2. API tạo job có ID và lưu trạng thái bền vững.
3. API trả `202 Accepted` cùng ID hoặc URL để truy vấn trạng thái.
4. Worker xử lý job theo deadline riêng.
5. Job có trạng thái, retry policy, cancellation và thời gian hết hạn rõ ràng.
6. Client truy vấn hoặc nhận thông báo khi job hoàn tất.

### Deadline và TTL của message

Message có thể cần các giới hạn:

- **Message TTL:** thời gian message được phép tồn tại trong queue.
- **Processing deadline:** thời gian worker được phép xử lý một message.
- **Visibility/lease timeout:** khoảng thời gian message được giữ bởi consumer trước khi có thể được giao lại, tùy broker.
- **Retry/retention window:** thời gian và số lần được phép thử lại.
- **Job deadline:** thời điểm công việc không còn giá trị nghiệp vụ.

Các giới hạn cần phối hợp. Nếu visibility timeout ngắn hơn thời gian xử lý hợp lệ, message có thể được giao cho consumer khác khi consumer đầu vẫn chạy, tạo xử lý trùng. Nếu quá dài, message bị kẹt lâu khi worker chết. Dùng heartbeat/lease extension khi broker hỗ trợ và idempotency ở consumer.

### Tác vụ nền và lịch chạy

Job cần deadline tổng thể, giới hạn thời gian mỗi bước và quy tắc xử lý khi hết hạn. Cần xác định job có thể resume, restart từ đầu, chia checkpoint hay phải bù trừ. Đối với batch lớn, đặt timeout chỉ ở process có thể làm mất tiến độ; checkpoint và trạng thái bền vững thường hữu ích hơn.

## 11. Timeout cho streaming, long polling và WebSocket

Không áp dụng một total request timeout ngắn cho mọi kết nối kéo dài. Với streaming hoặc WebSocket, cần phân biệt:

- Thời gian thiết lập kết nối.
- Thời gian chờ byte đầu tiên hoặc response đầu tiên.
- Idle timeout khi không có dữ liệu hoặc heartbeat.
- Thời gian sống tối đa của session nếu có policy.
- Deadline cho từng message hoặc từng operation bên trong session.

Một stream có thể hoạt động hợp lệ trong nhiều phút nếu vẫn gửi dữ liệu hoặc heartbeat. Idle timeout cần dài hơn khoảng heartbeat dự kiến và tính đến proxy/load balancer ở giữa. Đồng thời, mỗi thao tác bên trong stream vẫn cần deadline riêng để một message bị treo không giữ worker vô hạn.

Với long polling, client cần biết thời gian chờ tối đa, proxy cần có idle timeout phù hợp và server cần giải phóng request khi client đóng kết nối. Với WebSocket, heartbeat giúp phát hiện kết nối chết nhưng không thay thế kiểm tra trạng thái nghiệp vụ hoặc deadline của thao tác.

## 12. Lỗi timeout và cách phản hồi

Timeout có thể xuất phát từ client, gateway, service, dependency, database hoặc queue. Cần trả lỗi nhất quán và không tiết lộ chi tiết nội bộ không cần thiết.

| Nơi hết hạn | Ví dụ biểu hiện | Hướng xử lý |
|---|---|---|
| Client deadline | Client ngừng chờ trước khi server hoàn tất | Ghi nhận client cancellation; dừng công việc có thể hủy |
| Gateway timeout | Gateway trả lỗi trước khi upstream hoàn tất | Kiểm tra deadline tầng trong, upstream latency và cấu hình proxy |
| Pool acquisition timeout | Không lấy được connection trong thời gian cho phép | Kiểm tra pool wait, concurrency và thời gian giữ connection |
| Connect/TLS timeout | Không thiết lập được kết nối | Kiểm tra DNS, route, firewall, endpoint và TLS handshake |
| Dependency response timeout | Dependency không trả kết quả kịp | Kiểm tra SLI dependency, retry policy, circuit breaker và fallback |
| Query/transaction timeout | Database query hoặc transaction quá lâu | Kiểm tra lock, query plan, cancellation và rollback transaction |
| Job/message deadline | Worker không hoàn tất trong giới hạn | Ghi trạng thái, retry có kiểm soát, dead-letter hoặc hủy theo nghiệp vụ |

Mã lỗi bên ngoài nên phân biệt timeout với validation, authorization hoặc lỗi nghiệp vụ. Với HTTP, `504 Gateway Timeout` thường phù hợp khi gateway không nhận được phản hồi kịp từ upstream; `408 Request Timeout` mô tả trường hợp server không nhận được request đầy đủ trong thời gian cho phép. Một service có thể dùng mã lỗi khác theo hợp đồng API, nhưng cần tài liệu hóa semantics để client không retry sai.

## 13. Quan sát timeout và deadline trong production

Chỉ số “request timeout count” tổng hợp không đủ để tìm nguyên nhân. Cần phân biệt timeout ở từng pha và từng dependency.

Nên thu thập:

- Số timeout theo service, endpoint, dependency, vùng và loại timeout.
- Phân bố thời gian còn lại khi bắt đầu mỗi downstream call.
- Latency p50/p95/p99, queueing time, pool acquisition time và connect/TLS time.
- Số request bị cancellation, số công việc vẫn chạy sau khi caller hết hạn.
- Retry count, retry budget consumption, attempt latency và circuit breaker state.
- Số query bị cancel, transaction bị rollback và connection pool saturation.
- Queue age, message TTL expiry, visibility timeout và job deadline exceeded.
- Tỷ lệ request hoàn tất sau khi deadline của caller đã hết nếu hệ thống có thể đo.

Trace nên thể hiện deadline gốc, thời gian còn lại trước mỗi dependency và span kết thúc do timeout/cancellation. Không đưa ID nhạy cảm hoặc secret vào trace attributes. Dùng sampling và cardinality phù hợp để telemetry không tự tạo thêm tải.

### Cảnh báo

Alert nên tập trung vào tác động và tốc độ suy giảm:

- Tỷ lệ timeout của một dependency tăng nhanh.
- p99 latency tiến gần deadline hoặc SLO bị đe dọa.
- Pool wait, số request đồng thời hoặc queue age tăng bất thường.
- Retry rate tăng trong khi success rate giảm.
- Nhiều request bị timeout ở cùng một hop.
- Job hết hạn hoặc message hết TTL tăng.

Một số timeout rải rác có thể là hành vi bình thường. Cần đặt ngưỡng theo baseline, SLO và mức độ quan trọng, tránh cảnh báo mỗi lần một request đơn lẻ hết hạn.

## 14. Ví dụ: chuỗi gọi nhiều tầng có ngân sách 2 giây

Một ứng dụng web gọi Order API. Order API kiểm tra Inventory và Pricing song song, sau đó ghi Order Database. Deadline từ gateway là 2 giây.

Nhóm thiết kế ngân sách:

- 150 ms cho gateway, xác thực và validation.
- Tối đa 650 ms cho hai lời gọi Inventory/Pricing song song, tính theo nhánh chậm nhất.
- 500 ms cho database pool acquisition, query và commit.
- 250 ms cho publish event và xử lý kết quả.
- 250 ms cho serialize, logging cần thiết và trả response.
- 200 ms dự phòng cho jitter và cleanup.

Tổng ngân sách là 2.000 ms. Nếu Inventory trả kết quả sau 600 ms và Pricing sau 300 ms, phần gọi song song dùng 600 ms. Service tiếp tục với thời gian còn lại, nhưng phải kiểm tra phần budget thực tế thay vì khởi động timeout mới cho database.

Trong một lần thử, Inventory mất 1.100 ms. Service còn rất ít thời gian và không nên chờ thêm một lần retry đầy đủ. Nó dừng lời gọi, trả lỗi phù hợp trước khi gateway hết hạn và ghi trace cho thấy Inventory tiêu thụ quá nhiều budget. Nếu thao tác đã giữ hàng, API cần kiểm tra trạng thái hoặc dùng idempotency để tránh tạo giữ hàng trùng khi caller thử lại.

ORR xem xét kết quả test dưới tải thường và tải đỉnh, deadline propagation, timeout từng pha, cancellation, retry budget, connection pool và hành vi side effect. Chỉ cấu hình timeout trên gateway mà không chứng minh các tầng dưới dừng công việc là chưa đủ.

## 15. Quy trình thiết kế và kiểm chứng timeout

```mermaid
flowchart TD
    A[Xác định hành trình và giới hạn người dùng] --> B[Đo latency và xác định SLI/SLO]
    B --> C[Vẽ chuỗi gọi và critical path]
    C --> D[Phân bổ end-to-end deadline]
    D --> E[Đặt timeout theo từng pha và dependency]
    E --> F[Truyền deadline và cancellation]
    F --> G[Thiết kế retry budget, idempotency và fallback]
    G --> H[Thử dependency chậm, treo và mất kết nối]
    H --> I[Đo timeout, resource cleanup và side effect]
    I --> J{Đạt tiêu chí?}
    J -->|Không| K[Điều chỉnh budget hoặc hành vi lỗi]
    K --> H
    J -->|Có| L[Lưu cấu hình, runbook và bằng chứng ORR]
```

Các bước nên được thực hiện theo luồng nghiệp vụ quan trọng trước, sau đó mở rộng sang endpoint và tác vụ nền khác. Khi thay đổi một timeout, đánh giá cả tác động lên dependency, concurrency, retry và SLO của caller.

## 16. Bằng chứng cần có trong Operational Readiness Review

Trong ORR, nhóm cần chứng minh timeout là một chính sách đầu cuối có thể kiểm tra, không phải tập hợp các con số rời rạc.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| API contract | Giới hạn thời gian, semantics timeout, mã lỗi và hành vi client | Caller biết khi nào request hết hạn và có được retry không? |
| Call graph | Chuỗi gọi, critical path, dependency và nhánh song song | Thời gian được tiêu thụ ở đâu? |
| Timeout configuration | Client, gateway, service, pool, database, broker và proxy | Mọi pha có giới hạn; thứ tự timeout có hợp lý không? |
| Deadline propagation | Header/RPC context, maximum deadline và remaining budget | Tầng trong có nhận đúng thời gian còn lại không? |
| Cancellation | Kết quả test hủy downstream, query và công việc con | Công việc có dừng và giải phóng tài nguyên khi hết hạn không? |
| Retry safety | Retry policy, backoff, jitter, budget và idempotency | Có tránh retry storm và side effect trùng không? |
| Performance evidence | Latency percentile, timeout rate, pool wait và tải phụ thuộc | Budget có phù hợp với tải và SLO không? |
| Operations | Dashboard, alert, runbook, owner và escalation | Người trực xác định được hop gây timeout và xử lý ra sao? |

Bằng chứng nên gồm trace đại diện, cấu hình timeout đã version, test report với dependency chậm, kết quả cancellation, query/transaction timeout, retry test và runbook. Ghi rõ môi trường, phiên bản, tải, thời gian thử và giới hạn chưa kiểm chứng.

### Câu hỏi review trước go-live

- Mỗi hành trình quan trọng có deadline đầu cuối phù hợp với nhu cầu người dùng không?
- Ngân sách từng hop có dựa trên latency đo được và có phần dự phòng không?
- Gateway, client và service có timeout lồng nhau đúng thứ tự không?
- DNS, pool acquisition, connect, TLS, write, read, query và transaction có giới hạn riêng khi cần không?
- Deadline có được truyền qua mọi lời gọi nội bộ mà không bị reset không?
- Hết deadline có cancellation thực sự hay server vẫn tiếp tục xử lý?
- Retry có nằm trong deadline gốc, có backoff/jitter và có idempotency cho side effect không?
- Queue, job, streaming và long polling có timeout/TTL phù hợp với semantics không?
- Dashboard và alert phân biệt được timeout theo pha và dependency không?
- Đã thử dependency chậm, treo, mất kết nối và kiểm tra tài nguyên sau cancellation chưa?

## 17. Những sai lầm thường gặp

- **Đặt cùng một timeout cho mọi tầng:** không xét thời gian còn lại và overhead của từng bước.
- **Mỗi hop bắt đầu lại timeout đầy đủ:** tổng thời gian có thể tăng theo số tầng và vượt deadline người dùng.
- **Chỉ có read timeout:** request vẫn có thể treo khi chờ DNS, pool hoặc connect.
- **Timeout client nghĩa là server đã dừng:** server hoặc database có thể tiếp tục xử lý sau khi caller bỏ cuộc.
- **Retry sau mọi timeout:** kết quả có thể không xác định và side effect có thể đã xảy ra.
- **Retry không giới hạn:** tạo tải bổ sung và kéo dài sự cố.
- **Timeout database chỉ ở driver:** query có thể tiếp tục chạy ở server nếu cancellation không được truyền.
- **Dùng HTTP timeout ngắn cho job dài:** công việc có thể bị ngắt giữa chừng; nên dùng job ID và deadline riêng.
- **Áp dụng total timeout cho stream dài hạn:** kết nối hợp lệ có thể bị đóng dù vẫn hoạt động; cần tách idle và operation timeout.
- **Chỉ log “timeout”:** không biết timeout xảy ra ở pha hoặc dependency nào.
- **Dùng timestamp tuyệt đối mà bỏ qua clock skew:** các máy có đồng hồ lệch có thể tính remaining budget sai.

## 18. Checklist thiết lập timeout trước go-live

1. Đã xác định giới hạn thời gian người dùng chấp nhận và SLI/SLO latency chưa?
2. Đã vẽ chuỗi gọi, critical path, nhánh song song và phụ thuộc chưa?
3. Có ngân sách end-to-end và phân bổ timeout theo từng hop không?
4. Timeout DNS, pool, connect, TLS, write, read và total call có phù hợp không?
5. Database statement, lock, transaction và driver timeout có phối hợp không?
6. Deadline được truyền qua các service; tầng trong dùng remaining budget và có maximum không?
7. Cancellation có dừng công việc con và giải phóng tài nguyên khi có thể không?
8. Retry có giới hạn, backoff, jitter, retry budget và idempotency phù hợp không?
9. Queue, message, job, stream và long polling có deadline/TTL/idle timeout riêng không?
10. Đã thử dependency chậm, treo và mất kết nối dưới tải đại diện chưa?
11. Có telemetry và alert để phân biệt timeout theo pha, dependency và nguyên nhân không?
12. Runbook nêu cách điều tra, giới hạn tác động và xử lý side effect sau timeout chưa?
13. Các giả định, giới hạn và rủi ro còn lại có owner và người chấp nhận phù hợp không?

Thiết lập timeout theo chuỗi gọi giúp dịch vụ kết thúc công việc trong giới hạn có ý nghĩa, giải phóng tài nguyên khi không thể hoàn thành và bảo vệ các phụ thuộc khỏi tải kéo dài. Khi deadline được phân bổ, truyền xuyên suốt, cancellation và retry được kiểm chứng, ORR có thể xác nhận dịch vụ có khả năng xử lý lỗi chậm và timeout một cách nhất quán trước khi đưa vào production.
