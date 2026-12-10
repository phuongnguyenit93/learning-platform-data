# Ghi giả định, phạm vi thử nghiệm và rủi ro còn lại

## Mục tiêu

Một kế hoạch kiểm thử độ tin cậy chỉ có giá trị khi người đọc hiểu rõ hệ thống được thử trong điều kiện nào, những điều gì đang được giả định, phần nào nằm trong phạm vi và phần nào chưa được kiểm chứng. Nếu các thông tin này không được ghi lại, kết quả “đạt” có thể bị diễn giải rộng hơn bằng chứng thực tế. Một bài kiểm thử chạy thành công trên một môi trường đơn giản không tự chứng minh hệ thống chịu được tải sản xuất, lỗi vùng, dữ liệu lớn hoặc một phụ thuộc chưa từng được thử.

Bài học này thuộc chương **Yêu cầu và rủi ro** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung tập trung vào ba việc:

- Ghi lại giả định làm cơ sở thiết kế và diễn giải phép thử.
- Xác định phạm vi, ranh giới và giới hạn của từng lần kiểm thử.
- Nhận diện, đánh giá, theo dõi và công khai rủi ro còn lại sau khi có kết quả.

Các nội dung này giúp nhóm chuyển yêu cầu SLI/SLO, chạy dài hạn, lỗi phụ thuộc, quá tải, fault injection, failover và phục hồi theo RTO/RPO thành một kế hoạch có thể thực hiện, lặp lại và đánh giá được.

## 1. Vì sao phải ghi giả định và ranh giới thử nghiệm

Mọi phép thử đều dựa trên một số điều kiện chưa chắc đúng trong mọi môi trường. Chẳng hạn, nhóm có thể giả định rằng:

- Lưu lượng tạo ra đại diện cho giờ cao điểm.
- Dữ liệu thử có phân bố gần với dữ liệu thực tế.
- Dịch vụ thanh toán giả lập có latency và tỷ lệ lỗi tương tự nhà cung cấp thật.
- Cấu hình autoscaling trong môi trường thử giống cấu hình dự kiến khi triển khai.
- Một replica có thể tiếp quản quyền phục vụ trong thời gian mục tiêu.
- Đồng hồ của các thành phần có độ lệch nằm trong giới hạn cho phép.

Nếu giả định sai, kết quả có thể sai lệch dù thao tác kiểm thử được thực hiện chính xác. Ví dụ, một bài load test dùng payload nhỏ và tỷ lệ đọc cao có thể cho throughput tốt, nhưng không đại diện cho giờ cao điểm khi nhiều giao dịch ghi và đối soát dữ liệu cùng diễn ra.

Cần phân biệt ba khái niệm:

- **Giả định (assumption):** điều kiện được tạm chấp nhận để thiết kế hoặc thực hiện phép thử, nhưng chưa được xác minh đầy đủ.
- **Ràng buộc (constraint):** giới hạn thực tế hoặc quy định mà phép thử phải tuân theo, ví dụ không được tạo lỗi phá hủy dữ liệu trên môi trường dùng chung.
- **Rủi ro (risk):** sự kiện hoặc điều kiện không chắc chắn có thể ảnh hưởng đến mục tiêu, kết quả hoặc quyết định dựa trên phép thử.

Một giả định có thể trở thành rủi ro nếu không đúng. Một ràng buộc có thể làm giảm độ bao phủ. Vì vậy, cần ghi liên kết giữa chúng thay vì lưu thành các ghi chú rời rạc.

### Ví dụ

Giả định: “Môi trường kiểm thử có dung lượng CPU và bộ nhớ tương đương cụm sản xuất.”

Bằng chứng: cấu hình máy ảo và giới hạn container được đối chiếu với cấu hình triển khai dự kiến.

Rủi ro nếu sai: bài kiểm thử có thể đánh giá quá cao hoặc quá thấp năng lực xử lý và thời gian autoscaling.

Hành động: ghi rõ khác biệt về phần cứng, số instance, giới hạn tài nguyên và mức độ ảnh hưởng tới kết luận.

Nếu không có bằng chứng xác minh, giả định vẫn phải được ghi là chưa xác nhận. Không được chuyển nó thành một sự thật chỉ vì bài kiểm thử đã chạy thành công.

## 2. Xây dựng sổ đăng ký giả định

Một sổ đăng ký giả định (assumption register) giúp nhóm nhìn thấy điều gì đang được coi là đúng, ai chịu trách nhiệm xác minh và kết quả sẽ thay đổi ra sao nếu giả định không đúng.

Mỗi giả định nên có:

1. **Mã định danh:** để liên kết với yêu cầu, rủi ro và test case.
2. **Nội dung:** phát biểu rõ điều kiện đang được giả định.
3. **Lý do:** vì sao cần giả định đó.
4. **Phạm vi ảnh hưởng:** môi trường, workload, thành phần hoặc SLI liên quan.
5. **Trạng thái xác minh:** chưa xác minh, đang xác minh, đã xác nhận hoặc bị bác bỏ.
6. **Bằng chứng:** tài liệu cấu hình, số liệu vận hành, kết quả diễn tập hoặc xác nhận của chủ sở hữu.
7. **Người chịu trách nhiệm và hạn xác minh:** ai cần cung cấp bằng chứng và khi nào.
8. **Hành động khi sai:** điều chỉnh mô hình tải, mở rộng thử nghiệm, thay đổi kết luận hoặc tạo test case mới.

### Mẫu sổ đăng ký giả định

| ID | Giả định | Cách xác minh | Trạng thái | Ảnh hưởng nếu sai |
|---|---|---|---|---|
| ASM-01 | Workload đại diện có tỷ lệ đọc/ghi gần với giờ cao điểm | Đối chiếu số liệu truy cập đã được tổng hợp | Chưa xác minh | Kết quả throughput và latency có thể không đại diện |
| ASM-02 | Môi trường thử dùng cùng giới hạn CPU và bộ nhớ với cấu hình mục tiêu | So sánh manifest và cấu hình runtime | Đang xác minh | Kết luận về capacity có thể sai |
| ASM-03 | Dịch vụ thanh toán giả lập giữ được đặc tính timeout cần thử | Kiểm tra cấu hình fault và log phía mock | Đã xác nhận | Nếu sai, hành vi retry và timeout không được kiểm chứng |
| ASM-04 | Replica có thể phục vụ đọc sau failover trong thời gian mục tiêu | Diễn tập chuyển vai trò và truy vấn dữ liệu | Chưa xác minh | Kết luận về RTO có thể không đáng tin |

Không cần ghi mọi chi tiết hiển nhiên. Ưu tiên giả định có thể làm thay đổi kết quả, mức độ tin cậy của bằng chứng hoặc quyết định phát hành. Những giả định quan trọng cần được xác minh trước khi chạy; những giả định còn lại phải được đưa vào giới hạn kết luận.

### Phân loại mức độ quan trọng

Có thể phân loại đơn giản:

- **Cao:** nếu sai, phép thử mất giá trị hoặc có thể dẫn đến quyết định rủi ro cao.
- **Trung bình:** nếu sai, kết quả vẫn hữu ích nhưng cần giới hạn cách diễn giải hoặc chạy bổ sung.
- **Thấp:** ảnh hưởng nhỏ, có thể chấp nhận trong phạm vi hiện tại.

Không dùng mức độ để thay thế nội dung. Một giả định “cao” vẫn cần ghi rõ điều gì có thể sai, tác động nào phát sinh và bằng chứng nào cần có.

## 3. Xác định phạm vi kiểm thử từ yêu cầu

Phạm vi thử nghiệm trả lời câu hỏi: chính xác điều gì sẽ được kiểm tra và điều gì nằm ngoài kết luận của lần chạy này?

Nên bắt đầu từ yêu cầu nghiệp vụ và SLI/SLO, sau đó xác định các thành phần, luồng dữ liệu, tải, điều kiện lỗi và hành vi cần quan sát.

### Các chiều phạm vi cần xác định

| Chiều phạm vi | Câu hỏi | Ví dụ |
|---|---|---|
| Chức năng | Hành trình hoặc chức năng nào được thử? | Tạo đơn, tra cứu đơn, xác nhận thanh toán |
| Thành phần | Những dịch vụ nào nằm trong đường đi? | Gateway, order service, database, queue, worker |
| Người dùng | Nhóm người dùng hoặc tenant nào được đại diện? | Người mua cá nhân, tài khoản doanh nghiệp |
| Dữ liệu | Loại, kích thước và độ phân bố dữ liệu nào? | Đơn có một sản phẩm, đơn nhiều dòng, dữ liệu lịch sử lớn |
| Tải | Mức bình thường, đỉnh, burst và concurrency? | Request/giây, phiên đồng thời, tỷ lệ đọc/ghi |
| Thời gian | Bài thử kéo dài bao lâu và bao phủ chu kỳ nào? | 30 phút tải ổn định, 8 giờ soak test |
| Môi trường | Hạ tầng và cấu hình nào được dùng? | Staging, số instance, giới hạn CPU/bộ nhớ |
| Lỗi | Những fault nào được tạo? | Timeout, mất kết nối, instance dừng, dữ liệu cũ |
| Địa lý | Vùng hoặc zone nào tham gia? | Một zone, nhiều zone, failover giữa hai vùng |
| Quan sát | Nguồn bằng chứng nào được thu thập? | Metric, log, trace, audit event, dữ liệu đối soát |

Phạm vi nên đủ cụ thể để một người khác có thể xác định bài thử có bao phủ yêu cầu hay không. Cụm từ “kiểm tra độ tin cậy của dịch vụ” quá rộng; “kiểm tra API tạo đơn ở 400 request hợp lệ/giây trong 30 phút, với database và queue nằm trong topology staging đã chỉ định” dễ đánh giá hơn.

### Phân biệt phạm vi hệ thống và phạm vi phép thử

Một module có thể chứa nhiều chức năng và phụ thuộc, nhưng một test case chỉ kiểm tra một phần của hệ thống. Hãy ghi rõ:

- Thành phần được đưa vào thử nghiệm trực tiếp.
- Thành phần được mô phỏng hoặc thay thế.
- Thành phần vẫn hoạt động nhưng không được quan sát đầy đủ.
- Thành phần nằm ngoài phạm vi.
- Luồng dữ liệu đi vào và đi ra khỏi ranh giới thử nghiệm.

Nếu dùng mock cho dịch vụ ngoài, kết luận chỉ áp dụng cho hành vi mà mock đã mô phỏng. Nó không chứng minh nhà cung cấp thật có cùng latency, tỷ lệ lỗi, giới hạn rate hoặc cách xử lý giao dịch không rõ kết quả.

## 4. Ghi rõ điều kiện đầu vào và cấu hình thử nghiệm

Một bài kiểm thử chỉ có thể lặp lại khi điều kiện đầu vào được ghi lại. Tối thiểu cần lưu:

- Phiên bản ứng dụng, worker, schema và dependency quan trọng.
- Cấu hình triển khai, số instance, autoscaling, resource request/limit.
- Topology mạng, zone/region và đường đi của request.
- Cấu hình database, replica, connection pool và cache.
- Cấu hình queue, số consumer, partition và chính sách redelivery.
- Thông số workload: tốc độ, concurrency, tỷ lệ đọc/ghi, payload và phân phối dữ liệu.
- Seed hoặc cách tạo dữ liệu thử, số lượng bản ghi và mức độ nóng/lạnh của dữ liệu.
- Thời gian warm-up, thời gian đo và thời điểm fault được kích hoạt.
- Cấu hình timeout, retry, circuit breaker và deadline.
- Công cụ tạo tải, phiên bản công cụ và cấu hình thu thập telemetry.

Không cần đưa secret hoặc dữ liệu cá nhân vào báo cáo. Chỉ lưu định danh cấu hình hoặc tham chiếu an toàn tới nguồn quản lý cấu hình. Nếu cấu hình thay đổi giữa hai lần chạy, phải ghi lại thay đổi và đánh giá liệu có thể so sánh kết quả hay không.

### Baseline và điều kiện tham chiếu

Trước khi gây lỗi, nên có một baseline trong điều kiện bình thường:

- Success ratio và error ratio.
- p50, p95, p99 latency.
- Throughput và concurrency.
- CPU, bộ nhớ, kết nối và thread.
- Queue depth, backlog age và tốc độ drain.
- Replication lag và các chỉ số dữ liệu liên quan.
- Trạng thái health check và cảnh báo.

Baseline cho biết hệ thống hoạt động ra sao trước fault. Nếu baseline đã không đạt yêu cầu, không nên diễn giải kết quả sau fault như thể fault là nguyên nhân duy nhất. Ghi nhận tình trạng ban đầu và xử lý sai lệch trước khi tiếp tục nếu nó làm mất khả năng đánh giá.

## 5. Định nghĩa phạm vi theo loại kiểm thử độ tin cậy

Các loại kiểm thử có mục tiêu khác nhau, nên phạm vi và bằng chứng cũng khác nhau.

### Kiểm thử tải và quá tải

Phạm vi nên xác định:

- Mức tải mục tiêu và tải đỉnh.
- Mức tăng tải, burst và thời gian duy trì.
- Số phiên đồng thời và phân bố hành vi.
- Tỷ lệ request đọc/ghi và loại nghiệp vụ.
- Giới hạn tài nguyên và cách autoscaling hoạt động.
- Điều kiện dừng khi error rate hoặc latency vượt ngưỡng.

Cần ghi rõ điểm kết thúc tải và giai đoạn phục hồi. Nếu chỉ đo trong lúc tải tăng, có thể bỏ sót backlog còn tồn tại sau khi lưu lượng đã giảm.

### Kiểm thử chạy dài hạn

Phạm vi cần nêu:

- Thời lượng chạy và giai đoạn warm-up.
- Các chu kỳ định kỳ cần bao phủ.
- Tốc độ tạo dữ liệu và dung lượng log.
- Tần suất backup, dọn dẹp hoặc tác vụ nền.
- Các tài nguyên cần theo dõi theo thời gian.
- Cách xác định suy giảm tích lũy.

Một bài chạy 30 phút không thể đại diện cho quy trình xoay vòng theo ngày hoặc tác vụ chỉ xuất hiện mỗi tuần. Nếu không thể chạy đủ lâu, ghi rõ chu kỳ chưa được bao phủ và tạo phép thử riêng khi cần.

### Kiểm thử lỗi phụ thuộc và fault injection

Ghi rõ:

- Phụ thuộc nào bị tác động và vì sao được chọn.
- Kiểu fault: timeout, latency injection, connection reset, process stop, lỗi response hoặc dữ liệu cũ.
- Tỷ lệ request bị ảnh hưởng, phạm vi tenant và thời gian fault tồn tại.
- Thời điểm fault so với vòng đời giao dịch.
- Tín hiệu cần quan sát và hành vi mong đợi.
- Điều kiện dừng và cách gỡ fault.

Một fault được áp dụng lên toàn bộ dịch vụ có thể gây ra tác động khác với fault chỉ ảnh hưởng một partition hoặc một phần request. Phạm vi cần phản ánh giả thuyết đang kiểm tra.

### Kiểm thử failover và phục hồi

Phạm vi nên mô tả:

- Thành phần hoặc vùng chính bị mất khả năng phục vụ.
- Thành phần dự phòng và cơ chế chuyển vai trò.
- Phạm vi dữ liệu được sao chép.
- Cách đo thời điểm bắt đầu và kết thúc RTO.
- Cách đo lượng dữ liệu có thể mất theo RPO.
- Hành trình nghiệp vụ dùng để xác minh phục hồi.
- Điều kiện failback và đối soát dữ liệu sau chuyển đổi.

Nếu không thử failback, hãy ghi đó là phần ngoài phạm vi. Kết quả failover thành công không tự chứng minh quá trình quay về vùng chính an toàn.

## 6. Xác định ngoài phạm vi và lý do loại trừ

Ngoài phạm vi (out of scope) là những thành phần, tình huống hoặc thuộc tính không được đánh giá trong lần thử hiện tại. Việc loại trừ có thể hợp lý vì giới hạn môi trường, quyền truy cập, chi phí hoặc mục tiêu của bài thử, nhưng phải công khai.

Ví dụ:

- Không kiểm thử nhà cung cấp thanh toán thật; dùng mock để kiểm soát timeout và response.
- Không tạo mất vùng sản xuất; chỉ mô phỏng failover trong staging.
- Không đánh giá bảo mật xâm nhập vì đây là bài kiểm thử độ tin cậy.
- Không chạy đủ chu kỳ backup hàng tuần trong bài soak test kéo dài một ngày.
- Không thử dữ liệu lớn nhất vì môi trường staging chưa có dung lượng tương ứng.
- Không kiểm tra mọi tenant; chỉ chọn nhóm đại diện theo chính sách dữ liệu thử.

Mỗi mục ngoài phạm vi cần có:

1. Thành phần hoặc tình huống bị loại.
2. Lý do.
3. Yêu cầu hoặc rủi ro có thể bị ảnh hưởng.
4. Bằng chứng thay thế nếu có.
5. Việc cần làm để kiểm chứng sau này.

Không nên ghi “không áp dụng” nếu thực tế là “chưa có điều kiện để kiểm tra”. Hai trường hợp có ý nghĩa khác nhau. Nếu chưa thử vì thiếu môi trường, đó là khoảng trống bằng chứng và có thể trở thành rủi ro còn lại.

### Mẫu bảng phạm vi

| Nội dung | Trạng thái | Lý do hoặc điều kiện | Ảnh hưởng tới kết luận |
|---|---|---|---|
| API tạo đơn | Trong phạm vi | Hành trình trọng yếu | Có thể kết luận theo SLI đã định nghĩa |
| Database chính | Trong phạm vi | Được dùng trực tiếp trong test | Có thể đánh giá hành vi ở tải và fault đã thử |
| Cổng thanh toán thật | Ngoài phạm vi | Dùng mock có cấu hình | Chưa chứng minh hành vi của nhà cung cấp thật |
| Failback liên vùng | Chưa kiểm thử | Thiếu môi trường thứ hai tương đương | Còn rủi ro khi quay về vùng chính |
| Dữ liệu sản xuất | Ngoài phạm vi | Chính sách bảo vệ dữ liệu | Phân bố dữ liệu thử có thể khác thực tế |

## 7. Liên kết giả định và phạm vi với SLI/SLO

Một SLI chỉ có ý nghĩa trong phạm vi mà nó đo. Khi ghi phạm vi, cần xác định đơn vị đo và mẫu số.

Ví dụ với SLI request:

\[
\text{Success ratio} =
\frac{\text{Good requests}}{\text{Eligible requests}} \times 100\%
\]

Phạm vi cần nói rõ request nào là eligible, lỗi nào được tính là bad, cửa sổ đo bao lâu và điểm đo nằm ở đâu. Nếu gateway, ứng dụng và client có cách phân loại khác nhau, kết quả có thể không tương đương.

Với task nền, phải xác định cohort, deadline và cách xử lý task chưa hoàn tất. Với user journey, phải định nghĩa điểm bắt đầu, kết quả cuối và điều kiện loại trừ. Không được dùng số request làm mẫu số cho một SLO ở cấp hành trình.

### Bảng truy vết

| Yêu cầu/SLI | Giả định liên quan | Phạm vi thử | Bằng chứng | Giới hạn |
|---|---|---|---|---|
| REL-01: tỷ lệ request thành công | Workload đại diện | API tạo đơn, tải mục tiêu | Metric success/error, trace | Chưa bao phủ mọi endpoint |
| REL-02: task hoàn tất đúng hạn | Worker và queue cùng cấu hình mục tiêu | Pipeline xử lý đơn | Task state, queue age, completion time | Mock một phụ thuộc ngoài |
| REL-03: không tạo đơn trùng | Idempotency store sẵn sàng | Retry và redelivery | Order ID, payment reference, audit log | Chưa thử mất dữ liệu đồng thời ở store |
| REL-04: phục hồi theo RTO/RPO | Replica có độ trễ trong ngưỡng giả định | Failover vùng thử | Timeline, giao dịch đối soát | Chưa kiểm tra failback |

Bảng này giúp người đánh giá thấy mối quan hệ giữa điều kiện, phép thử và giới hạn. Nếu một SLI không có bằng chứng hoặc giả định quan trọng chưa xác minh, phải ghi điều đó vào kết luận.

## 8. Đánh giá rủi ro còn lại sau kiểm thử

Rủi ro còn lại (residual risk) là rủi ro vẫn tồn tại sau khi các biện pháp kiểm soát và hoạt động kiểm thử đã được thực hiện. Một test case đạt không có nghĩa rủi ro bằng không. Nó chỉ cung cấp bằng chứng rằng hành vi đã đáp ứng tiêu chí trong phạm vi, điều kiện và thời gian cụ thể.

Ví dụ, một bài failover trong staging có thể đạt RTO 10 phút, nhưng hệ thống vẫn còn rủi ro nếu:

- Môi trường sản xuất có nhiều dữ liệu hơn.
- Replication lag trong giờ cao điểm lớn hơn.
- Nhà cung cấp mạng hoặc DNS chưa được thử.
- Failback chưa được diễn tập.
- Một vùng dự phòng dùng cấu hình khác.
- Bài kiểm thử chỉ chạy một lần và chưa bao phủ các trạng thái giao dịch đang xử lý.

### Các nguồn rủi ro còn lại

- **Khoảng trống phạm vi:** thành phần, vùng, tenant hoặc luồng nghiệp vụ chưa được thử.
- **Khoảng trống môi trường:** staging khác sản xuất về tài nguyên, topology, dữ liệu hoặc cấu hình.
- **Khoảng trống thời gian:** chưa chạy đủ lâu để phát hiện lỗi tích lũy hoặc chu kỳ định kỳ.
- **Khoảng trống fault:** chưa thử tổ hợp lỗi, lỗi hiếm hoặc lỗi ở ranh giới giao dịch.
- **Khoảng trống dữ liệu:** chưa kiểm tra kích thước, phân bố, tính mới hoặc tính nhất quán của dữ liệu đại diện.
- **Khoảng trống quan sát:** thiếu metric, log, trace hoặc khả năng đối soát.
- **Khoảng trống vận hành:** chưa thử cảnh báo, runbook, phân công trách nhiệm hoặc quy trình phục hồi.
- **Khoảng trống phụ thuộc:** nhà cung cấp, dịch vụ ngoài hoặc hạ tầng dùng chung chưa được đánh giá.

### Đánh giá khả năng xảy ra và tác động

Có thể dùng ma trận định tính để ưu tiên. Mức độ phải dựa trên bằng chứng, lịch sử sự cố, đặc tính kiến trúc và mức quan trọng của nghiệp vụ.

| Khả năng xảy ra | Tác động | Ưu tiên xem xét |
|---|---|---|
| Thấp | Thấp | Theo dõi theo chu kỳ |
| Thấp | Cao | Xem xét biện pháp giảm thiểu hoặc diễn tập bổ sung |
| Cao | Thấp | Tự động hóa phát hiện và xử lý |
| Cao | Cao | Ưu tiên xử lý trước khi chấp nhận rủi ro |

Không nên chỉ nhân hai điểm số rồi coi đó là kết luận khách quan. Hãy ghi lý do xếp mức, dữ liệu hỗ trợ và độ tin cậy của đánh giá. Một rủi ro ít xảy ra nhưng có thể gây mất dữ liệu không thể phục hồi vẫn có thể cần ưu tiên cao.

## 9. Sổ đăng ký rủi ro và kế hoạch xử lý

Mỗi rủi ro cần có chủ sở hữu, trạng thái và hành động tiếp theo. Tránh các mục chung chung như “có thể database lỗi”. Hãy viết theo cấu trúc:

> Do **[nguyên nhân hoặc điều kiện]**, **[sự kiện không mong muốn]** có thể xảy ra, dẫn đến **[hậu quả nghiệp vụ]**. Bằng chứng hiện tại là **[kết quả hoặc khoảng trống]**. Hành động tiếp theo là **[giảm thiểu, kiểm chứng hoặc chấp nhận]**.

### Mẫu risk register

| ID | Rủi ro còn lại | Bằng chứng/ khoảng trống | Mức ưu tiên | Chủ sở hữu | Hành động |
|---|---|---|---|---|---|
| RSK-01 | Failback có thể làm gián đoạn giao dịch mới | Chỉ thử failover một chiều | Cao | SRE | Lập diễn tập failback có đối soát |
| RSK-02 | Tải sản xuất có thể vượt workload thử | Chưa có dữ liệu giờ cao điểm mới | Trung bình | Performance team | Cập nhật workload từ số liệu đã tổng hợp |
| RSK-03 | Replica lag có thể vượt RPO trong giờ tải cao | Chỉ đo ở tải bình thường | Cao | Database owner | Đo replication lag dưới tải ghi đỉnh |
| RSK-04 | Cảnh báo backlog có thể phát hiện muộn | Chưa kiểm tra ngưỡng và thời gian gửi cảnh báo | Trung bình | Operations | Diễn tập queue tăng và xác minh alert |

Các lựa chọn xử lý thường gồm:

- **Giảm thiểu:** thay đổi kiến trúc, cấu hình, năng lực hoặc quy trình để giảm khả năng/tác động.
- **Tránh:** loại bỏ hoạt động hoặc thiết kế tạo ra rủi ro.
- **Chuyển giao/chia sẻ:** dùng hợp đồng, nhà cung cấp hoặc cơ chế bảo hiểm phù hợp; trách nhiệm vận hành kỹ thuật vẫn cần được xác định.
- **Chấp nhận:** chủ sở hữu có thẩm quyền chấp nhận rủi ro còn lại với lý do, phạm vi và thời hạn xem xét.

Chấp nhận rủi ro phải là quyết định có người chịu trách nhiệm. Người viết test report không nên tự quyết định chấp nhận một rủi ro nghiệp vụ lớn chỉ vì test case đã hoàn tất.

### Khi nào cần chạy bổ sung?

Cần cân nhắc mở rộng kiểm thử nếu:

- Giả định quan trọng bị bác bỏ.
- Một tiêu chí đạt chỉ nhờ điều kiện thuận lợi không đại diện.
- Kết quả giữa các lần chạy biến động lớn.
- Có sai lệch dữ liệu chưa được giải thích.
- Một phụ thuộc quan trọng chưa được thử hoặc chỉ được mock.
- Không thu thập đủ bằng chứng để đánh giá SLI/SLO.
- RTO/RPO chưa được đo bằng hành trình nghiệp vụ thật.
- Một lỗi được phát hiện nhưng chưa kiểm tra hành vi phục hồi.

Nếu không thể chạy bổ sung ngay, ghi rõ rủi ro, mức ảnh hưởng, chủ sở hữu và điều kiện cần hoàn thành trước khi đưa ra quyết định tiếp theo.

## 10. Kết luận kiểm thử phải phản ánh đúng bằng chứng

Một báo cáo tốt không chỉ ghi PASS/FAIL. Nó phải giải thích kết quả áp dụng cho phạm vi nào, dựa trên giả định gì và còn khoảng trống nào.

Cấu trúc kết luận có thể gồm:

1. **Mục tiêu:** yêu cầu và SLI/SLO được kiểm tra.
2. **Phạm vi:** thành phần, hành trình, dữ liệu, tải, môi trường và fault.
3. **Giả định:** các điều kiện đã xác minh và chưa xác minh.
4. **Phương pháp:** công cụ, cấu hình, thời lượng và cách thực hiện.
5. **Kết quả:** số liệu, ngưỡng, lỗi quan sát được và trạng thái đạt/rớt.
6. **Ngoài phạm vi:** những điều không được kiểm tra và lý do.
7. **Rủi ro còn lại:** mức ưu tiên, tác động, chủ sở hữu và hành động.
8. **Giới hạn kết luận:** điều gì chưa thể khẳng định từ bằng chứng hiện có.

### Ví dụ kết luận có giới hạn

“Trong môi trường staging với hai instance ứng dụng, một database primary và một replica, bài kiểm thử đã tạo tải 300 request/giây trong 30 phút và dừng một instance. Tỷ lệ request thành công và p95 latency đáp ứng ngưỡng đã định; traffic được chuyển sang instance còn lại. Bài thử chưa đánh giá failover database, failback liên vùng và tải ghi tối đa. Workload sử dụng dữ liệu tổng hợp có phân bố gần với mẫu đã được cung cấp, nhưng dung lượng dữ liệu chưa đạt quy mô sản xuất. Do đó, kết quả xác nhận hành vi chuyển instance trong điều kiện đã thử; chưa đủ bằng chứng để kết luận toàn bộ hệ thống đáp ứng mọi mục tiêu phục hồi.”

Cách viết này cho phép người đọc hiểu giá trị của kết quả mà không mở rộng kết luận vượt quá phạm vi thử nghiệm.

## 11. Quản lý thay đổi giả định và phạm vi

Giả định, cấu hình và phạm vi có thể thay đổi trong quá trình thực hiện. Mỗi thay đổi có thể làm kết quả trước đó mất tính so sánh.

Ví dụ:

- Workload tăng từ 300 lên 500 request/giây.
- Thay mock thanh toán bằng sandbox của nhà cung cấp.
- Tăng số worker hoặc thay đổi retry policy.
- Thêm một vùng dự phòng.
- Thay schema hoặc phiên bản database.
- Kéo dài thời lượng soak test để bao phủ tác vụ định kỳ.

Khi thay đổi, cần ghi:

- Điều gì thay đổi và vì sao.
- Thời điểm và người phê duyệt.
- Yêu cầu, SLI và test case bị ảnh hưởng.
- Kết quả cũ còn dùng được cho phạm vi nào.
- Có cần chạy lại baseline hoặc toàn bộ test không.

Không nên âm thầm sửa workload hoặc ngưỡng sau khi thấy kết quả không đạt. Nếu ngưỡng được điều chỉnh, phải có lý do nghiệp vụ, phê duyệt và lưu phiên bản tiêu chí để người đánh giá biết phép thử đang được so sánh với mục tiêu nào.

## 12. Checklist trước khi kết luận và bàn giao

- [ ] Mục tiêu nghiệp vụ và SLI/SLO cần xác minh đã được nêu.
- [ ] Giả định có mã định danh, trạng thái xác minh và bằng chứng.
- [ ] Ràng buộc và điều kiện an toàn của phép thử được ghi rõ.
- [ ] Phạm vi chức năng, thành phần, dữ liệu, tải, thời gian và môi trường được xác định.
- [ ] Thành phần mô phỏng, thành phần ngoài phạm vi và lý do loại trừ được công khai.
- [ ] Baseline và cấu hình lần chạy có thể truy nguyên.
- [ ] Điều kiện fault injection, failover và phục hồi được ghi lại.
- [ ] Tiêu chí đạt/rớt và nguồn bằng chứng được định nghĩa trước khi chạy.
- [ ] Rủi ro còn lại được mô tả theo nguyên nhân, sự kiện và tác động.
- [ ] Mỗi rủi ro có mức ưu tiên, chủ sở hữu và hành động tiếp theo.
- [ ] Các giả định bị bác bỏ hoặc thay đổi đã được đánh giá ảnh hưởng.
- [ ] Kết luận chỉ khẳng định điều mà bằng chứng thực sự hỗ trợ.
- [ ] Những khoảng trống cần thử bổ sung được gắn với thời hạn hoặc điều kiện quyết định.

Ghi giả định, phạm vi và rủi ro còn lại là một phần của kỹ thuật kiểm thử độ tin cậy. Chúng giúp nhóm biết kết quả đang chứng minh điều gì, điều gì vẫn chưa được chứng minh và ai cần xử lý khoảng trống tiếp theo. Khi các thông tin này được duy trì cùng test case và bằng chứng, quyết định về SLO, failover, phục hồi và phát hành có cơ sở rõ ràng hơn.
