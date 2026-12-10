# Định nghĩa điều kiện dừng, dọn lỗi và đưa môi trường về trạng thái ban đầu

## Mục tiêu

Một thí nghiệm kiểm thử độ tin cậy không kết thúc khi công cụ tạo lỗi báo đã hoàn thành. Fault injection có thể để lại cấu hình bị thay đổi, instance bị dừng, rule mạng còn hiệu lực, message tồn đọng, dữ liệu thử chưa được đối soát hoặc tài nguyên bị chiếm dụng. Nếu môi trường không được khôi phục có kiểm soát, lần chạy tiếp theo có thể cho kết quả sai; nghiêm trọng hơn, lỗi thử nghiệm có thể tiếp tục ảnh hưởng tới người dùng hoặc các nhóm khác.

Vì vậy, trước khi bắt đầu một thí nghiệm, nhóm phải định nghĩa ba việc:

- **Điều kiện dừng:** khi nào thí nghiệm kết thúc bình thường, khi nào phải hủy sớm và tín hiệu nào bắt buộc kích hoạt dừng khẩn cấp.
- **Dọn lỗi (fault cleanup):** cách loại bỏ fault, khôi phục cấu hình và xác nhận các thành phần bị tác động đã trở lại trạng thái an toàn.
- **Khôi phục môi trường:** cách đưa dữ liệu, hạ tầng, hàng đợi, kết nối, quyền truy cập và trạng thái vận hành về baseline đã định nghĩa.

Bài học này thuộc chương **Thiết kế thí nghiệm** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung liên hệ các bước này với SLI/SLO, fault injection, failover, kiểm thử chạy dài hạn và xác minh phục hồi theo RTO/RPO. Mục tiêu là giúp một thí nghiệm có thể dừng an toàn, kết thúc có bằng chứng và không để lại tác động không kiểm soát.

## 1. Phân biệt kết thúc, dừng sớm và dừng khẩn cấp

Không phải mọi lần kết thúc đều có cùng ý nghĩa. Kế hoạch cần phân biệt ít nhất ba trạng thái.

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Kết thúc bình thường (completed) | Đã đạt thời lượng hoặc số mẫu theo kế hoạch và có đủ dữ liệu để đánh giá | Chạy đủ 60 phút, thu đủ metric và hoàn thành các bước phục hồi |
| Dừng sớm (aborted) | Thí nghiệm được chủ động kết thúc vì điều kiện thử không còn hợp lệ hoặc ngưỡng an toàn bị chạm | Tải generator sai cấu hình, telemetry mất dữ liệu, lỗi vượt ngưỡng cho phép |
| Dừng khẩn cấp (emergency stop) | Cần ngăn tác động đang diễn ra ngay lập tức để bảo vệ người dùng, dữ liệu hoặc hạ tầng | Fault lan ra ngoài phạm vi, dữ liệu thật có nguy cơ bị phá hủy, hệ thống sản xuất bị ảnh hưởng |

Một lần dừng sớm không nhất thiết là thất bại về kỹ thuật. Nếu điều kiện dừng được định nghĩa trước và được kích hoạt đúng, việc hủy thí nghiệm là kết quả đúng của cơ chế bảo vệ. Tuy nhiên, kết quả thử nghiệm có thể chưa đủ để kết luận về giả thuyết ban đầu.

Không nên dùng một trạng thái chung như “stopped” cho mọi trường hợp. Báo cáo cần cho biết lý do, thời điểm, người hoặc cơ chế kích hoạt, dữ liệu đã thu được và tình trạng môi trường sau dừng.

## 2. Xác định điều kiện dừng trước khi chạy

Điều kiện dừng (stop condition) phải được thống nhất trước khi kích hoạt tải hoặc fault. Không nên chờ đến khi hệ thống đã bị ảnh hưởng nghiêm trọng mới quyết định giới hạn nào là không thể chấp nhận.

Mỗi điều kiện nên có:

1. **Tín hiệu:** metric, log, alert, trạng thái dữ liệu hoặc sự kiện nào được theo dõi.
2. **Ngưỡng:** giá trị hoặc quy tắc kích hoạt.
3. **Thời gian:** cần vượt ngưỡng trong bao lâu, hoặc có trường hợp phải dừng ngay.
4. **Phạm vi:** áp dụng cho một thành phần, một tenant, một vùng hay toàn bộ thí nghiệm.
5. **Hành động:** dừng tạo tải, gỡ fault, hủy tác vụ, cô lập thành phần hay chuyển sang quy trình khôi phục.
6. **Người/cơ chế chịu trách nhiệm:** ai được quyền dừng và tín hiệu nào tự động kích hoạt dừng.
7. **Bằng chứng:** cách ghi lại lý do và thời điểm dừng.

### Nhóm điều kiện dừng thường gặp

| Nhóm | Ví dụ tín hiệu | Hành động |
|---|---|---|
| Ảnh hưởng người dùng | Tỷ lệ lỗi hoặc latency vượt giới hạn an toàn | Ngừng fault hoặc tải thử, ưu tiên khôi phục dịch vụ |
| Phạm vi tác động | Fault ảnh hưởng nhầm tenant, vùng hoặc thành phần ngoài phạm vi | Dừng ngay và gỡ fault |
| Dữ liệu | Phát hiện mất, ghi trùng hoặc sai lệch dữ liệu vượt giới hạn | Dừng thao tác ghi thử, bảo toàn bằng chứng và bắt đầu đối soát |
| Hạ tầng | CPU, bộ nhớ, disk, connection hoặc network chạm ngưỡng nguy hiểm | Giảm hoặc dừng tải, giải phóng tài nguyên theo kế hoạch |
| An toàn thử nghiệm | Kill switch không hoạt động, người giám sát mất liên lạc | Dừng thí nghiệm và đưa fault về trạng thái an toàn |
| Chất lượng phép đo | Load generator, metric pipeline hoặc đồng hồ đo bị lỗi | Dừng hoặc đánh dấu lần chạy không hợp lệ |
| Thời lượng | Hết thời gian thử hoặc hết cửa sổ được phép | Kết thúc theo quy trình và cleanup |

Ngưỡng cần dựa trên baseline, SLO, giới hạn vận hành và mức ảnh hưởng chấp nhận được. Ví dụ, một bài thử có thể dừng nếu error ratio vượt 5% trong hai cửa sổ một phút liên tiếp; nhưng nếu phát hiện ghi nhầm dữ liệu thật, không cần chờ đủ hai cửa sổ. Các giá trị chỉ là ví dụ và phải được phê duyệt cho môi trường cụ thể.

### Phân biệt ngưỡng cảnh báo và ngưỡng dừng

- **Ngưỡng cảnh báo:** cho biết cần quan sát kỹ hơn hoặc chuẩn bị giảm cường độ.
- **Ngưỡng giảm tải:** kích hoạt giảm concurrency, tốc độ request hoặc cường độ fault.
- **Ngưỡng dừng:** yêu cầu ngừng tạo tác động thử nghiệm.
- **Ngưỡng khẩn cấp:** yêu cầu thực hiện hành động bảo vệ ngay, kể cả khi chưa thu đủ bằng chứng.

Nếu mọi ngưỡng đều dùng chung một giá trị, nhóm có thể dừng quá muộn hoặc phản ứng quá nhạy. Nên đặt mức cảnh báo trước mức dừng, có hysteresis khi phù hợp và định nghĩa trường hợp ngoại lệ phải dừng ngay.

## 3. Xây dựng kill switch và cơ chế dừng có thể tin cậy

Kill switch là cơ chế cho phép ngừng một thí nghiệm hoặc một loại fault nhanh chóng. Nó phải được thiết kế, kiểm tra và giám sát giống một phần quan trọng của thí nghiệm.

Một kill switch hữu ích cần:

- Dễ xác định và sử dụng bởi người có trách nhiệm.
- Có quyền truy cập phù hợp, không phụ thuộc vào thành phần đang bị fault nếu có thể tránh.
- Ngừng phát sinh tác động mới, ví dụ không tạo thêm request hoặc không áp dụng fault lên instance mới.
- Gỡ hoặc vô hiệu hóa fault đang hoạt động.
- Ghi nhận ai kích hoạt, thời điểm và lý do.
- Có xác nhận trạng thái sau khi chạy.
- Có phương án thủ công dự phòng nếu cơ chế tự động không phản hồi.

Không nên thiết kế kill switch chỉ là một endpoint nằm trong chính service đang bị làm chậm hoặc dừng. Nếu service đó không phản hồi, cơ chế dừng cũng có thể không hoạt động. Với thí nghiệm hạ tầng, nên có đường điều khiển độc lập và người giám sát có quyền dừng từ control plane phù hợp.

### Dừng theo từng lớp

Có thể tách hành động dừng thành các lớp:

1. Ngừng cấp workload mới.
2. Ngừng mở rộng phạm vi fault.
3. Dừng hoặc hủy các tác vụ thử chưa bắt đầu.
4. Gỡ fault đang được áp dụng.
5. Chuyển traffic hoặc thành phần về chế độ phục vụ an toàn.
6. Đối soát các giao dịch đang xử lý.
7. Xác nhận SLI và trạng thái môi trường đã ổn định.

Thứ tự cụ thể phụ thuộc loại fault. Ví dụ, với một rule network đang chặn database, phải gỡ rule trước khi yêu cầu ứng dụng kiểm tra kết nối. Với một bài load test, có thể ngừng generator trước, sau đó chờ request đang xử lý hoàn tất hoặc timeout theo deadline.

### Kiểm thử kill switch trước thí nghiệm

Không được giả định kill switch sẽ hoạt động chỉ vì đã có tài liệu hướng dẫn. Trước khi thử nghiệm có tác động đáng kể, hãy xác minh trong môi trường an toàn:

- Người vận hành có thể kích hoạt.
- Hệ thống dừng tạo tác động mới.
- Fault được gỡ hoặc đưa về trạng thái an toàn.
- Hành động được ghi nhận.
- Người giám sát có thể xác nhận trạng thái sau dừng.
- Đường dự phòng hoạt động nếu cơ chế chính không phản hồi.

Nếu kill switch chưa được kiểm chứng, giới hạn thí nghiệm ở phạm vi có thể khôi phục bằng phương pháp đã được xác nhận hoặc chưa bắt đầu fault.

## 4. Xác định phạm vi dừng và giới hạn tác động

Một fault có thể được áp dụng lên một instance, một partition, một tenant, một zone hoặc toàn bộ hệ thống. Điều kiện dừng cần chỉ rõ phạm vi nào được phép bị ảnh hưởng và phạm vi nào phải được bảo vệ.

Ví dụ, một thí nghiệm chỉ nhắm đến 1 trong 5 instance ứng dụng. Nếu telemetry cho thấy 4 instance còn lại cũng bị ảnh hưởng hoặc fault lan tới database dùng chung, điều kiện dừng cần được kích hoạt.

Nên xác định:

- Danh sách tài nguyên được phép tác động.
- Nhãn hoặc định danh dùng để nhận diện tài nguyên thử.
- Số lượng tối đa instance, worker hoặc partition bị ảnh hưởng cùng lúc.
- Tenant, tài khoản và dữ liệu được phép sử dụng.
- Vùng, subnet và endpoint được phép thay đổi.
- Những tài nguyên dùng chung tuyệt đối không được tác động.
- Cách kiểm tra fault không vượt ra khỏi phạm vi.

Với môi trường dùng chung, nên sử dụng namespace, tenant hoặc resource group riêng khi kiến trúc cho phép. Định danh tài nguyên nên được xác định rõ trước khi chạy, tránh chọn theo pattern quá rộng hoặc theo một truy vấn có thể khớp nhầm tài nguyên.

### Blast radius

Blast radius là phạm vi tác động tối đa của một sự cố hoặc thí nghiệm. Cần ước lượng trước:

- Số người dùng hoặc tenant có thể bị ảnh hưởng.
- Số request/task có thể bị gián đoạn.
- Dữ liệu có thể bị thay đổi.
- Thành phần phụ thuộc có thể chịu tải bổ sung.
- Vùng hoặc hệ thống khác có thể bị liên đới.
- Thời gian tối đa để loại bỏ tác động.

Giới hạn blast radius có thể gồm giới hạn concurrency, tỷ lệ traffic, thời lượng fault, số instance, số partition và dung lượng dữ liệu thử. Một fault chỉ ảnh hưởng 1% traffic vẫn có thể gây hậu quả lớn nếu 1% đó là giao dịch tài chính trọng yếu; cần xét cả quy mô lẫn loại nghiệp vụ.

## 5. Lập kế hoạch cleanup cho từng loại fault

Cleanup không phải một thao tác chung cho mọi fault. Mỗi loại fault cần có bước gỡ, xác minh và xử lý phần trạng thái đã phát sinh.

| Loại fault | Hành động gỡ | Kiểm tra sau gỡ |
|---|---|---|
| Tăng độ trễ hoặc packet loss | Tắt rule hoặc proxy injection | Latency, retransmission và error ratio trở về dải bình thường |
| Chặn kết nối | Xóa rule chặn, khôi phục route hoặc policy | Kết nối mới và kết nối hiện có hoạt động theo thiết kế |
| Dừng instance/worker | Khởi động hoặc thay thế instance theo quy trình | Health, capacity, consumer và task đang chờ |
| Tăng tải | Dừng load generator và hủy lịch phát tải | Request mới ngừng tăng, request đang chạy được kết thúc an toàn |
| Làm chậm database/replica | Gỡ fault ở lớp thử nghiệm | Replication lag, query latency và connection pool được kiểm tra |
| Ngắt broker/consumer | Khôi phục kết nối hoặc consumer | Queue drain, redelivery, dead-letter và duplicate effect |
| Trả response lỗi | Tắt mock hoặc fault rule | Response bình thường, dữ liệu hợp lệ được xử lý |
| Thay đổi cấu hình | Khôi phục phiên bản cấu hình đã lưu | Diff cấu hình không còn thay đổi ngoài dự kiến |

Với mỗi fault, hãy lưu trạng thái trước khi áp dụng và cách khôi phục chính xác. Không dựa vào trí nhớ của người chạy để biết rule nào đã được thêm hoặc giá trị nào cần trả lại.

### Cleanup theo thứ tự ngược dependency

Khi một thí nghiệm tạo nhiều lớp tác động, cleanup thường cần đảo ngược thứ tự thiết lập để không để lại phụ thuộc dang dở.

Ví dụ:

1. Ngừng load generator để không tạo thêm công việc.
2. Ngừng mở rộng fault hoặc tạo thêm instance bị tác động.
3. Gỡ fault ở network hoặc dependency.
4. Khôi phục instance/worker và kết nối.
5. Cho phép backlog xử lý lại theo giới hạn.
6. Đối soát dữ liệu và trạng thái giao dịch.
7. Khôi phục cấu hình môi trường và xác minh baseline.

Thứ tự này chỉ là ví dụ. Nếu fault nằm ở control plane hoặc storage, cần quy trình riêng để bảo đảm thao tác cleanup không phụ thuộc vào thành phần đang lỗi. Mỗi kế hoạch cần có thứ tự rõ và điều kiện trước/sau của từng bước.

## 6. Làm cho cleanup có thể lặp lại và an toàn

Cleanup có thể bị gián đoạn giữa chừng: tool mất kết nối, người vận hành đóng phiên, tiến trình điều khiển bị dừng hoặc môi trường gặp lỗi khác. Vì vậy, các bước dọn nên được thiết kế để có thể chạy lại mà không gây tác dụng phụ mới.

### Idempotent cleanup

Một thao tác cleanup idempotent có thể được thực hiện nhiều lần mà trạng thái cuối vẫn giống nhau. Ví dụ:

- Xóa một fault rule nếu nó còn tồn tại; nếu đã xóa thì xác nhận không còn rule.
- Đưa một cấu hình về giá trị baseline đã lưu thay vì giảm/tăng tương đối thêm một lần nữa.
- Đảm bảo worker mong muốn đang chạy đúng số lượng, không khởi động thêm vô hạn.
- Đánh dấu task thử đã được đối soát bằng định danh duy nhất.
- Xác nhận một resource đã được giải phóng trước khi thực hiện lại bước giải phóng.

Tránh cleanup dựa trên phép đảo ngược mơ hồ như “tăng replicas thêm một” khi không biết lần trước đã tăng hay chưa. Nên lưu desired state trước thí nghiệm và khôi phục đúng giá trị đó.

### Lưu trạng thái và nhật ký thí nghiệm

Trước khi tạo fault, lưu:

- Experiment ID và owner.
- Thời điểm bắt đầu, thời hạn kết thúc.
- Tài nguyên được phép tác động.
- Cấu hình baseline hoặc phiên bản cấu hình.
- Fault ID, loại fault và tham số.
- Trạng thái từng bước setup.
- Kế hoạch cleanup và trạng thái thực hiện.
- Dữ liệu kiểm thử được tạo và cách đối soát.

Mỗi hành động nên có kết quả xác nhận. Nếu một bước thất bại, trạng thái thí nghiệm cần phản ánh rõ cleanup đang pending, failed hoặc cần can thiệp thủ công. Không đánh dấu hoàn tất chỉ vì tiến trình điều khiển đã kết thúc.

### Lease và TTL cho fault tạm thời

Với một số fault, có thể dùng lease hoặc TTL để fault tự hết hiệu lực sau thời hạn. Cách này giảm nguy cơ fault tồn tại vô hạn nếu controller bị mất kết nối.

Tuy nhiên, TTL không thay thế cleanup:

- Fault có thể cần thêm thời gian để hệ thống phục hồi sau khi hết hạn.
- Rule tự hết hạn có thể không khôi phục dữ liệu hoặc cấu hình đã thay đổi.
- Đồng hồ, control plane hoặc agent có thể không hoạt động đúng.
- Tài nguyên bị dừng có thể không tự khởi động lại.
- Task hoặc message đã tạo vẫn có thể còn tồn đọng.

Nếu dùng TTL, cần xác minh fault thực sự hết hiệu lực và môi trường đã phục hồi. Đồng thời, cần có cơ chế cảnh báo khi lease sắp hết hạn hoặc không thể gia hạn.

## 7. Dọn trạng thái dữ liệu, queue và giao dịch

Đưa môi trường về baseline không chỉ là khôi phục hạ tầng. Fault injection có thể làm thay đổi trạng thái nghiệp vụ và dữ liệu.

### Phân loại dữ liệu sau thí nghiệm

- **Dữ liệu thử hợp lệ:** có thể giữ lại nếu kế hoạch cho phép và đã đánh dấu rõ.
- **Dữ liệu thử tạm thời:** cần xóa theo chính sách cleanup.
- **Giao dịch chưa rõ kết quả:** cần truy vấn nguồn có thẩm quyền và đối soát trước khi thử lại hoặc xóa.
- **Dữ liệu lỗi được tạo có chủ đích:** cần cách ly, lưu bằng chứng và loại khỏi luồng nghiệp vụ bình thường.
- **Dữ liệu thật bị ảnh hưởng ngoài dự kiến:** phải bảo toàn bằng chứng, kích hoạt quy trình xử lý sự cố và không tự ý xóa để làm sạch báo cáo.

Không được xóa dữ liệu chưa rõ kết quả chỉ để đưa số lượng bản ghi về con số ban đầu. Việc đó có thể che giấu mất dữ liệu hoặc giao dịch đã commit.

### Queue và message

Sau fault, kiểm tra:

- Queue depth và backlog age.
- Message chưa ACK hoặc đang visibility timeout.
- Retry count và dead-letter queue.
- Message trùng hoặc đến sai thứ tự.
- Consumer group và offset.
- Sự kiện đã được xác nhận xử lý nhưng chưa có tác dụng nghiệp vụ tương ứng.

Backlog cần được drain theo tốc độ an toàn. Nếu tăng concurrency quá nhanh để xử lý backlog, hệ thống có thể quá tải lần nữa. Đặt giới hạn và theo dõi error ratio, latency cùng tài nguyên trong suốt giai đoạn drain.

### Giao dịch chưa rõ kết quả

Một tình huống phổ biến: server đã commit nhưng response bị mất. Caller không biết giao dịch thành công hay chưa. Cleanup cần:

1. Tra cứu bằng idempotency key hoặc transaction ID.
2. Đối chiếu bản ghi ở nguồn có thẩm quyền.
3. Xác định giao dịch đã commit, chưa commit hay trạng thái không thể kết luận.
4. Áp dụng quy trình bù trừ hoặc reconciliation được phê duyệt nếu cần.
5. Ghi lại kết quả trước khi cho phép chạy lại test.

Không gửi lại một thao tác ghi như giao dịch mới chỉ vì client không nhận được response.

## 8. Đưa môi trường về baseline và xác minh phục hồi

Baseline là trạng thái tham chiếu được ghi nhận trước thí nghiệm. Khôi phục môi trường nghĩa là đưa các thuộc tính cần thiết về trạng thái mục tiêu đã định nghĩa, không nhất thiết mọi metric phải có đúng giá trị từng quan sát trước đó.

Ví dụ, số lượng request và CPU sẽ thay đổi theo thời điểm; không thể yêu cầu chúng quay lại một con số cố định. Thay vào đó, cần xác nhận cấu hình, capacity, kết nối, dữ liệu và SLI nằm trong phạm vi bình thường tương ứng với workload sau thử nghiệm.

### Những lớp cần xác minh

| Lớp | Câu hỏi xác minh | Bằng chứng |
|---|---|---|
| Fault control | Tất cả fault rule đã được gỡ hoặc hết hiệu lực? | Fault inventory, trạng thái agent, rule diff |
| Compute | Instance/worker có đúng số lượng và trạng thái mong muốn? | Orchestrator state, health check, capacity |
| Network | Route, policy, proxy và latency injection đã trở về baseline? | Network policy diff, probe, telemetry |
| Database | Primary/replica, connection pool và replication lag có bình thường? | Role, lag, query metric, transaction check |
| Cache | Cache có được làm mới hoặc đánh dấu trạng thái đúng? | Hit ratio, version, freshness |
| Queue | Consumer hoạt động, backlog và dead-letter đã được xử lý? | Queue metrics, consumer status, task reconciliation |
| Data | Không mất, trùng hoặc sai lệch vượt giới hạn? | Đối soát, invariant check, audit record |
| Observability | Metric/log/trace pipeline hoạt động và cảnh báo được khôi phục? | Telemetry completeness, alert test |
| Security/configuration | Secret, credential, quyền và cấu hình đã được trả về? | Config diff, access audit |
| Business flow | Hành trình trọng yếu có thể hoàn tất? | Giao dịch kiểm tra từ đầu đến cuối |

Không nên chỉ dựa vào một dashboard tổng hợp. Mỗi lớp cần bằng chứng đủ để xác minh điều kiện của nó.

### Smoke test sau cleanup

Sau khi gỡ fault và khôi phục hạ tầng, chạy một tập kiểm tra nhỏ, có kiểm soát:

- Một request đọc hợp lệ.
- Một thao tác ghi thử có định danh riêng và có thể đối soát.
- Một task nền từ lúc enqueue đến trạng thái cuối.
- Một hành trình nghiệp vụ tối thiểu.
- Một phép kiểm tra dependency quan trọng.
- Một kiểm tra dữ liệu và quyền truy cập.

Smoke test phải được tính vào kế hoạch cleanup và dùng dữ liệu có thể nhận diện. Không chạy một bài tải lớn mới chỉ để xác nhận môi trường đã sạch.

### Điều kiện hoàn tất cleanup

Có thể đánh dấu cleanup hoàn tất khi:

- Fault đã được gỡ hoặc hết hiệu lực và không còn tác động.
- Các resource đã được khôi phục theo desired state.
- Dữ liệu thử và giao dịch chưa rõ kết quả đã được xử lý theo quy tắc.
- Queue và worker hoạt động bình thường, backlog trong giới hạn.
- Các SLI quan trọng trở lại dải chấp nhận dưới workload xác minh.
- Smoke test hoàn tất.
- Không còn cleanup task pending hoặc lỗi chưa có owner.
- Bằng chứng và trạng thái cuối được lưu trong báo cáo.

Nếu một lớp chưa thể xác minh, trạng thái phải là cleanup incomplete hoặc environment not verified. Không được tuyên bố baseline restored chỉ vì không còn thấy fault trong công cụ tạo lỗi.

## 9. Điều kiện dừng theo từng loại thí nghiệm

### Load test và stress test

Điều kiện dừng có thể gồm:

- Error ratio vượt giới hạn an toàn.
- p99 latency vượt ngưỡng trong thời gian đã định.
- CPU, memory, disk hoặc connection pool tiến tới giới hạn nguy hiểm.
- Load generator không tạo được workload đúng kế hoạch.
- Tải thử ảnh hưởng tới hệ thống ngoài phạm vi.
- Người giám sát hoặc telemetry mất khả năng quan sát.

Cleanup thường gồm ngừng generator, chờ request đang xử lý kết thúc theo deadline, kiểm tra queue và tài nguyên, rồi xác minh SLI trở về baseline.

### Soak/endurance test

Cần dừng nếu phát hiện:

- Memory, file descriptor hoặc connection tăng tới giới hạn an toàn.
- Backlog hoặc queue age tăng không kiểm soát.
- Error ratio hoặc tail latency vượt ngưỡng dừng.
- Disk gần đầy hoặc log growth vượt ngân sách.
- Tác vụ định kỳ gây tác động ngoài dự kiến.
- Telemetry mất dữ liệu trong thời gian dài khiến kết quả không còn đáng tin.

Cleanup cần xử lý task còn chạy, log hoặc file tạm theo chính sách, kiểm tra resource leak và xác nhận các tác vụ định kỳ không bị bỏ dở.

### Fault injection và chaos experiment

Điều kiện dừng cần gồm:

- Fault vượt phạm vi đã cho phép.
- Hệ thống mất khả năng phục vụ chức năng trọng yếu ngoài giới hạn.
- Dữ liệu thật hoặc bất biến nghiệp vụ bị ảnh hưởng.
- Cơ chế kill switch không hoạt động.
- Không thể quan sát được trạng thái fault.
- Fault kéo dài quá thời hạn.
- Một phụ thuộc khác bị ảnh hưởng ngoài giả thuyết.

Cleanup cần ưu tiên gỡ fault, ngăn tác động mới, khôi phục dependency và đối soát dữ liệu trước khi tiếp tục các phép đo khác.

### Failover và disaster recovery drill

Cần dừng hoặc chuyển sang quy trình phục hồi nếu:

- Không thể xác định node nào có quyền ghi.
- Có dấu hiệu split-brain.
- Dữ liệu thiếu hoặc sai lệch vượt RPO.
- Vùng dự phòng không đủ capacity hoặc không có quyền truy cập cần thiết.
- RTO có nguy cơ vượt giới hạn và cần kích hoạt runbook phục hồi.
- Failback có thể gây mất dữ liệu hoặc gián đoạn lần nữa.

Cleanup không phải lúc nào cũng là “quay về primary”. Nếu failover đã tạo ra trạng thái mới hợp lệ, cần theo runbook đã được phê duyệt để đồng bộ và quyết định failback. Không tự động promote hoặc demote chỉ để khôi phục topology ban đầu.

## 10. Thiết kế runbook cleanup

Runbook phải đủ rõ để một người khác có thể thực hiện trong tình huống áp lực. Mỗi bước nên có đầu vào, hành động, kết quả mong đợi và phương án khi thất bại.

### Mẫu runbook

| Bước | Hành động | Kết quả mong đợi | Nếu thất bại |
|---|---|---|---|
| 1 | Đánh dấu experiment aborted/completed và ghi timestamp | Trạng thái thí nghiệm được chốt | Ghi nhận thủ công và báo owner |
| 2 | Ngừng workload generator | Không có request thử mới | Dùng đường dừng độc lập |
| 3 | Ngừng mở rộng fault | Không thêm tài nguyên bị tác động | Cô lập controller hoặc quyền áp dụng fault |
| 4 | Gỡ fault theo fault ID | Fault không còn hiệu lực | Dùng quy trình gỡ thủ công đã kiểm chứng |
| 5 | Khôi phục instance, network và dependency | Desired state được đáp ứng | Giữ trạng thái maintenance và gọi owner |
| 6 | Xử lý queue và task đang dở | Task có trạng thái cuối hoặc được retry an toàn | Cách ly task không rõ kết quả |
| 7 | Đối soát dữ liệu | Không có sai lệch chưa giải thích | Chuyển sang quy trình incident/data repair |
| 8 | Chạy smoke test | Hành trình tối thiểu hoạt động | Không đánh dấu môi trường restored |
| 9 | Kiểm tra telemetry và alert | Quan sát trở lại bình thường | Báo khoảng trống observability |
| 10 | Xác nhận baseline và đóng experiment | Cleanup verified, có owner xác nhận | Để trạng thái incomplete và tạo việc theo dõi |

Không nên gộp tất cả bước vào một lệnh duy nhất nếu khó biết bước nào đã thành công. Có thể tự động hóa nhưng cần log từng bước, kết quả và khả năng tiếp tục an toàn sau gián đoạn.

### Mẫu trạng thái cleanup

Có thể dùng state machine đơn giản:

~~~text
PLANNED
   |
   v
RUNNING
   |
   +----> COMPLETED
   |
   +----> ABORTED
             |
             v
        CLEANUP_PENDING
             |
             v
        CLEANUP_RUNNING
             |
       +-----+------+
       |            |
       v            v
   VERIFIED     NEEDS_ACTION
       |
       v
     CLOSED
~~~

COMPLETED hoặc ABORTED chỉ mô tả kết quả thí nghiệm. CLOSED chỉ nên được dùng khi cleanup đã được xác minh. Nếu cleanup cần can thiệp thủ công, trạng thái NEEDS_ACTION phải có owner, thời hạn và mức ảnh hưởng.

## 11. Liên hệ với SLI/SLO, RTO và RPO

**SLI (Service Level Indicator)** là chỉ số đo chất lượng dịch vụ. **SLO (Service Level Objective)** là mục tiêu đặt cho chỉ số trong phạm vi và cửa sổ đo đã xác định.

Điều kiện dừng có thể dựa trên:

- Success/error ratio của request, task hoặc journey.
- p95/p99 latency.
- Throughput và queue age.
- Saturation của CPU, memory, disk và connection.
- Replication lag hoặc invariant violation.
- Thời gian phát hiện, chuyển đổi và phục hồi.

Ngưỡng dừng thử nghiệm có thể nghiêm ngặt hơn ngưỡng SLO vận hành nếu thí nghiệm có blast radius nhỏ nhưng cần bảo vệ môi trường. Ngược lại, không được đặt ngưỡng dừng rộng hơn giới hạn an toàn chỉ để thu thập thêm dữ liệu.

**RTO (Recovery Time Objective)** là thời gian mục tiêu để khôi phục chức năng đã định sau sự cố. **RPO (Recovery Point Objective)** là lượng dữ liệu tối đa có thể mất, thường diễn đạt thành khoảng thời gian dữ liệu.

Cleanup và recovery có liên quan nhưng không đồng nhất:

- RTO thường đo đến lúc chức năng nghiệp vụ đã hoạt động lại theo định nghĩa.
- Cleanup đo việc fault và trạng thái do thí nghiệm tạo ra đã được gỡ và môi trường đã được xác minh.
- Một hệ thống có thể đạt RTO nhưng vẫn còn backlog hoặc resource tạm thời cần dọn.
- Một môi trường có thể được cleanup về cấu hình nhưng dữ liệu vẫn cần reconciliation.

Do đó, ghi riêng thời điểm service recovered và cleanup verified. Nếu RTO của nghiệp vụ bao gồm cả backlog drain hoặc đối soát, phải đưa các bước đó vào định nghĩa RTO từ trước.

Với RPO, cần xác minh giao dịch đã xác nhận trước fault và sau phục hồi. Không xóa bản ghi thử hoặc reset database trước khi hoàn tất đối soát. Nếu có sai lệch, giữ bằng chứng và xử lý theo quy trình dữ liệu đã định.

## 12. Ví dụ thực hành: fault injection làm chậm database

Giả sử nhóm thử hành trình tạo đơn bằng cách thêm độ trễ vào kết nối database trong môi trường staging. Mục tiêu là xác minh timeout và backpressure, sau đó đưa môi trường về trạng thái bình thường.

### Chuẩn bị

- Chọn một namespace và tập dữ liệu thử riêng.
- Ghi lại cấu hình network/fault controller trước khi thay đổi.
- Xác định endpoint, instance và database được phép tác động.
- Ghi baseline của success ratio, p95/p99, connection pool, CPU và queue age.
- Xác định stop condition, thời lượng fault và kill switch.
- Gán owner giám sát và owner cleanup.
- Xác nhận smoke test và đối soát dữ liệu có thể thực hiện.

### Điều kiện dừng mẫu

- Error ratio vượt 3% trong hai cửa sổ một phút.
- p99 latency vượt 3 giây trong một cửa sổ đo.
- Connection pool chờ vượt giới hạn đã đặt.
- Queue age vượt deadline nghiệp vụ.
- Fault tác động ra ngoài namespace thử.
- Có giao dịch không rõ kết quả hoặc dữ liệu sai.
- Kill switch không phản hồi.

Các ngưỡng chỉ minh họa. Ngưỡng thực tế phải dựa trên SLO, baseline và phê duyệt vận hành.

### Thực hiện và cleanup

1. Bắt đầu workload và chờ điều kiện steady state.
2. Kích hoạt độ trễ theo phạm vi đã xác định.
3. Ghi fault marker và theo dõi SLI, saturation cùng queue.
4. Nếu ngưỡng dừng bị chạm, ngừng workload mới và gỡ fault.
5. Nếu không có điều kiện dừng, kết thúc fault theo thời lượng kế hoạch.
6. Xác minh rule injection đã bị xóa và không còn áp dụng lên kết nối mới.
7. Kiểm tra connection pool được tái tạo hoặc giải phóng đúng.
8. Đối soát các order ID và transaction ID được tạo trong cửa sổ fault.
9. Theo dõi queue drain và task completion.
10. Chạy smoke test và xác nhận SLI trở lại dải baseline.

### Tiêu chí hoàn tất

Thí nghiệm có thể được ghi là completed nếu đủ dữ liệu và kết thúc theo kế hoạch. Cleanup chỉ được ghi verified khi fault rule không còn, kết nối hoạt động, task đã được xử lý, dữ liệu được đối soát và hành trình tạo đơn thử hoàn tất. Nếu fault được gỡ nhưng một giao dịch vẫn chưa rõ trạng thái, cleanup phải tiếp tục ở trạng thái pending hoặc needs action.

## 13. Bằng chứng cần lưu cho điều kiện dừng và cleanup

Một báo cáo có thể kiểm tra lại cần giữ:

- Experiment ID, owner, thời gian bắt đầu/kết thúc.
- Kế hoạch, phạm vi và điều kiện dừng đã được phê duyệt.
- Baseline và cấu hình trước thí nghiệm.
- Fault ID, tham số, thời điểm bật/tắt và phạm vi tài nguyên.
- Stop event, ngưỡng bị chạm, người hoặc cơ chế kích hoạt.
- Timeline ngừng workload, gỡ fault, phục hồi và xác minh.
- Metric trước/trong/sau: success ratio, latency, throughput, saturation, queue và replication lag.
- Log, trace và định danh giao dịch liên quan.
- Kết quả cleanup từng bước và trạng thái cuối.
- Đối soát dữ liệu, task và message.
- Các bước cleanup chưa hoàn tất, owner và thời hạn xử lý.

Nên lưu bằng chứng theo chính sách retention và bảo vệ dữ liệu của dự án. Không đưa secret, token hoặc dữ liệu cá nhân vào báo cáo. Với dữ liệu thử, ưu tiên ID tổng hợp hoặc tham chiếu có kiểm soát.

### Phân biệt bằng chứng thí nghiệm và bằng chứng cleanup

Bằng chứng thí nghiệm cho biết fault đã tạo ra hành vi gì. Bằng chứng cleanup cho biết tác động đã được gỡ và trạng thái sau đó an toàn ra sao. Hai loại bằng chứng cần liên kết qua Experiment ID nhưng có tiêu chí hoàn tất riêng.

## 14. Những sai lầm thường gặp

**Chỉ định nghĩa thời lượng mà không định nghĩa ngưỡng dừng.** Một bài chạy 30 phút vẫn có thể gây tác động nguy hiểm sau 2 phút. Cần ngưỡng an toàn và kill switch.

**Coi việc tắt fault controller là cleanup hoàn chỉnh.** Rule có thể đã được áp dụng lên resource, connection hoặc cấu hình và còn hiệu lực ở nơi khác. Kiểm tra trạng thái thực tế sau khi tắt.

**Không ghi baseline trước khi thay đổi.** Không biết giá trị cần khôi phục và không thể đánh giá khác biệt sau thử nghiệm.

**Cleanup bằng cách đảo ngược tương đối.** Tăng hoặc giảm một giá trị mà không biết trạng thái hiện tại có thể làm lệch cấu hình. Khôi phục desired state đã lưu.

**Xóa dữ liệu chưa rõ kết quả.** Điều này có thể che giấu giao dịch đã commit hoặc mất dữ liệu. Tra cứu và đối soát trước khi xóa.

**Đánh dấu cleanup hoàn tất khi queue còn backlog.** Task có thể tiếp tục gây tải hoặc tạo tác dụng phụ sau khi thí nghiệm kết thúc. Theo dõi đến khi backlog và task age nằm trong giới hạn.

**Không kiểm thử kill switch.** Một cơ chế dừng chưa từng được thử có thể thất bại đúng lúc cần. Kiểm chứng trong môi trường an toàn trước khi thí nghiệm lớn.

**Không phân biệt service recovered và environment restored.** Dịch vụ có thể phục vụ lại trong khi cấu hình thử, resource tạm hoặc dữ liệu thử vẫn còn. Ghi hai trạng thái riêng.

**Không có owner cho cleanup pending.** Mục cleanup chưa hoàn tất có thể bị bỏ quên. Mỗi việc cần owner, hạn xử lý và mức ảnh hưởng.

## 15. Checklist trước, trong và sau thí nghiệm

### Trước khi chạy

- [ ] Mục tiêu, giả thuyết, phạm vi và owner đã được xác định.
- [ ] Baseline cấu hình, dữ liệu và SLI đã được ghi nhận.
- [ ] Điều kiện completed, aborted và emergency stop được phân biệt.
- [ ] Ngưỡng cảnh báo, giảm tải, dừng và khẩn cấp được định nghĩa.
- [ ] Kill switch và đường dừng dự phòng đã được kiểm tra.
- [ ] Blast radius và danh sách tài nguyên được phép tác động đã rõ.
- [ ] Kế hoạch cleanup có thứ tự, kết quả mong đợi và cách xử lý khi lỗi.
- [ ] Dữ liệu thử, giao dịch và queue có cách nhận diện/đối soát.
- [ ] Owner giám sát, owner cleanup và người có quyền dừng đã được phân công.

### Trong khi chạy

- [ ] Workload và fault nằm trong phạm vi được duyệt.
- [ ] SLI, latency, throughput, saturation và dữ liệu được theo dõi.
- [ ] Stop condition được đánh giá liên tục.
- [ ] Fault marker và mọi hành động dừng được ghi timestamp.
- [ ] Khi ngưỡng dừng bị chạm, workload mới được ngừng và fault được gỡ theo runbook.
- [ ] Không mở rộng fault khi telemetry hoặc kill switch không đáng tin cậy.

### Sau khi chạy

- [ ] Fault rule và thay đổi tạm thời đã được gỡ hoặc xác nhận hết hiệu lực.
- [ ] Instance, worker, network, database, cache và queue trở về desired state.
- [ ] Task, message và giao dịch chưa rõ kết quả được xử lý.
- [ ] Dữ liệu được đối soát trước khi xóa hoặc reset.
- [ ] Backlog được drain an toàn và không còn task quá hạn ngoài giới hạn.
- [ ] Smoke test và kiểm tra hành trình nghiệp vụ đã hoàn tất.
- [ ] SLI và telemetry được xác nhận trở lại trạng thái chấp nhận.
- [ ] Cleanup được đánh dấu verified hoặc needs action với owner cụ thể.
- [ ] Báo cáo lưu timeline, bằng chứng, sai lệch và rủi ro còn lại.

Định nghĩa điều kiện dừng, cleanup và khôi phục môi trường ngay từ khâu thiết kế giúp kiểm thử độ tin cậy có thể được thực hiện và kết thúc một cách có kiểm soát. Khi fault được gỡ bằng quy trình lặp lại được, dữ liệu được đối soát và trạng thái baseline được xác minh bằng chỉ số cùng kiểm tra nghiệp vụ, kết quả thí nghiệm đáng tin cậy hơn và môi trường sẵn sàng cho lần kiểm thử tiếp theo.
