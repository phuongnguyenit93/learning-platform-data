# Kiểm thử lỗi, diễn tập phục hồi và xác nhận các giả định vận hành

Trong module `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS`, người học kết nối hệ điều hành, mạng, lưu trữ và hệ phân tán để giải thích cách hệ thống tiếp tục cung cấp dịch vụ khi một thành phần gặp sự cố. Bài này thuộc chương **Chịu lỗi**, tập trung vào cách kiểm tra những cơ chế đó trong điều kiện có kiểm soát: chủ động tạo lỗi, quan sát phản ứng của hệ thống, diễn tập phục hồi và xác nhận các giả định mà thiết kế đang dựa vào.

Một kiến trúc có bản sao dự phòng, backup, timeout hay cơ chế failover chưa chắc đã chịu lỗi tốt. Bản sao có thể cùng nằm trong một miền lỗi; backup có thể không khôi phục được; timeout có thể khiến request bị gửi lại nhiều lần; failover có thể làm hai node cùng nghĩ mình là node chính. Chỉ khi kiểm thử cả lúc xảy ra lỗi và lúc phục hồi, nhóm vận hành mới biết các cơ chế có hoạt động như dự kiến hay không.

## 1. Từ lỗi thành phần đến sự cố dịch vụ

Ba khái niệm thường được dùng khi phân tích độ tin cậy:

- **Fault (lỗi/nguyên nhân lỗi):** nguyên nhân có thể làm hệ thống hoạt động sai, chẳng hạn ổ đĩa hỏng, tiến trình bị dừng, gói mạng bị mất hoặc cấu hình sai.
- **Error (trạng thái sai):** trạng thái bên trong hệ thống lệch khỏi trạng thái đúng, ví dụ dữ liệu trong bộ nhớ không còn nhất quán hoặc một replica bị tụt lại.
- **Failure (sự cố/biểu hiện thất bại):** dịch vụ không đáp ứng hành vi đã cam kết, chẳng hạn request timeout, dữ liệu không thể đọc hoặc kết quả sai được trả về.

Một fault không phải lúc nào cũng dẫn đến failure. Nếu một ổ đĩa trong RAID hỏng nhưng hệ thống vẫn đọc/ghi được từ các ổ còn lại, fault đã xảy ra nhưng dịch vụ có thể tiếp tục. Ngược lại, một lỗi nhỏ ở cấu hình DNS hoặc chứng chỉ có thể khiến nhiều thành phần khỏe mạnh không kết nối được với nhau và tạo ra failure diện rộng.

**Khả năng chịu lỗi (fault tolerance)** là khả năng tiếp tục cung cấp dịch vụ ở mức chấp nhận được khi một số lỗi xảy ra. **Khả năng phục hồi (recoverability)** là khả năng đưa hệ thống và dữ liệu về trạng thái hoạt động đúng sau sự cố. Kiểm thử cần xác minh cả hai: hệ thống suy giảm ra sao trong lúc lỗi tồn tại và có trở lại trạng thái đúng sau khi lỗi được loại bỏ hay không.

## 2. Xác định giả định cần kiểm chứng

Thiết kế hệ thống luôn dựa trên một số giả định. Ví dụ: một node có thể hỏng độc lập với node khác; mạng giữa hai vùng có thể bị gián đoạn; timeout đủ ngắn để phát hiện node không phản hồi; retry không tạo thêm giao dịch; backup có thể khôi phục trong thời gian mục tiêu.

Trước khi tạo lỗi, hãy chuyển mỗi giả định quan trọng thành một phát biểu có thể quan sát và kiểm tra:

| Giả định | Cách kiểm chứng |
|---|---|
| Một tiến trình có thể dừng mà dịch vụ vẫn hoạt động | Dừng một instance; kiểm tra lưu lượng được chuyển sang instance còn lại và request thành công |
| Replica có thể tiếp quản khi node chính mất kết nối | Cô lập node chính; quan sát điều kiện bầu chọn, thời gian failover và quyền ghi |
| Retry không tạo giao dịch trùng | Làm mất phản hồi sau khi server đã commit; cho client retry và kiểm tra chỉ có một kết quả nghiệp vụ |
| Backup đủ để khôi phục | Khôi phục vào môi trường cô lập; kiểm tra dữ liệu, ứng dụng và thời gian hoàn tất |
| Cảnh báo phát hiện sự cố kịp thời | Tạo lỗi đã định; đo thời gian từ lúc lỗi bắt đầu đến lúc cảnh báo được gửi và người trực nhận được |
| Hệ thống phụ thuộc có thể chậm hoặc ngừng | Tạo độ trễ hoặc ngắt kết nối tới dependency; xác minh timeout, giới hạn retry và phản hồi suy giảm |

Giả định cần nêu rõ điều kiện áp dụng. “Có replica” chưa đủ; cần biết replica ở máy, rack, vùng hay tài khoản quản trị khác nhau. “Có backup hằng ngày” chưa đủ; cần biết dữ liệu nào được sao lưu, bản backup có nhất quán hay không và ai đã thử khôi phục lần gần nhất.

## 3. Các loại lỗi nên kiểm thử

Không nên chỉ kiểm tra trường hợp một tiến trình bị kill. Hệ thống thực tế có thể gặp lỗi phần cứng, lỗi phần mềm, lỗi mạng, quá tải, dữ liệu sai và lỗi thao tác của con người.

| Nhóm lỗi | Ví dụ tạo lỗi | Hành vi cần xác minh |
|---|---|---|
| Tiến trình và node | Dừng tiến trình, reboot một máy, làm một container thoát | Supervisor khởi động lại; traffic được phân phối lại; không mất trạng thái đã commit |
| Mạng | Mất gói, tăng latency, reset kết nối, partition giữa các node | Timeout có giới hạn; hệ thống không chờ vô hạn; cơ chế quorum/failover hoạt động đúng |
| Tài nguyên | CPU bão hòa, hết bộ nhớ, hết file descriptor, disk gần đầy | Backpressure, giới hạn tài nguyên, cảnh báo và xử lý lỗi có kiểm soát |
| Lưu trữ | Volume tạm thời không truy cập được, lỗi đọc/ghi, dung lượng cạn | Không xác nhận ghi thành công sai; dữ liệu phục hồi được; lỗi được quan sát |
| Dependency | Database, cache, DNS, dịch vụ xác thực hoặc API bên ngoài không phản hồi | Timeout, circuit breaker, fallback và retry budget hoạt động đúng |
| Dữ liệu và thông điệp | Message trùng, đến sai thứ tự, bị lỗi định dạng hoặc xử lý dở | Validate dữ liệu, idempotency, dead-letter handling và khả năng replay |
| Cấu hình và chứng thư | Cấu hình sai, secret hết hạn, certificate không hợp lệ | Kiểm tra cấu hình trước triển khai; rollback; cảnh báo trước khi hết hạn |
| Vận hành | Triển khai phiên bản lỗi, thao tác nhầm, xóa nhầm dữ liệu | Quy trình phê duyệt, rollback, khôi phục và phân quyền có hiệu lực |

Phạm vi lỗi nên phản ánh các miền lỗi (failure domains) thực tế: tiến trình, máy, rack, vùng sẵn sàng, vùng địa lý, mạng, tài khoản cloud hoặc nhà cung cấp. Hai replica đặt ở hai máy khác nhau nhưng cùng một rack điện hoặc cùng một vùng có thể cùng hỏng bởi một sự cố chung.

## 4. Thiết kế một thử nghiệm lỗi có kiểm soát

Một thử nghiệm tốt bắt đầu từ giả thuyết và điều kiện thành công, không bắt đầu bằng việc chạy một công cụ gây lỗi ngẫu nhiên.

### 4.1. Quy trình thực hiện

1. **Chọn giả thuyết:** mô tả lỗi sẽ tạo ra và hành vi mong đợi. Ví dụ: “Khi một instance API dừng đột ngột, các request mới vẫn thành công qua instance còn lại trong vòng 30 giây; không có giao dịch đã xác nhận nào bị mất.”
2. **Xác định phạm vi:** chọn môi trường, dịch vụ, node, tỷ lệ lưu lượng và khoảng thời gian. Chỉ định rõ thành phần nào có thể bị ảnh hưởng.
3. **Ghi nhận trạng thái nền:** đo tỷ lệ thành công, latency, throughput, độ sâu hàng đợi, lỗi và trạng thái replica trước khi tiêm lỗi.
4. **Đặt điều kiện dừng:** xác định ngưỡng lỗi, latency hoặc mất khả năng phục vụ khiến thử nghiệm phải dừng ngay.
5. **Tạo một lỗi có chủ đích:** chỉ thay đổi một biến chính trong mỗi lần thử để dễ xác định nguyên nhân.
6. **Quan sát phản ứng:** kiểm tra metric, log, trace, cảnh báo, trạng thái dữ liệu và hành vi phía client.
7. **Khôi phục môi trường:** loại bỏ fault, xác nhận node hoặc dependency trở lại khỏe mạnh và dữ liệu đồng bộ.
8. **Đối chiếu giả thuyết:** ghi lại điều đạt, điều không đạt, thời gian phát hiện, thời gian phục hồi và tác động đến người dùng.
9. **Theo dõi hành động sửa chữa:** gắn người phụ trách và hạn hoàn thành cho các thay đổi cần thiết, rồi chạy lại thử nghiệm liên quan.

### 4.2. Chọn mức độ thử nghiệm

Có thể bắt đầu từ thử nghiệm nhỏ và tăng dần mức độ:

- **Kiểm thử thành phần:** mô phỏng lỗi trong một hàm, module hoặc adapter bằng mock, fake dependency hay fault injection trong test.
- **Kiểm thử tích hợp:** dừng một dịch vụ phụ thuộc, làm chậm database hoặc ngắt kết nối giữa hai thành phần trong môi trường thử nghiệm.
- **Diễn tập hệ thống:** khôi phục backup, chuyển vùng, failover database hoặc phục hồi sau mất node theo runbook thực tế.
- **Chaos engineering:** thực hiện thử nghiệm lỗi có giả thuyết trên hệ thống đang chạy để tìm ra hành vi bất ngờ. Chaos engineering đòi hỏi phạm vi, quyền kiểm soát, quan sát và khả năng dừng thử nghiệm rõ ràng; không đồng nghĩa với việc tạo lỗi tùy tiện.

Chỉ tăng mức độ khi nhóm đã hiểu tác động ở mức trước. Thử nghiệm trên production cần có phạm vi giới hạn, người chịu trách nhiệm, theo dõi trực tiếp và cơ chế dừng/rollback đã được kiểm chứng. Không đưa một fault có khả năng làm mất dữ liệu không thể phục hồi vào môi trường thật chỉ để chứng minh hệ thống có backup.

### 4.3. Một mẫu mô tả thử nghiệm

```text
Tên: API tiếp tục phục vụ khi một instance bị dừng
Giả thuyết: Load balancer loại instance lỗi và request tiếp tục thành công.
Phạm vi: Một instance trong môi trường staging; 10% tải thử nghiệm.
Fault: Dừng tiến trình API trên instance đã chọn.
Chỉ số: Tỷ lệ 2xx/5xx, p95 latency, số instance healthy, request retry.
Điều kiện đạt: Tỷ lệ thành công trở lại ngưỡng mục tiêu trong 30 giây;
              không mất giao dịch đã commit.
Điều kiện dừng: Tỷ lệ lỗi vượt ngưỡng đã thống nhất hoặc ảnh hưởng ngoài phạm vi.
Phục hồi: Khởi động lại instance, kiểm tra health và đồng bộ trạng thái.
Kết quả: Ghi số liệu, sai lệch, nguyên nhân và hành động tiếp theo.
```

Các ngưỡng trong ví dụ là giá trị minh họa. Mỗi hệ thống phải chọn ngưỡng dựa trên SLO, mức tải và khả năng phục vụ thực tế.

## 5. Diễn tập phục hồi theo kịch bản

Diễn tập phục hồi (recovery drill) kiểm tra khả năng thực hiện một quy trình khôi phục trong điều kiện gần với sự cố thật. Một runbook chỉ có giá trị khi người trực có thể làm theo, có quyền truy cập cần thiết và đạt kết quả trong thời gian mục tiêu.

### 5.1. Phục hồi một tiến trình hoặc node

Kịch bản: một tiến trình bị crash hoặc máy chủ không còn phản hồi.

- Xác minh hệ thống phát hiện lỗi qua health check, heartbeat hoặc timeout.
- Kiểm tra load balancer ngừng gửi request đến node lỗi.
- Xác minh supervisor hoặc orchestration khởi động lại tiến trình theo chính sách.
- Kiểm tra trạng thái cục bộ, file tạm, lock và tác vụ đang chạy dở.
- Xác minh node trở lại chỉ sau khi health check thực sự đạt, không chỉ vì process đã tồn tại.

### 5.2. Failover và phục hồi một vùng

Kịch bản: một node chính hoặc một vùng không còn truy cập được.

- Xác định điều kiện bầu chọn hoặc chuyển vai trò.
- Xác minh chỉ một node được quyền ghi nếu hệ thống yêu cầu single-writer.
- Đo thời gian phát hiện, bầu chọn, chuyển traffic và phục hồi replication.
- Kiểm tra node cũ khi quay lại không ghi dữ liệu lỗi thời vào hệ thống.
- Kiểm tra các dependency như DNS, secret, chứng thư, network route và quyền truy cập cũng sẵn sàng ở vùng dự phòng.

Failover chỉ thành công khi dịch vụ thực sự hoạt động và dữ liệu nhất quán theo cam kết. Một dashboard báo replica “healthy” không đủ nếu replica chưa có dữ liệu mới nhất hoặc không thể trở thành primary.

### 5.3. Khôi phục backup

Kịch bản: dữ liệu bị xóa, hỏng hoặc không thể truy cập và cần khôi phục từ backup.

1. Chọn một bản backup và xác định thời điểm dữ liệu của nó.
2. Khôi phục vào môi trường cô lập hoặc tài nguyên đích được chỉ định.
3. Khôi phục các log giao dịch hoặc incremental backup nếu quy trình yêu cầu.
4. Kiểm tra checksum, số lượng bản ghi, quan hệ tham chiếu và các invariant nghiệp vụ.
5. Khởi động ứng dụng trên dữ liệu đã khôi phục và chạy kiểm tra đọc/ghi đại diện.
6. Ghi thời gian khôi phục, điểm dữ liệu mới nhất có thể phục hồi và các bước thủ công đã cần đến.

Backup chỉ được xem là đáng tin khi có thể khôi phục và dữ liệu sau khôi phục vượt qua kiểm tra. Một file backup tồn tại hoặc một job báo thành công chưa chứng minh quy trình phục hồi hoạt động.

### 5.4. Khôi phục sau lỗi dependency

Kịch bản: database hoặc API bên ngoài ngừng phản hồi rồi hoạt động trở lại.

- Xác minh request đang chờ bị giới hạn bởi timeout và deadline.
- Kiểm tra circuit breaker mở khi lỗi vượt ngưỡng và chỉ cho phép probe khi dependency hồi phục.
- Kiểm tra retry có backoff, jitter và giới hạn tổng số lần thử.
- Xác minh hàng đợi không tích lũy vô hạn trong thời gian dependency ngừng.
- Sau khi dependency hồi phục, kiểm tra backlog được xử lý với tốc độ có kiểm soát và không tạo bão retry.

## 6. Xác nhận RTO và RPO

Hai mục tiêu thường dùng trong kế hoạch liên tục kinh doanh và phục hồi sau thảm họa là:

- **RTO (Recovery Time Objective):** khoảng thời gian gián đoạn tối đa mà tổ chức chấp nhận trước khi dịch vụ phải được phục hồi đến mức đã xác định.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu giữa thời điểm sự cố và điểm dữ liệu nhất quán mới nhất có thể phục hồi.

Ví dụ, RTO là 2 giờ và RPO là 15 phút. Sau một sự cố, dịch vụ phải trở lại mức hoạt động chấp nhận được trong tối đa 2 giờ; dữ liệu được phục hồi có thể thiếu tối đa 15 phút thay đổi gần thời điểm sự cố, theo định nghĩa và phạm vi dữ liệu đã thống nhất.

RTO và RPO là mục tiêu cần đo bằng diễn tập, không phải chỉ số tự động được bảo đảm bởi việc mua thêm replica hoặc bật backup. Hãy đo các khoảng thời gian thực tế:

| Mốc | Ý nghĩa |
|---|---|
| Sự cố bắt đầu | Thời điểm dịch vụ hoặc dữ liệu bắt đầu không đáp ứng cam kết |
| Phát hiện | Monitoring hoặc người dùng nhận ra sự cố |
| Bắt đầu xử lý | Người trực nhận cảnh báo và thực hiện runbook |
| Dịch vụ phục hồi | Request đại diện hoạt động lại trong ngưỡng mục tiêu |
| Dữ liệu xác nhận | Kiểm tra dữ liệu hoàn tất và hệ thống có thể tiếp tục giao dịch an toàn |

Không nên dừng đồng hồ RTO ngay khi process khởi động hoặc node được đánh dấu healthy. Dịch vụ cần phục vụ được luồng công việc quan trọng. Tương tự, RPO cần dựa trên điểm dữ liệu nhất quán đã khôi phục, không chỉ thời điểm file backup được tạo.

## 7. Kiểm tra tính đúng đắn của dữ liệu khi phục hồi

Một dịch vụ có thể hoạt động trở lại nhưng dữ liệu vẫn sai. Vì vậy, diễn tập cần kiểm tra các invariant nghiệp vụ và cách xử lý thao tác dở dang.

### 7.1. Retry và idempotency

Giả sử client gửi yêu cầu tạo đơn hàng. Server ghi đơn thành công nhưng phản hồi bị mất trên mạng. Client không biết kết quả và gửi lại. Nếu server xử lý yêu cầu lần hai như giao dịch mới, có thể tạo hai đơn hàng.

Một cách giảm rủi ro là dùng request ID hoặc idempotency key. Server lưu khóa cùng kết quả đã xử lý; khi nhận lại cùng khóa, server trả kết quả cũ thay vì thực hiện giao dịch lần nữa. Kiểm thử cần mô phỏng lỗi xảy ra sau commit nhưng trước khi client nhận response.

### 7.2. Replay và xử lý thông điệp trùng

Sau khi khôi phục consumer hoặc message broker, một số message có thể được gửi lại. Consumer cần xác định cách xử lý duplicate, message đến sai thứ tự và message poison. Có thể dùng deduplication key, sequence number, transactional outbox/inbox hoặc thao tác idempotent tùy kiến trúc.

Diễn tập nên xác minh:

- Message đã commit có bị xử lý trùng gây tác dụng phụ không?
- Message chưa commit có được phát lại không?
- Message lỗi có bị giữ mãi trong queue và chặn các message khác không?
- Khi replay, hệ thống có bảo toàn thứ tự cần thiết và không làm vượt năng lực dependency không?

### 7.3. Split brain và quyền ghi

Trong hệ thống có primary/replica, network partition có thể khiến hai node cùng nghĩ node kia đã hỏng. Nếu cả hai cùng nhận ghi, hệ thống có thể tạo hai lịch sử dữ liệu khác nhau. Cơ chế quorum, lease hoặc fencing token có thể giúp bảo đảm chỉ node có quyền hợp lệ mới được ghi.

Khi diễn tập partition, cần kiểm tra node mất kết nối có thực sự bị ngăn ghi hay không. Khi node cũ quay lại, dữ liệu của nó phải được đối chiếu, đồng bộ hoặc loại bỏ theo quy trình rõ ràng. Không nên chỉ kiểm tra rằng node dự phòng đã được nâng cấp thành primary.

## 8. Monitoring, log, trace và bằng chứng kiểm thử

Kiểm thử lỗi chỉ có giá trị khi nhóm có thể biết hệ thống đã làm gì. Cần kết hợp nhiều nguồn quan sát:

- **Metrics:** availability, error rate, latency p50/p95/p99, throughput, queue depth, CPU, memory, disk, network, replica lag và tỷ lệ retry.
- **Logs:** thời điểm fault bắt đầu, lỗi được phát hiện, hành động failover, kết quả từng bước runbook và lỗi trong quá trình phục hồi.
- **Distributed traces:** request đi qua những dịch vụ nào, chờ ở đâu, timeout ở dependency nào và có retry bao nhiêu lần.
- **Health checks:** phân biệt tiến trình còn sống (liveness) với khả năng nhận thêm công việc (readiness) và tình trạng dependency.
- **Audit trail:** ai thực hiện thay đổi, công cụ nào tạo fault, phạm vi nào bị tác động và ai xác nhận kết thúc thử nghiệm.

Một số chỉ số nên đo trực tiếp trong mỗi thử nghiệm:

| Chỉ số | Cách diễn giải |
|---|---|
| Detection time | Thời gian từ lúc fault bắt đầu đến lúc hệ thống hoặc người trực phát hiện |
| Failover time | Thời gian chuyển sang instance/node/vùng thay thế và phục vụ lại request |
| Recovery time | Thời gian để dịch vụ và dữ liệu trở lại mức chấp nhận được |
| Data loss window | Khoảng dữ liệu không thể phục hồi so với thời điểm sự cố |
| Error budget consumed | Mức ảnh hưởng của thử nghiệm hoặc sự cố đến mục tiêu độ tin cậy |
| Retry amplification | Số request hoặc tác vụ phát sinh thêm do retry so với tải ban đầu |
| Queue drain time | Thời gian xử lý hết lượng công việc tồn sau khi dependency phục hồi |

Các con số phải được gắn với một định nghĩa thống nhất. Ví dụ, detection time có thể đo đến khi alert được tạo hoặc đến khi người trực xác nhận; hai cách đo không giống nhau. Ghi rõ định nghĩa giúp so sánh các lần diễn tập.

## 9. Runbook và cải tiến sau diễn tập

Runbook cần đủ cụ thể để một người trực chưa tham gia thiết kế vẫn có thể xử lý. Mỗi bước nên nêu điều kiện bắt đầu, lệnh hoặc thao tác cần thực hiện, kết quả mong đợi, cách xác minh và cách quay lui khi bước đó thất bại.

Sau mỗi lần diễn tập:

1. Ghi lại giả thuyết, phạm vi, fault, thời gian và phiên bản hệ thống.
2. So sánh kết quả với điều kiện đạt và RTO/RPO đã cam kết.
3. Xác định khoảng cách giữa hành vi thực tế và giả định thiết kế.
4. Phân biệt lỗi kỹ thuật, thiếu quan sát, thiếu quyền truy cập và bước runbook chưa rõ.
5. Tạo hành động cải tiến có người phụ trách và thời hạn.
6. Cập nhật tài liệu, dashboard, cảnh báo và runbook.
7. Chạy lại kịch bản sau khi sửa để xác nhận vấn đề đã được giải quyết.

Không nên xem diễn tập thành công chỉ vì không có sự cố trong lúc chạy. Nếu fault được tiêm nhưng không tạo ra điều kiện mà giả thuyết yêu cầu, thử nghiệm không đủ bằng chứng. Nếu người vận hành phải dựa vào kiến thức cá nhân chưa được ghi lại, quy trình vẫn có rủi ro khi người đó không có mặt.

## 10. Những điểm cần ghi nhớ

- Fault là nguyên nhân, error là trạng thái sai và failure là biểu hiện dịch vụ không đáp ứng cam kết. Một fault có thể được cơ chế chịu lỗi hấp thụ mà không tạo ra failure.
- Mỗi thử nghiệm nên bắt đầu từ giả thuyết có thể đo, phạm vi rõ, trạng thái nền, điều kiện dừng và quy trình phục hồi.
- Kiểm thử cần bao phủ lỗi tiến trình, node, mạng, tài nguyên, lưu trữ, dependency, dữ liệu, cấu hình và thao tác vận hành.
- Diễn tập phục hồi phải kiểm tra cả dịch vụ và dữ liệu. Backup chỉ đáng tin khi khôi phục được và vượt qua kiểm tra toàn vẹn.
- RTO đo thời gian phục hồi dịch vụ; RPO mô tả mức mất dữ liệu có thể chấp nhận. Cả hai phải được xác nhận bằng kết quả thực tế.
- Retry, replay và failover có thể tạo duplicate hoặc split brain; cần kiểm tra idempotency, quyền ghi và quy trình đồng bộ.
- Metrics, logs, traces, health checks và audit trail cung cấp bằng chứng để đánh giá phản ứng của hệ thống.
- Mỗi diễn tập cần tạo ra cải tiến cụ thể và được chạy lại sau khi sửa.

Một hệ thống chịu lỗi tốt không chỉ có cơ chế dự phòng trên sơ đồ kiến trúc. Nhóm vận hành cần chứng minh bằng thử nghiệm rằng lỗi được phát hiện, tác động được giới hạn, dữ liệu được bảo vệ và dịch vụ được phục hồi trong thời gian đã cam kết.
