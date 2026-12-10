# Khởi động lại tiến trình khi vẫn có request hoặc công việc đang chạy

Trong một hệ thống đang phục vụ người dùng, tiến trình có thể phải khởi động lại vì triển khai phiên bản mới, thay đổi cấu hình, tự phục hồi sau lỗi, scale, thay node hoặc bảo trì định kỳ. Tại thời điểm restart, tiến trình có thể đang xử lý request HTTP, giữ transaction database, gửi lệnh đến dependency hoặc thực hiện một message trong queue. Nếu tiến trình dừng đột ngột, client có thể nhận timeout dù side effect đã xảy ra; message có thể được giao lại; dữ liệu có thể ở trạng thái trung gian; hoặc một request mới bị gửi đến instance chưa sẵn sàng.

Kiểm thử độ tin cậy cần chứng minh hệ thống xử lý đúng các tình huống này. Với request đang chạy, cần xác định request nào được phép hoàn tất, request nào bị hủy và client phải nhận kết quả gì. Với công việc nền, cần xác định thời điểm ack, checkpoint, lease và cách chạy lại sau restart. Với tiến trình mới, cần kiểm tra startup, readiness và khả năng nhận traffic sau khi dependency cùng trạng thái nội bộ đã sẵn sàng.

Bài học này tập trung vào việc restart tiến trình trong khi vẫn có request hoặc công việc đang chạy. Nội dung bao gồm graceful shutdown, forced termination, drain traffic, xử lý transaction và message, readiness sau restart, thiết kế fault scenario, đo thời gian phục hồi và xác minh dữ liệu. Mục tiêu là tránh mất công việc, tránh side effect trùng và giữ SLI/SLO trong giới hạn đã cam kết.

## 1. Các kiểu restart và phạm vi ảnh hưởng

Restart là quá trình một tiến trình kết thúc và một tiến trình mới được khởi chạy để tiếp tục vai trò phục vụ. Cần phân biệt restart process với thay thế container, thay Pod, chuyển node hoặc failover sang một instance khác. Các sự kiện này có thể có phạm vi và thời gian gián đoạn khác nhau.

| Tình huống | Điều xảy ra | Rủi ro cần kiểm thử |
|---|---|---|
| Graceful restart | Tiến trình nhận tín hiệu dừng và có thời gian hoàn tất công việc | Drain không hết, shutdown hook bị timeout |
| Forced termination | Tiến trình bị dừng ngay hoặc không chạy cleanup | Request bị ngắt, message giao lại, transaction chưa rõ kết quả |
| Rolling restart | Thay từng instance trong khi các instance khác vẫn phục vụ | Capacity giảm, traffic dồn, phiên bản cũ/mới cùng hoạt động |
| Restart sau crash | Tiến trình thoát do lỗi hoặc bị runtime/OS kết thúc | State phục hồi, replay, duplicate và thời gian khởi động |
| Restart do health probe | Bộ điều phối khởi động lại tiến trình bị xem là không khỏe | Probe quá nhạy gây restart loop hoặc probe sai che lỗi |
| Node/container replacement | Tài nguyên chạy tiến trình bị thay thế | Mất local state, volume/network thay đổi, định tuyến traffic |

Không nên coi mọi lần restart là tương đương. Graceful shutdown có thể hoàn tất request đang chạy; forced termination thường không cho ứng dụng cơ hội cleanup. Restart một process nhưng giữ volume có hành vi khác với thay node và mất local disk. Kịch bản kiểm thử phải ghi rõ cơ chế dừng, tài nguyên được giữ lại và phạm vi thay thế.

## 2. Xác định request và công việc có thể đang chạy

Trước khi thiết kế thử nghiệm, lập danh sách các loại công việc có thể tồn tại tại thời điểm restart:

- Request ngắn, có thể hoàn tất trong vài trăm mili giây.
- Request dài, như export, truy vấn tổng hợp hoặc upload.
- Request streaming hoặc kết nối giữ lâu.
- Transaction đang đọc/ghi database.
- Request đã gọi dependency nhưng chưa nhận response.
- Message đã được consumer nhận nhưng chưa ack.
- Job nền đang xử lý nhiều bước.
- Batch đang ghi checkpoint hoặc cập nhật nhiều bản ghi.
- Công việc đang giữ lease, lock hoặc reservation.

Với mỗi loại, xác định điểm bắt đầu, điểm commit, side effect, deadline và kết quả được phép khi process dừng. Một request có thể đã gửi thanh toán nhưng chưa nhận phản hồi; một worker có thể đã ghi database nhưng chưa ack message. Đây là các ranh giới quan trọng để tránh kết luận sai rằng công việc chưa xảy ra chỉ vì tiến trình chưa trả kết quả.

### 2.1. Phân loại theo khả năng tiếp tục

| Loại công việc | Hành vi có thể chọn | Điều kiện cần |
|---|---|---|
| Request ngắn, không có side effect | Hoàn tất trước shutdown hoặc hủy và cho client retry | Deadline và response rõ ràng |
| Request ghi dữ liệu | Hoàn tất transaction hoặc rollback an toàn | Ranh giới commit rõ và idempotency khi retry |
| Request gọi provider bên ngoài | Chờ trong deadline hoặc chuyển trạng thái chưa xác định | Transaction ID, idempotency key hoặc cơ chế tra cứu |
| Message consumer | Hoàn tất rồi ack, hoặc ngừng xử lý để message được giao lại | Ack sau commit, consumer idempotent |
| Job nhiều bước | Lưu checkpoint rồi tiếp tục sau restart | Checkpoint nhất quán và bước có thể chạy lại |
| Streaming request | Đóng kết nối có thông báo hoặc cho hoàn tất trong giới hạn | Hợp đồng client và cơ chế resume nếu có |

Không phải request nào cũng cần được giữ đến khi hoàn tất. Điều quan trọng là hành vi dừng phải phù hợp với hợp đồng của API và nghiệp vụ. Một request có thể bị hủy nhưng client phải biết trạng thái chưa xác định và có cách tra cứu an toàn.

## 3. Quy trình graceful shutdown

Graceful shutdown là cách yêu cầu tiến trình dừng có kiểm soát. Một quy trình điển hình:

1. Nhận tín hiệu dừng hoặc yêu cầu thay thế instance.
2. Đánh dấu instance không còn sẵn sàng nhận request mới.
3. Ngừng nhận công việc mới từ listener, scheduler hoặc queue consumer.
4. Chờ request và công việc đang chạy hoàn tất trong một khoảng thời gian giới hạn.
5. Commit hoặc rollback transaction theo trạng thái thực tế.
6. Ack message chỉ sau khi side effect đã được commit; nếu chưa xử lý xong thì để message có thể được giao lại theo hợp đồng.
7. Đóng connection, pool, telemetry exporter và tài nguyên nền.
8. Thoát trước shutdown deadline của môi trường quản lý.

~~~mermaid
flowchart TD
    A[Nhận yêu cầu shutdown] --> B[Đánh dấu Not Ready]
    B --> C[Ngừng nhận request và job mới]
    C --> D[Drain công việc đang chạy]
    D --> E{Đã hoàn tất trong deadline?}
    E -->|Có| F[Commit/ack và đóng tài nguyên]
    E -->|Không| G[Hủy an toàn hoặc lưu checkpoint]
    G --> H[Để công việc có thể retry]
    F --> I[Thoát tiến trình]
    H --> I
~~~

Thứ tự chi tiết tùy framework và nền tảng. Cần kiểm tra listener, queue consumer và scheduler đều dừng nhận việc mới; chỉ đánh dấu HTTP endpoint không ready là chưa đủ nếu worker nền vẫn nhận message.

### 3.1. Ngừng nhận request mới

Khi bắt đầu shutdown, instance nên được loại khỏi đường định tuyến traffic mới. Cần xác minh load balancer hoặc service discovery ngừng gửi request mới sau thời gian cập nhật phù hợp. Với kết nối keep-alive, HTTP/2 hoặc streaming, có thể vẫn còn request mới trên kết nối đã mở; ứng dụng cần xử lý đúng theo giao thức.

Không nên đóng listener trước khi readiness và routing có cơ hội cập nhật nếu điều đó làm request mới liên tục gặp connection reset. Ngược lại, kéo dài thời gian nhận request trong khi tiến trình sắp hết shutdown deadline có thể làm drain không hoàn tất. Hãy đo khoảng chuyển tiếp thực tế.

### 3.2. Drain request đang chạy

Drain là khoảng thời gian cho các request đã nhận hoàn tất. Cần có giới hạn tổng thể và chính sách cho request vượt deadline:

- Request đọc có thể bị hủy nếu client có thể retry an toàn.
- Request ghi cần xác định transaction đã commit hay chưa.
- Request gọi provider phải xử lý response mất hoặc timeout sau side effect.
- Request dài có thể cần trả trạng thái accepted và chuyển công việc sang xử lý nền nếu API hỗ trợ.

Khi drain hết thời gian, tiến trình cần chuyển các công việc còn lại sang trạng thái an toàn. Không để shutdown hook chờ vô hạn vì môi trường quản lý cuối cùng vẫn có thể buộc process thoát.

### 3.3. Drain worker và consumer

Worker cần ngừng lấy message mới, sau đó hoàn tất message đang xử lý hoặc dừng theo cơ chế cho phép redelivery. Nếu consumer nhận message rồi ack trước khi commit side effect, crash có thể làm mất công việc. Nếu commit side effect xong nhưng chưa ack, message có thể được giao lại; consumer cần idempotency để không tạo side effect trùng.

Với job dài, có thể lưu checkpoint và giải phóng lease. Checkpoint phải chỉ ra bước cuối cùng đã commit, không chỉ bước đã bắt đầu. Sau restart, worker tiếp tục từ checkpoint hợp lệ hoặc chạy lại một bước an toàn.

## 4. Shutdown deadline và giới hạn drain

Môi trường quản lý thường đặt một khoảng thời gian tối đa để tiến trình kết thúc. Nếu ứng dụng không thoát trong giới hạn đó, runtime hoặc orchestrator có thể gửi tín hiệu buộc dừng. Vì vậy, tổng thời gian cho readiness propagation, ngừng nhận việc, drain, commit và đóng tài nguyên phải nằm trong ngân sách shutdown.

Một cách phân bổ minh họa:

| Giai đoạn | Ngân sách ví dụ |
|---|---:|
| Cập nhật readiness và ngừng nhận việc | 5 giây |
| Drain request ngắn | 20 giây |
| Hoàn tất hoặc checkpoint job nền | 25 giây |
| Đóng pool và exporter | 5 giây |
| Dự phòng | 5 giây |
| **Tổng** | **60 giây** |

Các con số chỉ minh họa. Chọn deadline dựa trên phân phối thời gian xử lý, deadline client, thời gian provider, đặc tính job và giới hạn nền tảng. Không đặt drain timeout dài hơn shutdown grace period của orchestrator.

Nếu một request hợp lệ có thể chạy lâu hơn shutdown deadline, cần thiết kế hợp đồng riêng: chuyển công việc sang queue, lưu tiến độ, trả job ID hoặc cho phép client tiếp tục truy vấn. Không giả định mọi request đều có thể hoàn tất trong thời gian dừng.

## 5. Forced termination và điểm commit không rõ kết quả

Forced termination mô phỏng tình huống tiến trình không thể chạy shutdown hook, ví dụ process crash, OOM kill, host restart hoặc bị buộc dừng sau khi hết grace period. Các thử nghiệm này thường làm lộ lỗi mà graceful shutdown che đi.

Một số điểm dừng cần thử:

- Sau khi nhận request nhưng trước khi gọi dependency.
- Sau khi dependency thực hiện side effect nhưng response chưa đến.
- Sau khi database commit nhưng trước khi client nhận response.
- Sau khi consumer thực hiện side effect nhưng trước khi ack.
- Sau khi ack nhưng trước khi state nội bộ được cập nhật, nếu thiết kế cho phép khoảng tách đó.
- Sau khi ghi file tạm nhưng trước khi đánh dấu job hoàn tất.
- Giữa hai bước của workflow nhiều giai đoạn.

Với mỗi điểm, xác định kết quả hợp lệ sau restart. Timeout không chứng minh transaction thất bại. Nếu response bị mất sau commit, client có thể retry và tạo bản ghi hoặc khoản thanh toán trùng nếu không có idempotency.

### 5.1. Idempotency và truy vấn trạng thái

Đối với thao tác có side effect, dùng ID logic ổn định hoặc idempotency key để nhận diện retry của cùng một thao tác. API nên cho phép truy vấn trạng thái bằng transaction ID khi kết quả không rõ.

Kiểm thử cần xác minh:

- Cùng idempotency key và cùng payload không tạo side effect lần thứ hai.
- Cùng key nhưng payload khác được xử lý theo hợp đồng, thường là trả lỗi xung đột.
- Key mới đại diện cho thao tác mới.
- Retry sau timeout nhận được kết quả nhất quán.
- Giao dịch chưa xác định được đưa vào quy trình đối soát thay vì tự suy diễn thất bại.

### 5.2. Transaction và rollback

Khi process dừng trong transaction database, database thường rollback transaction chưa commit khi connection bị đóng hoặc timeout. Tuy nhiên, side effect ở hệ thống khác không tự động rollback theo transaction local. Nếu workflow gọi provider, ghi database và phát message, cần saga, outbox, idempotency hoặc quy trình bù trừ phù hợp.

Không chỉ kiểm tra số bản ghi cuối cùng. Cần kiểm tra trạng thái nghiệp vụ, event tương ứng, side effect bên ngoài và audit record.

## 6. Message queue, ack và redelivery khi restart

Với consumer, ranh giới giữa xử lý và ack quyết định message có thể bị mất hay giao lại.

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    B->>W: Deliver message M
    W->>D: Commit side effect
    D-->>W: Commit OK
    W->>B: Ack M
    B-->>W: Ack confirmed
~~~

Nếu worker dừng sau commit nhưng trước ack, broker có thể giao lại M. Đây là hành vi thường gặp với at-least-once delivery. Consumer cần nhận diện message đã xử lý bằng event ID, inbox hoặc cập nhật idempotent.

Nếu worker ack trước khi commit, message có thể biến mất khỏi queue dù side effect chưa được lưu. Kiểm thử cần tạo fault ở cả hai phía của ranh giới commit/ack.

### 6.1. Ngừng nhận message mới

Khi shutdown, consumer nên ngừng polling hoặc giảm concurrency về 0 trước khi kết thúc. Cần xác minh message đã được nhận nhưng chưa xử lý không bị ack nhầm. Với broker có visibility timeout hoặc lease, cần kiểm tra thời gian lease, thời điểm hết hạn và khả năng redelivery.

### 6.2. Message đang xử lý

Có thể chọn một trong hai cách:

- Hoàn tất message hiện tại trong shutdown deadline, commit side effect rồi ack.
- Dừng xử lý an toàn, không ack, giải phóng lease hoặc để visibility timeout hết hạn để broker giao lại.

Lựa chọn phụ thuộc vào thời gian xử lý, khả năng idempotency và đặc tính broker. Không nên hủy giữa một side effect không thể lặp an toàn nếu chưa có cách tra cứu hoặc bù trừ.

### 6.3. Poison message và retry storm

Restart liên tục có thể khiến cùng message được giao lại nhiều lần. Nếu lỗi là dữ liệu không hợp lệ, restart không giải quyết nguyên nhân. Cần retry limit, backoff, dead-letter và cảnh báo. Theo dõi delivery count, thời gian chờ và số side effect để phân biệt redelivery bình thường với vòng lặp lỗi.

## 7. Job dài, checkpoint và lease

Job dài thường có nhiều bước và có thể không thể hoàn tất trong shutdown deadline. Thiết kế cần lưu tiến độ để worker mới có thể tiếp tục.

Checkpoint nên mô tả:

- Job ID và version workflow.
- Bước cuối cùng đã commit.
- Cursor, offset hoặc sequence đã xử lý.
- Tài nguyên hoặc lease đang được giữ.
- Kết quả trung gian cần cho bước tiếp theo.
- Thời điểm cập nhật và chủ sở hữu hiện tại.

Không đánh dấu checkpoint hoàn tất trước khi side effect của bước tương ứng đã commit. Nếu checkpoint ghi trước side effect, restart có thể bỏ qua công việc chưa hoàn tất. Nếu side effect commit trước checkpoint, bước có thể chạy lại; cần idempotency.

### 7.1. Lease và worker cũ

Lease cho phép một worker giữ quyền xử lý trong khoảng thời gian. Khi worker chết, lease hết hạn để worker khác tiếp quản. Cần tránh tình huống worker cũ sống lại và tiếp tục ghi sau khi lease đã được cấp cho worker mới.

Có thể dùng fencing token hoặc version tăng dần để storage từ chối ghi từ worker có quyền cũ. Kiểm thử nên mô phỏng worker bị treo, lease hết hạn, worker mới tiếp quản rồi worker cũ tiếp tục chạy.

### 7.2. Job có thể chạy lại

Một bước job nên được thiết kế idempotent hoặc có trạng thái chuyển tiếp rõ. Nếu một bước gửi thông báo, ghi hóa đơn hoặc cập nhật tồn kho, cần kiểm soát duplicate. Sau restart, so sánh job state, checkpoint, event ID và side effect thực tế.

## 8. Readiness, startup và liveness sau restart

Sau khi process mới khởi động, việc process tồn tại không có nghĩa nó đã sẵn sàng nhận traffic. Ứng dụng có thể còn đang nạp cấu hình, khôi phục connection pool, chạy migration tương thích, tải cache ban đầu hoặc kiểm tra dependency.

Ba loại probe có mục tiêu khác nhau:

| Probe | Mục tiêu | Khi nào nên báo đạt |
|---|---|---|
| Startup probe | Cho ứng dụng thời gian khởi tạo và xác nhận startup đã hoàn tất | Sau khi các bước khởi động cần thiết kết thúc |
| Readiness probe | Quyết định instance có thể nhận traffic mới không | Khi chức năng cần phục vụ đã sẵn sàng theo hợp đồng |
| Liveness probe | Phát hiện process bị treo hoặc không thể tự phục hồi | Khi trạng thái cho thấy cần restart process |

Không dùng liveness để kiểm tra mọi dependency bên ngoài nếu dependency tạm thời lỗi sẽ khiến toàn bộ instance restart liên tục. Readiness có thể loại instance khỏi traffic trong khi liveness vẫn khỏe. Startup probe giúp tránh liveness đánh dấu process khởi động chậm là bị treo trước khi startup hoàn tất.

### 8.1. Readiness sau restart

Readiness cần phản ánh khả năng nhận công việc mới, không chỉ việc cổng TCP đã mở. Tùy ứng dụng, điều kiện có thể gồm:

- Cấu hình và secret đã nạp thành công.
- Listener và route cần thiết đã khởi tạo.
- Database connection pool hoạt động và schema tương thích.
- Queue consumer hoặc publisher sẵn sàng theo vai trò.
- Cache ở trạng thái có thể phục vụ theo freshness policy.
- Các dependency bắt buộc có thể truy cập hoặc ứng dụng có chế độ suy giảm hợp lệ.
- Các bước recovery cục bộ và state reconciliation cần thiết đã hoàn tất.

Không nhất thiết mọi dependency tùy chọn phải khỏe mới cho phép instance nhận traffic. Điều kiện readiness cần phù hợp với critical path và degraded mode. Ví dụ, recommendation không hoạt động có thể không ngăn checkout; database chính không thể ghi an toàn thường phải ngăn thao tác tạo đơn.

### 8.2. Startup không nên báo sẵn sàng quá sớm

Nếu readiness chuyển sang healthy trước khi connection pool hoặc state store sẵn sàng, request đầu tiên có thể thất bại. Ngược lại, nếu readiness chờ một dependency tùy chọn vô thời hạn, instance có thể không bao giờ nhận traffic dù chức năng cốt lõi đã hoạt động.

Kiểm thử cần đo thời gian từ process start đến startup success, readiness success và request đầu tiên thành công. Ghi lỗi trong giai đoạn warm-up, thời điểm nhận traffic và tỷ lệ request thất bại trong quá trình chuyển trạng thái.

### 8.3. Probe quá nhạy và restart loop

Probe có timeout quá ngắn hoặc phụ thuộc vào một endpoint dễ dao động có thể khiến process bị restart lặp. Mỗi restart lại làm giảm capacity, tạo thêm lỗi và làm startup dependency tăng tải. Kiểm thử cần thử dependency chậm, CPU pressure và GC pause để xác minh probe không tạo vòng lặp tự khuếch đại.

## 9. Rolling restart và capacity trong lúc thay thế

Trong rolling restart, chỉ một phần instance dừng tại một thời điểm. Tuy nhiên, nếu số instance còn lại không đủ capacity, latency và error rate vẫn có thể tăng.

Trước khi rolling restart, xác định:

- Số instance tối thiểu cần để đáp ứng tải.
- Số instance tối đa được phép unavailable cùng lúc.
- Tốc độ thay thế và thời gian startup.
- Readiness gate trước khi tiếp tục thay instance kế tiếp.
- Hành vi khi một instance mới không bao giờ ready.
- Phiên bản cũ và mới có tương thích schema, message và session không.

Không chỉ kiểm tra rằng deployment hoàn tất. Theo dõi SLI đầu cuối, request đang chạy, connection reset, queue consumer, capacity và thời gian mỗi instance phục hồi. Nếu instance mới ready quá sớm, traffic có thể dồn vào nó trước khi warm-up xong.

### 9.1. Tương thích phiên bản

Trong rolling restart, producer cũ có thể phát message mà consumer mới đọc; consumer cũ có thể xử lý message do producer mới tạo. Schema database cũng có thể được dùng đồng thời bởi hai phiên bản.

Thiết kế theo hướng tương thích ngược và tiến, migration theo giai đoạn khi cần. Kiểm thử restart cần xác minh message chưa xử lý, session, cache key và dữ liệu không bị phiên bản mới diễn giải sai.

### 9.2. Capacity headroom

Khi một instance dừng, tải chuyển sang instance còn lại. Nếu hệ thống vốn chạy sát giới hạn, rolling restart có thể đẩy CPU, connection pool hoặc queue của instance còn sống vào vùng bão hòa. Đo headroom trước và trong quá trình restart; thử ở mức tải đại diện và mức cao có kiểm soát.

## 10. Thiết kế kịch bản kiểm thử restart

Một kịch bản cần nêu rõ giả thuyết, loại restart, thời điểm tạo fault, workload đang chạy, điểm dừng và tiêu chí phục hồi.

| Kịch bản | Cách thực hiện | Điều cần xác minh |
|---|---|---|
| Graceful restart khi request đọc đang chạy | Gửi request có thời gian xử lý dài rồi yêu cầu shutdown | Request hoàn tất hoặc bị hủy theo hợp đồng; client nhận kết quả rõ |
| Graceful restart khi request ghi đang chạy | Tạo transaction ghi và restart tại các pha khác nhau | Không có trạng thái nửa vời; retry không tạo duplicate |
| Restart khi gọi provider | Làm provider chậm và dừng process sau khi gửi request | Giao dịch chưa rõ được tra cứu; không phát sinh side effect trùng |
| Restart consumer sau side effect | Dừng worker sau commit nhưng trước ack | Redelivery an toàn, side effect chỉ xảy ra đúng số lần |
| Restart giữa job nhiều bước | Dừng worker sau checkpoint và trước checkpoint | Job tiếp tục từ mốc đúng hoặc chạy lại an toàn |
| Forced kill | Buộc dừng process trong khi có in-flight work | State phục hồi, message retry và không mất dữ liệu |
| Startup dependency chậm | Làm database hoặc cache sẵn sàng muộn | Startup/readiness/liveness hoạt động đúng |
| Rolling restart dưới tải | Thay instance từng bước trong workload liên tục | Capacity, SLI, routing và tương thích phiên bản |

### 10.1. Chọn điểm dừng có kiểm soát

Với request hoặc job nhiều bước, hãy xác định các điểm dừng trước khi chạy:

1. Trước khi nhận việc.
2. Sau khi nhận việc.
3. Sau khi đọc dữ liệu.
4. Sau khi gọi dependency.
5. Sau side effect nhưng trước commit/checkpoint.
6. Sau commit/checkpoint nhưng trước ack/response.
7. Trong cleanup.

Chỉ tạo fault trên môi trường thử nghiệm được cô lập. Dùng marker hoặc hook thử nghiệm để xác định điểm dừng chính xác; tránh dựa vào sleep ngẫu nhiên khiến kết quả khó tái hiện.

### 10.2. Workload trong lúc restart

Không nên chỉ có một request thử duy nhất. Dùng workload có request mới, request đang chạy và công việc nền để quan sát cả routing lẫn drain. Ghi offered load, achieved load, số request in-flight và số job đang xử lý trước khi restart.

Nếu mục tiêu là kiểm tra rolling restart, giữ tải trong suốt quá trình thay thế. Nếu mục tiêu là forced termination, có thể dùng một nhóm giao dịch nhận diện riêng để đối soát chính xác.

## 11. Tiêu chí đạt và các chỉ số cần đo

Đánh giá restart qua kết quả người dùng, công việc và dữ liệu, không chỉ qua trạng thái process.

| Nhóm | Chỉ số/bằng chứng | Tiêu chí cần xác định |
|---|---|---|
| Request | In-flight count, success/error/timeout, connection reset | Request hoàn tất hoặc thất bại theo hợp đồng |
| Latency | p50/p95/p99 trong lúc restart và sau restart | Không vượt mục tiêu hoặc phục hồi trong thời hạn |
| Drain | Thời gian ngừng nhận request mới và thời gian drain | Nằm trong shutdown deadline |
| Queue | Delivery count, ack, redelivery, lag, oldest age | Không mất message; duplicate được xử lý an toàn |
| Job | Checkpoint, lease, job state và completion | Tiếp tục đúng bước, không bỏ hoặc lặp side effect |
| Database | Commit, rollback, transaction pending và bản ghi cuối | Không có dữ liệu sai hoặc trạng thái mơ hồ không được xử lý |
| Startup | Startup duration, readiness time và request đầu tiên thành công | Không nhận traffic trước khi sẵn sàng |
| Capacity | CPU, memory, pool và số instance ready | Instance còn lại đủ khả năng phục vụ |
| Recovery | Error rate, backlog drain, data reconciliation | Trở lại vùng SLI/SLO và hoàn tất đối soát |

### 11.1. Thời gian phục hồi

Có thể đo riêng:

- Thời gian từ khi bắt đầu shutdown đến khi instance ngừng nhận traffic mới.
- Thời gian từ process exit đến process mới start.
- Thời gian từ process start đến startup success.
- Thời gian từ process start đến readiness success.
- Thời gian từ readiness đến request đầu tiên thành công.
- Thời gian từ restart đến khi SLI đầu cuối ổn định.
- Thời gian đến khi backlog và dữ liệu được đối soát.

Không gộp tất cả thành một con số nếu mục tiêu cần biết bottleneck ở giai đoạn nào. Với RTO, ghi rõ điểm bắt đầu và điểm kết thúc được dùng; service restored có thể sớm hơn full recovery khi còn backlog hoặc pending transaction.

### 11.2. Đối soát dữ liệu

Đối với giao dịch có ID riêng, so sánh:

- Request logic đã gửi.
- Transaction đã commit.
- Event đã được ghi vào outbox/broker.
- Message đã ack hoặc còn pending.
- Side effect tại provider.
- Trạng thái cuối của entity.

Kết quả cần phân loại rõ: hoàn tất, thất bại chắc chắn, đang xử lý hoặc chưa xác định. Không xóa bản ghi nghi ngờ duplicate trước khi lưu bằng chứng.

## 12. Quan sát và timeline của một lần restart

Ghi các mốc sau bằng timestamp có thể đối chiếu:

| Mốc | Ý nghĩa |
|---|---|
| T0 | Workload baseline ổn định |
| T_signal | Tiến trình nhận yêu cầu shutdown hoặc bị fault |
| T_unready | Readiness chuyển sang false |
| T_stop_accept | Listener/consumer ngừng nhận công việc mới |
| T_last_inflight | Request hoặc job đang chạy cuối cùng kết thúc hoặc bị hủy |
| T_exit | Process cũ thoát |
| T_start | Process mới bắt đầu |
| T_startup | Startup probe thành công |
| T_ready | Readiness chuyển sang true |
| T_first_success | Request nghiệp vụ đầu tiên thành công |
| T_stable | SLI/SLO ổn định trong cửa sổ đã định nghĩa |
| T_reconcile | Công việc và dữ liệu được đối soát xong |

Thu thập metrics, logs và traces theo cùng experiment ID hoặc correlation ID. Đồng bộ đồng hồ và ghi rõ event time với ingestion time. Nếu telemetry bị mất trong lúc process dừng, bổ sung bằng chứng từ load balancer, broker, database hoặc orchestrator.

Các metric hữu ích:

- In-flight request và active task.
- Shutdown duration và số task bị timeout.
- Startup duration, readiness transitions và restart count.
- HTTP error, timeout, connection reset và latency.
- Consumer active, delivery count, ack/nack và lag.
- Job checkpoint, lease expiry và retry.
- Database transaction commit/rollback và connection pool.
- SLI đầu cuối và thời gian drain backlog.

## 13. Ví dụ: restart worker khi đang xử lý đơn hàng

Giả sử API checkout ghi đơn hàng và outbox event trong cùng transaction. Worker nhận event OrderCreated, cập nhật projection và yêu cầu gửi thông báo. Worker có thể bị restart giữa lúc xử lý.

### 13.1. Thiết kế xử lý

1. Mỗi event có event ID ổn định.
2. Worker nhận event và kiểm tra inbox/processed ID.
3. Worker cập nhật projection trong transaction cùng với dấu đã xử lý nếu cùng database.
4. Nếu cần gọi provider bên ngoài, dùng idempotency key hoặc ghi trạng thái pending để đối soát.
5. Worker ack message sau khi side effect local đã commit.
6. Khi shutdown, worker ngừng nhận message mới và drain message đang xử lý trong giới hạn.

### 13.2. Thử graceful restart

1. Tạo một nhóm đơn hàng thử có ID riêng.
2. Bắt đầu xử lý event và xác nhận một số message đang in-flight.
3. Gửi yêu cầu graceful shutdown.
4. Quan sát readiness, ngừng polling và thời gian drain.
5. Khởi động worker mới.
6. Xác minh event đã commit được ack, event chưa hoàn tất được giao lại.
7. Đối soát projection, notification và trạng thái đơn.

### 13.3. Thử forced termination

1. Tạo event mới và chặn worker tại điểm sau khi projection commit nhưng trước ack.
2. Buộc dừng process.
3. Khởi động worker mới và chờ broker redeliver event.
4. Xác minh inbox hoặc idempotency ngăn side effect trùng.
5. Kiểm tra event cuối cùng được ack và backlog trở về giới hạn.

### 13.4. Tiêu chí đạt minh họa

- Không có event đã commit bị mất do ack quá sớm.
- Event được giao lại không tạo side effect nghiệp vụ trùng.
- Job chưa hoàn tất được tiếp tục hoặc chạy lại an toàn.
- Readiness của worker chỉ đạt khi cấu hình, kết nối và state cần thiết đã sẵn sàng.
- Queue lag và oldest message age trở lại giới hạn.
- SLI đầu cuối và thời gian phục hồi nằm trong mục tiêu.

## 14. Ví dụ: restart API khi request ghi đang chạy

Giả sử API tạo yêu cầu hoàn tiền. Request gửi lệnh đến payment provider, provider xử lý nhưng response bị chậm. Trong lúc chờ, process API bị restart.

Một thiết kế an toàn cần:

- Transaction ID hoặc idempotency key ổn định.
- Trạng thái giao dịch có thể là pending/unknown khi chưa xác minh được.
- Endpoint tra cứu trạng thái hoặc worker đối soát.
- Retry không tạo yêu cầu hoàn tiền mới cho cùng thao tác logic.
- Audit record cho request, attempt và kết quả provider.

Kịch bản kiểm thử:

1. Gửi yêu cầu hoàn tiền với idempotency key duy nhất.
2. Cho provider stub ghi nhận side effect nhưng trì hoãn response.
3. Restart API trước khi response đến.
4. Client thử lại cùng key hoặc truy vấn trạng thái.
5. Xác minh provider chỉ có một giao dịch logic và API trả trạng thái nhất quán.
6. Đối soát database, provider stub và audit log.

Nếu API trả lỗi chung và client gửi lại bằng key mới, hệ thống có thể tạo hoàn tiền trùng. Vì vậy, kiểm thử cần bao gồm hành vi retry của client, không chỉ trạng thái server sau restart.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm thử restart khi không có traffic | Bỏ sót request đang chạy và queue in-flight | Tạo workload có request/job nhận diện |
| Chỉ thử graceful shutdown | Không thấy lỗi khi process bị kill đột ngột | Thử cả graceful và forced termination |
| Đánh dấu unready nhưng vẫn nhận message | Worker mới tiếp tục lấy việc trong lúc shutdown | Dừng polling/consumer riêng |
| Ack trước khi commit | Message có thể mất sau crash | Ack sau commit hoặc dùng transaction phù hợp |
| Commit rồi crash trước ack nhưng không idempotent | Side effect trùng khi redelivery | Dùng event ID, inbox hoặc idempotent update |
| Chờ drain vô hạn | Process bị buộc dừng và deployment kéo dài | Có deadline và chính sách cho việc còn lại |
| Readiness chỉ kiểm tra port mở | Traffic đến trước khi dependency/state sẵn sàng | Kiểm tra chức năng và critical dependency |
| Liveness phụ thuộc mọi dịch vụ bên ngoài | Dependency chập chờn gây restart loop | Tách liveness, readiness và degraded mode |
| Không kiểm tra tương thích phiên bản | Rolling restart làm message/schema lỗi | Kiểm tra compatibility và migration |
| Chỉ kiểm tra process mới chạy | Bỏ sót backlog, transaction pending và dữ liệu sai | Đo SLI, đối soát và recovery completion |

## 16. Checklist trước khi kết luận

- [ ] Đã xác định loại restart: graceful, forced, crash, rolling hay replacement.
- [ ] Workload có request và job đang chạy với ID/correlation riêng.
- [ ] Có định nghĩa cho request được hoàn tất, hủy hoặc chuyển trạng thái chưa xác định.
- [ ] Readiness được hạ trước khi ngừng nhận traffic mới.
- [ ] Listener, scheduler và queue consumer đều có quy trình drain.
- [ ] Shutdown deadline phù hợp với grace period của môi trường.
- [ ] Transaction, ack, checkpoint, lease và side effect có ranh giới rõ.
- [ ] Retry sau restart có idempotency hoặc cơ chế tra cứu trạng thái.
- [ ] Đã thử forced termination ở các điểm commit/ack quan trọng.
- [ ] Startup, readiness và liveness được kiểm tra riêng.
- [ ] Instance mới không nhận traffic trước khi sẵn sàng.
- [ ] Rolling restart có đủ capacity và tương thích phiên bản.
- [ ] Đã đo request error, latency, drain, startup và recovery time.
- [ ] Queue, job, transaction và dữ liệu được đối soát sau restart.
- [ ] Log, metrics, trace và timeline được lưu bằng experiment ID.

Khởi động lại tiến trình khi vẫn có request hoặc công việc đang chạy là tình huống vận hành bình thường nhưng có nhiều ranh giới dễ gây mất hoặc lặp side effect. Graceful shutdown cần ngừng nhận việc mới và drain trong deadline; forced termination cần dựa vào transaction, idempotency, ack và checkpoint để phục hồi an toàn; tiến trình mới cần startup và readiness đúng trước khi nhận traffic. Kiểm thử chỉ đạt khi request có kết quả rõ, công việc nền được tiếp tục hoặc giao lại an toàn, dữ liệu được đối soát và SLI/SLO trở lại mục tiêu.
