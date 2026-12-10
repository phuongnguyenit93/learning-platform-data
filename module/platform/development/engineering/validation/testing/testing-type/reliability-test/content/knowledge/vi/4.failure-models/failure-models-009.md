# Mô hình hóa sự cố đơn lẻ trước khi kết hợp nhiều sự cố

Kiểm thử độ tin cậy cần mô tả được hệ thống sẽ phản ứng thế nào khi một thành phần hoặc một phụ thuộc gặp lỗi. Trước khi mô phỏng nhiều lỗi cùng lúc, nhóm cần hiểu từng lỗi riêng lẻ: điều kiện nào tạo ra lỗi, thành phần nào chịu tác động, dấu hiệu nào cho thấy hệ thống đã phát hiện lỗi, hành vi suy giảm nào được mong đợi và trạng thái nào phải được giữ nguyên sau phục hồi.

Mô hình hóa sự cố là bước chuyển từ một ý tưởng chung như “database có thể bị lỗi” thành một kịch bản có thể kiểm chứng. Mô hình tốt xác định được lỗi đầu vào, phạm vi ảnh hưởng, cơ chế bảo vệ liên quan, kết quả quan sát và điều kiện kết thúc. Khi mỗi lỗi đơn lẻ đã được hiểu và có bằng chứng, nhóm mới có cơ sở kết hợp chúng để tìm ra tương tác phức tạp giữa các cơ chế.

Trong module kiểm thử độ tin cậy, cách tiếp cận này hỗ trợ xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu, failover và khôi phục theo RTO/RPO. Trọng tâm của bài là mô hình hóa và xác minh từng loại sự cố trước, sau đó dùng các mô hình đã hiểu để thiết kế thử nghiệm kết hợp có kiểm soát.

## 1. Sự cố, lỗi và tác động quan sát được

Trong thực tế, cần phân biệt ba khái niệm:

- **Fault (lỗi tiềm ẩn hoặc nguyên nhân):** điều kiện bất thường bên trong hệ thống hoặc môi trường, chẳng hạn một kết nối bị reset, một replica ngừng cập nhật hoặc dung lượng đĩa cạn.
- **Error (trạng thái sai):** trạng thái nội bộ không còn đúng như thiết kế, ví dụ transaction ở trạng thái không xác định, dữ liệu giữa hai bản sao không đồng nhất hoặc bộ đếm retry vượt giới hạn.
- **Failure (sự cố biểu hiện ra ngoài):** hệ thống không cung cấp hành vi đã cam kết, chẳng hạn request timeout, giao dịch bị mất hoặc người dùng nhận trạng thái sai.

Một fault không phải lúc nào cũng dẫn đến failure. Cơ chế timeout, retry có giới hạn, circuit breaker, replica hoặc hàng đợi bền vững có thể ngăn lỗi lan ra người dùng. Ngược lại, một lỗi nhỏ ở phụ thuộc bắt buộc có thể làm hỏng toàn bộ luồng nghiệp vụ nếu hệ thống không cô lập được tác động.

Mô hình hóa cần đi theo chuỗi nguyên nhân và tác động:

~~~mermaid
flowchart LR
    F[Fault được tạo] --> E[Trạng thái lỗi bên trong]
    E --> D{Cơ chế phát hiện và bảo vệ}
    D -->|Có hiệu lực| C[Suy giảm có kiểm soát]
    D -->|Không hiệu lực| X[Failure ở ranh giới người dùng]
    C --> R[Phục hồi]
    X --> R
    R --> V[Kiểm tra chức năng và dữ liệu]
~~~

Ví dụ: một dịch vụ tồn kho không phản hồi là fault ở phụ thuộc. Checkout có thể phát hiện timeout và từ chối giao dịch rõ ràng; khi đó lỗi không tạo đơn hàng sai. Nếu checkout tiếp tục xác nhận đơn hàng bằng dữ liệu tồn kho cũ mà không có quy tắc cho phép, fault đã tạo ra failure về tính đúng đắn nghiệp vụ.

Không nên chỉ mô tả fault theo tên công nghệ như “Kafka down” hoặc “database chết”. Hãy mô tả điều mà thành phần gọi thực sự quan sát: kết nối bị từ chối, phản hồi chậm, mất xác nhận commit, replica stale, consumer không tiến triển hay dữ liệu bị thiếu.

## 2. Bắt đầu từ luồng nghiệp vụ và sơ đồ phụ thuộc

Một lỗi chỉ có ý nghĩa khi đặt trong ngữ cảnh của chức năng mà nó có thể ảnh hưởng. Trước khi chọn fault, hãy vẽ luồng nghiệp vụ từ điểm bắt đầu đến kết quả cuối cùng, đánh dấu các thành phần bắt buộc, tùy chọn, đồng bộ, bất đồng bộ và các ranh giới dữ liệu.

Ví dụ, luồng đặt hàng có thể gồm:

~~~mermaid
flowchart LR
    U[Người dùng] --> G[API Gateway]
    G --> C[Checkout]
    C --> I[Dịch vụ tồn kho]
    C --> P[Cổng thanh toán]
    C --> DB[(Database đơn hàng)]
    DB --> O[Transactional outbox]
    O --> Q[Message broker]
    Q --> N[Dịch vụ thông báo]
~~~

Với sơ đồ này, nhóm có thể đặt câu hỏi cụ thể:

1. Nếu dịch vụ tồn kho chậm, checkout chờ tối đa bao lâu?
2. Nếu cổng thanh toán đã xử lý nhưng phản hồi bị mất, làm sao xác định kết quả?
3. Nếu database chuyển primary, request đang ghi được xử lý ra sao?
4. Nếu broker ngừng tiêu thụ, sự kiện đã commit được lưu ở đâu?
5. Nếu dịch vụ thông báo ngừng hoạt động, đơn hàng cốt lõi có tiếp tục hoàn tất được không?

Phân loại phụ thuộc theo vai trò:

| Loại phụ thuộc | Ý nghĩa | Câu hỏi khi mô hình hóa |
|---|---|---|
| Bắt buộc, đồng bộ | Kết quả của nó cần có trước khi luồng hiện tại tiếp tục | Timeout hoặc lỗi có làm nghiệp vụ thất bại không? |
| Có thể dự phòng | Có replica, vùng hoặc nhà cung cấp thay thế | Điều kiện chuyển đổi là gì và dữ liệu có đủ mới không? |
| Bất đồng bộ | Công việc được xử lý sau khi giao dịch chính commit | Sự kiện có bền vững và xử lý lại an toàn không? |
| Tùy chọn | Có thể bỏ qua hoặc suy giảm chức năng | Hành vi tối thiểu nào vẫn đáp ứng nghiệp vụ? |
| Dùng chung | Nhiều dịch vụ phụ thuộc vào cùng một tài nguyên | Lỗi có thể tạo phạm vi ảnh hưởng rộng đến đâu? |

Sơ đồ phụ thuộc cũng giúp xác định blast radius, tức phạm vi người dùng, dịch vụ, tenant hoặc dữ liệu có thể bị ảnh hưởng. Một fault ở một worker có thể chỉ làm chậm một loại tác vụ; fault ở DNS, identity provider hoặc mạng dùng chung có thể ảnh hưởng nhiều luồng cùng lúc.

## 3. Các chiều cần có trong một mô hình lỗi

Một mô hình sự cố có thể được mô tả theo các chiều sau:

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| Thành phần | Lỗi xảy ra ở đâu? | API, database, broker, node, vùng hoặc nhà cung cấp |
| Dạng lỗi | Thành phần biểu hiện thế nào? | Chậm, từ chối kết nối, trả dữ liệu sai, dừng, mất quyền ghi |
| Phạm vi | Bao nhiêu request hoặc đối tượng bị ảnh hưởng? | Một instance, một shard, một vùng, một tenant |
| Thời lượng | Lỗi kéo dài bao lâu? | Một lần ngắt ngắn, gián đoạn kéo dài, lỗi lặp theo chu kỳ |
| Tần suất | Lỗi xảy ra một lần hay lặp lại? | Một timeout, timeout ngẫu nhiên, lỗi mỗi lần retry |
| Khả năng phát hiện | Hệ thống nhận biết bằng tín hiệu nào? | Health check, timeout, heartbeat, lag hoặc checksum |
| Cơ chế bảo vệ | Hệ thống phản ứng ra sao? | Retry, circuit breaker, bulkhead, failover, backpressure |
| Hành vi nghiệp vụ | Người dùng và dữ liệu quan sát điều gì? | Từ chối rõ ràng, chờ xử lý, trạng thái chưa xác định |
| Phục hồi | Điều kiện nào cho phép trở lại bình thường? | Phụ thuộc khỏe, replica đồng bộ, hàng đợi đã xả |

Mỗi chiều cần có giá trị cụ thể trong kịch bản. “Mạng chập chờn” quá mơ hồ; “tạo độ trễ bổ sung 800 ms trên các kết nối từ checkout đến dịch vụ tồn kho trong 3 phút” có thể đo và tái hiện. Ngưỡng, thời lượng và phạm vi cần được chọn theo môi trường thử nghiệm và mục tiêu nghiệp vụ, không lấy ví dụ minh họa làm cấu hình mặc định.

## 4. Phân loại các dạng sự cố đơn lẻ

### 4.1. Lỗi kết nối và lỗi mạng

Các biểu hiện có thể gồm kết nối bị từ chối, reset, mất gói, DNS không phân giải được, route không tới được hoặc kết nối bị đóng giữa chừng.

Khi mô hình hóa, cần xác định hướng kết nối, loại lưu lượng, phạm vi nguồn/đích, thời lượng và cách fault được áp dụng. Một lỗi mạng chỉ ảnh hưởng chiều ghi có thể tạo ra kết quả khác với lỗi ảnh hưởng cả đọc và ghi.

Hành vi cần quan sát:

- Client nhận được lỗi rõ ràng hay chờ đến khi hết timeout?
- Kết nối có được tái lập theo giới hạn đã định không?
- Retry có làm tăng tải lên hệ thống đang lỗi không?
- Request bị ngắt giữa chừng có thể đã được server xử lý hay chưa?
- Sau khi mạng phục hồi, connection pool và hàng đợi có trở lại ổn định không?

### 4.2. Lỗi phản hồi chậm

Phụ thuộc chậm có thể nguy hiểm hơn lỗi từ chối rõ ràng vì request và thread tiếp tục bị giữ. Khi mô hình hóa, phân biệt độ trễ cố định với độ trễ ngẫu nhiên, độ trễ ở một tỷ lệ request với độ trễ trên toàn bộ request, và độ trễ xảy ra trước hay sau khi phụ thuộc thực hiện side effect.

Các tín hiệu cần thu thập gồm latency theo phân vị, số request đang chờ, timeout, retry, thread pool, connection pool và thời gian hoàn tất nghiệp vụ. Một bài thử tốt xác định được điểm mà latency phụ thuộc bắt đầu làm SLI đầu cuối suy giảm.

### 4.3. Lỗi trả về hoặc lỗi giao thức

Ví dụ gồm HTTP 5xx, lỗi giao thức, phản hồi thiếu trường, schema không hợp lệ hoặc mã trạng thái không khớp hợp đồng. Cần kiểm tra client phân biệt được lỗi có thể retry với lỗi không nên retry hay không.

Nếu một phản hồi không hợp lệ nhưng được client coi là thành công, dữ liệu sai có thể lan qua các bước sau. Mô hình lỗi cần nêu rõ cách xác thực phản hồi, cách ghi log và hành vi fallback.

### 4.4. Lỗi tiến trình hoặc nút

Một worker, container, VM hoặc node có thể dừng đột ngột, bị kill, mất heartbeat hoặc không còn nhận tải. Mô hình cần xác định thành phần điều phối có phát hiện lỗi không, request đang chạy được xử lý ra sao và công việc chưa hoàn tất có được giao lại an toàn không.

Đối với worker bất đồng bộ, hãy kiểm tra lease, visibility timeout, cơ chế ack và deduplication. Nếu worker bị dừng sau khi tạo side effect nhưng trước khi ack, message có thể được giao lại. Consumer phải tránh tạo hiệu ứng nghiệp vụ trùng.

### 4.5. Lỗi lưu trữ và cơ sở dữ liệu

Các fault đơn lẻ có thể gồm mất kết nối database, replica lag, lỗi ghi, hết connection pool, read-only mode, lỗi đĩa hoặc chuyển đổi primary.

Cần phân biệt:

- Transaction chưa bắt đầu.
- Transaction đã bắt đầu nhưng chưa commit.
- Commit thành công nhưng phản hồi commit bị mất.
- Commit chưa bền vững hoặc replica chưa nhận dữ liệu.
- Read trả về dữ liệu cũ theo mô hình nhất quán đã cam kết.

Mỗi trạng thái đòi hỏi cách xử lý khác nhau. Đặc biệt, timeout khi commit không đủ để kết luận giao dịch đã thất bại. Cần truy vấn theo transaction ID hoặc idempotency key và đối soát trạng thái trước khi thử lại thao tác có side effect.

### 4.6. Lỗi hàng đợi và xử lý sự kiện

Broker hoặc consumer có thể không nhận message, không phát message, bị lag, giao message lặp hoặc thay đổi thứ tự. Mô hình hóa một fault tại broker cần kiểm tra cả producer, broker và consumer:

- Producer đã ghi sự kiện bền vững chưa?
- Sự kiện được ack ở thời điểm nào?
- Có nguy cơ mất sự kiện giữa commit nghiệp vụ và publish không?
- Consumer có idempotent khi nhận lại cùng event ID không?
- Hàng đợi có giới hạn và có backpressure không?
- Sau phục hồi, tốc độ xử lý có đủ để xả backlog trong thời gian chấp nhận được không?

### 4.7. Quá tải tài nguyên

Fault quá tải có thể tập trung vào CPU, bộ nhớ, thread pool, connection pool, I/O, dung lượng đĩa hoặc quota. Không nên chỉ tăng request rate; hãy xác định tài nguyên cụ thể cần kiểm tra và tín hiệu bão hòa.

Kết quả mong đợi có thể gồm từ chối sớm, rate limiting, load shedding hoặc backpressure. Cần kiểm tra rằng một nhóm công việc không chiếm hết tài nguyên của nhóm khác và sau khi giảm tải, hệ thống phục hồi mà không để lại backlog không kiểm soát.

### 4.8. Lỗi cấu hình và danh tính

Một cấu hình sai, chứng thư hết hạn, secret không hợp lệ, token hết hạn hoặc quyền truy cập bị thu hồi có thể khiến thành phần không thể giao tiếp. Mô hình hóa cần xác định cách lỗi được phát hiện, cách xoay vòng hoặc làm mới thông tin xác thực và tác động của cache cấu hình.

Không đưa secret thật vào dữ liệu thử hoặc log. Dùng danh tính và thông tin xác thực thử nghiệm có thể thu hồi, đồng thời kiểm tra rằng lỗi quyền truy cập được báo cáo rõ ràng.

## 5. Viết giả thuyết cho một fault đơn lẻ

Một giả thuyết kiểm thử nên mô tả điều kiện, phản ứng mong đợi và tiêu chí thành công. Có thể dùng cấu trúc:

> Khi **fault cụ thể** xảy ra ở **thành phần và phạm vi xác định**, hệ thống phải **phát hiện và phản ứng theo cơ chế đã thiết kế**, giữ **các bất biến nghiệp vụ**, và trở lại trạng thái ổn định trong **giới hạn đo được**.

Ví dụ:

“Khi dịch vụ tồn kho không phản hồi trong 5 giây đối với request checkout thử nghiệm, Checkout phải dừng giao dịch trong timeout đã cấu hình, không tạo đơn hàng xác nhận tồn kho chưa được kiểm tra, ghi lại mã tương quan và phục hồi tỷ lệ thành công sau khi phụ thuộc hoạt động lại.”

Giả thuyết này có thể được kiểm tra vì đã chỉ rõ:

- Fault: phụ thuộc tồn kho không phản hồi.
- Phạm vi: request checkout thử nghiệm.
- Phản ứng: timeout và dừng giao dịch.
- Bất biến: không xác nhận tồn kho chưa được kiểm tra.
- Bằng chứng: trạng thái đơn hàng, log và correlation ID.
- Phục hồi: tỷ lệ thành công trở lại sau khi phụ thuộc khỏe.

Một giả thuyết yếu như “hệ thống vẫn ổn định khi database lỗi” không xác định được thế nào là ổn định, lỗi database là lỗi nào, tác động ở đâu và cần đo điều gì.

## 6. Thiết kế phép thử cô lập một lỗi

Trước khi thực thi, hãy xác nhận các điều kiện sau:

1. **Môi trường:** biết rõ môi trường thử, phiên bản, cấu hình và dữ liệu đang dùng.
2. **Phạm vi fault:** xác định đúng một thành phần hoặc một đường phụ thuộc chịu lỗi.
3. **Tải nền:** có tải đại diện nhưng đủ nhỏ để quan sát được tác động.
4. **Baseline:** đo SLI và trạng thái hệ thống trước khi tạo fault.
5. **Quan sát:** có metrics, logs, traces và dữ liệu nghiệp vụ cần thiết.
6. **Điều kiện dừng:** có ngưỡng dừng nếu lỗi lan ngoài phạm vi hoặc dữ liệu bị đe dọa.
7. **Phục hồi:** biết cách loại bỏ fault, kiểm tra trạng thái và đưa hệ thống về bình thường.

Một trình tự điển hình:

~~~mermaid
flowchart TD
    A[Chốt giả thuyết và phạm vi] --> B[Kiểm tra baseline]
    B --> C[Xác nhận quan sát và điều kiện dừng]
    C --> D[Tạo một fault]
    D --> E[Đo phản ứng và tác động]
    E --> F{Đạt tiêu chí?}
    F -->|Có| G[Loại bỏ fault]
    F -->|Không| H[Ghi nhận sai lệch và dừng theo ngưỡng]
    H --> G
    G --> I[Kiểm tra phục hồi và dữ liệu]
    I --> J[Lưu bằng chứng và kết luận]
~~~

Thực hiện một fault tại một thời điểm giúp xác định quan hệ nguyên nhân-kết quả. Nếu vừa ngắt mạng, vừa tăng tải, vừa dừng database, nhóm khó biết cơ chế nào gây ra lỗi hoặc cơ chế bảo vệ nào đã thất bại.

## 7. Ví dụ mô hình hóa các fault đơn lẻ

| Fault đơn lẻ | Cách tạo tác động trong môi trường thử | Hành vi mong đợi | Bằng chứng |
|---|---|---|---|
| Dịch vụ tồn kho chậm | Tăng latency có giới hạn trên đường gọi checkout → tồn kho | Timeout có giới hạn; không xác nhận tồn kho sai | Trace, latency, trạng thái đơn hàng |
| Cổng thanh toán từ chối kết nối | Từ chối kết nối thử nghiệm đến endpoint thanh toán | Lỗi được hiển thị rõ; không tạo trạng thái đã thanh toán giả | Mã giao dịch, log, trạng thái thanh toán |
| Broker tạm ngừng tiêu thụ | Tạm dừng consumer thử nghiệm | Sự kiện đã commit vẫn bền vững và có thể xử lý sau | Outbox, backlog, tuổi sự kiện |
| Worker bị dừng | Dừng một worker thử nghiệm giữa quá trình xử lý | Lease hết hạn hoặc công việc được giao lại an toàn | Event ID, số lần giao, side effect |
| Replica bị trễ | Giới hạn đồng bộ hoặc dùng replica thử nghiệm có lag | Hành vi đọc tuân theo hợp đồng nhất quán | Replication lag, kết quả đọc, mốc commit |
| Connection pool cạn | Giới hạn pool trong môi trường thử | Request bị chờ hoặc từ chối theo chính sách; không treo vô hạn | Pool saturation, timeout, queue depth |
| Disk gần đầy | Dùng giới hạn dung lượng trong volume thử nghiệm | Cảnh báo và từ chối ghi an toàn trước khi dữ liệu hỏng | Disk usage, lỗi ghi, tính toàn vẹn |
| Token hết hạn | Dùng token thử nghiệm có thời hạn ngắn | Làm mới hoặc từ chối rõ; không dùng quyền cũ | Log xác thực, mã lỗi, thời gian phục hồi |

Các phương pháp tạo fault cần được chọn theo công cụ và kiến trúc thực tế. Không dùng thao tác phá hủy dữ liệu hoặc gây gián đoạn trên môi trường thật nếu chưa có phê duyệt và phương án khôi phục được xác nhận. Trong phạm vi bài kiểm thử, nên dùng môi trường cô lập hoặc traffic thử có thể nhận diện.

## 8. Đánh giá kết quả của một fault đơn lẻ

Kết quả không chỉ là “test pass” hoặc “test fail”. Hãy đánh giá ít nhất năm lớp:

### 8.1. Phát hiện

Hệ thống có nhận ra fault không? Thời gian từ lúc fault bắt đầu đến khi metric, alert hoặc cơ chế bảo vệ phản ứng là bao lâu? Có tín hiệu nào bị thiếu hoặc báo sai không?

### 8.2. Cô lập tác động

Fault có lan sang thành phần không liên quan không? Bulkhead, circuit breaker, timeout, rate limit hoặc cơ chế dự phòng có giới hạn blast radius như dự kiến không? Nếu một phụ thuộc chậm làm cạn thread pool của toàn dịch vụ, đây là dấu hiệu cô lập chưa đủ.

### 8.3. Hành vi người dùng

Người dùng nhận được kết quả hợp đồng nào: thành công, từ chối rõ ràng, đang xử lý hay trạng thái chưa xác định? Thông báo có nhất quán với trạng thái thực tế không? Một phản hồi lỗi rõ ràng có thể chấp nhận được trong fault test nếu nghiệp vụ không thể tiếp tục an toàn; một phản hồi thành công giả là lỗi nghiêm trọng.

### 8.4. Tính toàn vẹn dữ liệu

Đối chiếu dữ liệu trước và sau thử nghiệm. Kiểm tra bản ghi thiếu, trùng, trạng thái chuyển tiếp, sự kiện chưa phát, khoản thanh toán chưa rõ kết quả và bất biến nghiệp vụ. Đừng kết luận đạt chỉ vì API hoạt động lại.

### 8.5. Phục hồi

Sau khi bỏ fault, đo thời gian để chức năng đạt lại SLI mục tiêu, backlog được xử lý và dữ liệu hội tụ. Phân biệt thời điểm tiến trình khởi động với thời điểm nghiệp vụ thực sự sẵn sàng. Ghi lại thời gian phát hiện, thời gian chuyển đổi, thời gian phục hồi và các bước can thiệp thủ công.

## 9. Khi nào được kết hợp nhiều fault?

Chỉ nên kết hợp nhiều fault sau khi từng fault riêng lẻ đã được mô tả, chạy thử và hiểu rõ. Điều kiện tối thiểu trước khi kết hợp:

- Mỗi fault có giả thuyết, phạm vi, cách tạo và cách loại bỏ rõ ràng.
- Kết quả đơn lẻ đã được ghi lại, gồm SLI, dữ liệu và thời gian phục hồi.
- Nhóm biết cơ chế bảo vệ nào phản ứng với từng fault.
- Các điều kiện dừng và phương án phục hồi đã được kiểm chứng.
- Có lý do cụ thể cho tổ hợp cần thử, ví dụ hai fault có thể tương tác qua cùng một tài nguyên.

Kết hợp nhiều fault nhằm kiểm tra tương tác, không phải tăng số lượng lỗi cho bài test trông phức tạp hơn. Một tổ hợp có giá trị khi nó kiểm tra một giả thuyết mới mà các thử nghiệm đơn lẻ chưa trả lời.

Ví dụ, sau khi đã kiểm tra riêng:

1. Dịch vụ tồn kho chậm nhưng checkout timeout đúng cách.
2. Hệ thống chịu được tải tăng mà vẫn giữ giới hạn thread pool.

Nhóm có thể kết hợp tải tăng với độ trễ tồn kho để kiểm tra retry có khuếch đại tải và làm cạn pool hay không. Tổ hợp này có giả thuyết rõ: “Khi phụ thuộc tồn kho chậm trong lúc checkout nhận tải cao, giới hạn retry và bulkhead phải ngăn số request chờ tăng mất kiểm soát, giữ các dịch vụ khác hoạt động và phục hồi backlog trong giới hạn đã định.”

Không nên kết hợp ngay ba hoặc bốn fault nếu chưa hiểu tương tác. Khi kết quả không đạt, cần biết cách quy nguyên nhân và có thể giảm tổ hợp để tìm yếu tố gây ra sai lệch.

## 10. Xây dựng ma trận kết hợp có thứ tự

Có thể biểu diễn các fault đã xác minh trong ma trận:

| Mã | Fault | Đã kiểm thử riêng | Cơ chế chính được kiểm tra |
|---|---|---:|---|
| F1 | Phụ thuộc tồn kho chậm | Có | Timeout, retry, circuit breaker |
| F2 | Tải checkout tăng cao | Có | Rate limit, bulkhead, backpressure |
| F3 | Broker không tiêu thụ | Có | Outbox, backlog, idempotent consumer |
| F4 | Database failover | Có | Chuyển primary, đồng bộ dữ liệu, RTO/RPO |

Sau khi xác minh từng fault, chọn tổ hợp dựa trên quan hệ phụ thuộc:

| Tổ hợp | Giả thuyết tương tác | Câu hỏi cần trả lời |
|---|---|---|
| F1 + F2 | Retry khi phụ thuộc chậm có thể khuếch đại tải | Pool có bị cạn? Circuit breaker có mở đúng lúc? |
| F2 + F3 | Tải cao làm backlog tăng khi broker ngừng tiêu thụ | Backpressure có giới hạn producer? Backlog có xả được? |
| F1 + F4 | Phụ thuộc chậm trong lúc database chuyển primary có thể kéo dài giao dịch | Request đang chạy được xác định trạng thái thế nào? |
| F3 + F4 | Broker backlog tồn tại trong lúc database failover | Outbox có bền vững? Consumer có xử lý trùng an toàn? |

Ma trận không phải danh sách cần chạy toàn bộ. Hãy ưu tiên tổ hợp có tác động nghiệp vụ lớn, xác suất xảy ra hợp lý hoặc rủi ro tương tác chưa được kiểm chứng. Thực hiện từng tổ hợp riêng, giữ lại baseline và điều kiện môi trường tương đương để so sánh.

## 11. Quy trình điều tra khi tổ hợp không đạt

Nếu thử nghiệm nhiều fault thất bại, đừng vội kết luận toàn hệ thống không đáng tin cậy. Hãy phân tích theo hướng:

1. So sánh kết quả tổ hợp với baseline và từng fault đơn lẻ.
2. Xác định tín hiệu đầu tiên lệch khỏi hành vi mong đợi.
3. Dùng trace và correlation ID để tìm đường đi của request hoặc giao dịch bị ảnh hưởng.
4. Kiểm tra tài nguyên dùng chung như connection pool, thread pool, network, queue và database.
5. Xác định fault nào kích hoạt lỗi ban đầu, fault nào làm tăng phạm vi hoặc kéo dài thời gian phục hồi.
6. Tắt hoặc giảm từng fault theo thứ tự để kiểm tra giả thuyết tương tác.
7. Chạy lại fault đơn lẻ nếu phát hiện hành vi mới hoặc cấu hình thay đổi.

Ví dụ, F1 + F2 làm checkout suy giảm. Nếu trace cho thấy retry tăng trước khi thread pool bão hòa, retry policy có thể là yếu tố khuếch đại. Nếu thread pool đã bão hòa trước khi timeout phụ thuộc xuất hiện, giới hạn concurrency có thể là nguyên nhân chính. Dữ liệu theo thời gian giúp phân biệt hai giả thuyết.

Một tổ hợp có thể phát hiện một fault mới do tương tác, chẳng hạn hàng đợi retry tăng vô hạn chỉ khi broker chậm và producer vẫn phát tải. Khi đó cần tách kịch bản mới, mô tả điều kiện tái hiện và kiểm tra riêng cơ chế xử lý hàng đợi trước khi tiếp tục mở rộng ma trận.

## 12. Điều kiện an toàn và kiểm soát blast radius

Mô hình hóa lỗi phải đi cùng kế hoạch kiểm soát tác động. Trước khi tạo fault, hãy xác định:

- Môi trường và tài nguyên được phép tác động.
- Phạm vi request, tenant, node hoặc vùng được chọn.
- Người giám sát và kênh liên lạc trong lúc thử nghiệm.
- Ngưỡng dừng, ví dụ tỷ lệ lỗi vượt giới hạn, dữ liệu có nguy cơ mất hoặc tác động lan sang người dùng ngoài phạm vi.
- Cách loại bỏ fault và xác minh cấu hình đã trở lại trạng thái ban đầu.
- Cách khôi phục dữ liệu và đối soát nếu kịch bản gây ra trạng thái không xác định.

Một số nguyên tắc:

- Bắt đầu với phạm vi nhỏ nhất có thể chứng minh giả thuyết.
- Dùng traffic, tenant và dữ liệu thử có thể nhận diện.
- Giới hạn thời lượng và cường độ fault.
- Không dùng bí mật hoặc dữ liệu cá nhân thật trong log thử nghiệm.
- Không mở rộng phạm vi khi tín hiệu quan sát hoặc phương án dừng chưa đáng tin cậy.
- Sau mỗi lần thử, xác nhận không còn rule fault injection, proxy, giới hạn tài nguyên hoặc cấu hình tạm thời nào bị bỏ sót.

Điều kiện dừng phải được xác định trước. Nếu thử nghiệm vượt ngưỡng, ưu tiên loại bỏ fault và khôi phục dịch vụ; việc điều tra chi tiết có thể tiếp tục sau khi hệ thống an toàn.

## 13. Ghi bằng chứng cho từng mô hình lỗi

Một hồ sơ fault cần đủ thông tin để người khác có thể hiểu và tái hiện:

| Thành phần hồ sơ | Nội dung cần lưu |
|---|---|
| Mã và tên fault | Ví dụ F1 - độ trễ dịch vụ tồn kho |
| Giả thuyết | Hành vi nào cần được xác minh |
| Sơ đồ phụ thuộc | Thành phần và luồng bị tác động |
| Điều kiện nền | Phiên bản, cấu hình, tải và dữ liệu ban đầu |
| Cách tạo fault | Công cụ, cường độ, phạm vi và thời lượng |
| Điều kiện dừng | Ngưỡng và người chịu trách nhiệm |
| Timeline | Bắt đầu, phát hiện, phản ứng, kết thúc fault, phục hồi |
| Kết quả | SLI, lỗi, latency, tài nguyên và trạng thái nghiệp vụ |
| Đối soát | Bản ghi thiếu/trùng, bất biến và trạng thái chưa xác định |
| Kết luận | Đạt, không đạt hoặc chưa đủ bằng chứng; hành động tiếp theo |

Nên lưu cấu hình và phiên bản của kịch bản cùng với biểu đồ metrics, trace, log có correlation ID và kết quả đối soát. Không chỉ lưu ảnh dashboard vì ảnh không cho biết đầy đủ truy vấn, khoảng thời gian, bộ lọc và phiên bản định nghĩa SLI.

Nếu thử nghiệm chỉ xác minh được một phần giả thuyết, hãy ghi rõ phần chưa đo được. Ví dụ, có thể xác nhận checkout timeout đúng nhưng chưa xác nhận được dữ liệu thanh toán cuối cùng vì môi trường mô phỏng không cung cấp trạng thái đối soát. Khi đó không nên kết luận toàn bộ kịch bản đã đạt.

## 14. Ví dụ hoàn chỉnh: mô hình fault ở dịch vụ thanh toán

**Bối cảnh:** Checkout gọi cổng thanh toán đồng bộ. Cổng thanh toán có thể xử lý giao dịch nhưng phản hồi về client bị chậm hoặc bị mất. Rủi ro lớn nhất là checkout gửi lại yêu cầu và tạo khoản thu trùng.

**Mô hình fault đơn lẻ:**

- Thành phần: kết nối từ Checkout đến cổng thanh toán thử nghiệm.
- Fault: phản hồi bị trì hoãn vượt timeout của Checkout.
- Phạm vi: chỉ giao dịch thử có mã nhận diện.
- Thời lượng: theo khoảng thử nghiệm đã phê duyệt.
- Cơ chế cần xác minh: timeout, idempotency key, truy vấn trạng thái và đối soát.

**Giả thuyết:** Khi phản hồi thanh toán đến muộn sau timeout, Checkout không đánh dấu giao dịch là thất bại chắc chắn và không tạo khoản thu mới. Hệ thống giữ trạng thái chờ xác minh, tra cứu bằng mã giao dịch hoặc idempotency key, rồi cập nhật trạng thái cuối cùng mà không tạo side effect trùng.

**Dữ liệu cần ghi:**

1. Mã giao dịch logic và idempotency key.
2. Thời điểm Checkout gửi request, nhà cung cấp nhận request, xử lý thanh toán và trả phản hồi.
3. Thời điểm Checkout timeout và thời điểm trạng thái được xác minh.
4. Số lần attempt và số lần tạo side effect tại nhà cung cấp.
5. Trạng thái đơn hàng, trạng thái thanh toán và kết quả đối soát.

**Tiêu chí đánh giá:**

- Không có khoản thu trùng cho cùng giao dịch logic.
- Trạng thái chưa xác định được biểu diễn rõ và có thể truy vết.
- Checkout không thông báo thành công trước khi có bằng chứng cần thiết theo hợp đồng.
- Sau khi phụ thuộc hoạt động bình thường, giao dịch được đối soát và luồng mới hoàn tất theo SLI mục tiêu.

Khi kịch bản đơn lẻ này đã được xác minh, có thể kết hợp với một fault khác như tải checkout tăng cao để kiểm tra liệu retry và tra cứu trạng thái có làm cạn connection pool hay không. Khi đó, giả thuyết mới cần tập trung vào tương tác giữa độ trễ phụ thuộc và áp lực tài nguyên.

## 15. Checklist trước khi mở rộng sang nhiều fault

- [ ] Đã vẽ luồng nghiệp vụ và sơ đồ phụ thuộc liên quan.
- [ ] Fault được mô tả bằng hành vi quan sát được, phạm vi, thời lượng và tần suất.
- [ ] Đã nêu rõ fault, error và failure trong kịch bản.
- [ ] Giả thuyết xác định phản ứng, bất biến dữ liệu và tiêu chí phục hồi.
- [ ] Baseline, metrics, logs, traces và mã tương quan đã sẵn sàng.
- [ ] Mỗi fault đã được chạy riêng trong phạm vi kiểm soát.
- [ ] Đã kiểm tra phát hiện, cô lập tác động, trải nghiệm người dùng và tính toàn vẹn dữ liệu.
- [ ] Đã xác minh cách loại bỏ fault và đưa hệ thống về trạng thái ổn định.
- [ ] Có bằng chứng và kết luận riêng cho từng fault đơn lẻ.
- [ ] Tổ hợp nhiều fault có giả thuyết tương tác cụ thể và lý do ưu tiên.
- [ ] Có ngưỡng dừng, người giám sát và phương án phục hồi cho tổ hợp.

Mô hình hóa từng sự cố đơn lẻ giúp nhóm hiểu rõ quan hệ giữa nguyên nhân, cơ chế bảo vệ và tác động nghiệp vụ. Khi các kịch bản riêng đã có kết quả và bằng chứng, việc kết hợp fault mới có thể kiểm tra những tương tác thực sự có ý nghĩa. Cách làm theo từng bước giúp khoanh vùng nguyên nhân, kiểm soát blast radius và tạo cơ sở đáng tin cậy để đánh giá độ tin cậy của toàn bộ luồng nghiệp vụ.
