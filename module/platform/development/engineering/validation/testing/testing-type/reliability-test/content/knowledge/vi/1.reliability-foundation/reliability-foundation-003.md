# Phân biệt reliability, availability, resilience và recoverability

Trong kiểm thử độ tin cậy (*reliability testing*), bốn khái niệm **reliability**, **availability**, **resilience** và **recoverability** thường xuất hiện cùng nhau nhưng trả lời những câu hỏi khác nhau. Nếu dùng chúng thay thế cho nhau, nhóm kiểm thử có thể kết luận hệ thống “đạt độ tin cậy” chỉ vì dịch vụ vẫn phản hồi, trong khi dữ liệu đã mất, thời gian gián đoạn vượt mục tiêu hoặc hệ thống không thể phục hồi sau sự cố lớn.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào mục tiêu SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và xác minh khả năng phục hồi theo RTO/RPO. Mục tiêu là giúp người kiểm thử chọn đúng tín hiệu, thiết kế đúng tình huống lỗi và thu thập bằng chứng đủ để đánh giá từng thuộc tính.

## 1. Bốn khái niệm trả lời bốn câu hỏi

### Reliability — độ tin cậy

**Reliability** mô tả khả năng hệ thống thực hiện đúng chức năng đã cam kết trong những điều kiện và khoảng thời gian xác định. Câu hỏi trọng tâm là: *Khi người dùng hoặc hệ thống khác sử dụng dịch vụ, chức năng có hoạt động đúng và ổn định như mong đợi không?*

Một hệ thống đáng tin cậy phải làm đúng nhiều hơn việc trả về mã HTTP thành công. Nó cần trả đúng kết quả, giữ đúng trạng thái, không làm mất hoặc nhân đôi giao dịch và đáp ứng các giới hạn hiệu năng đã công bố. Ví dụ, API tạo đơn hàng trả `200 OK` nhưng tạo hai đơn cho cùng một yêu cầu có thể vẫn “sẵn sàng” về mặt kết nối, song đã vi phạm độ tin cậy của chức năng.

Reliability được đánh giá theo chức năng, điều kiện vận hành và khoảng thời gian cụ thể. Vì vậy, một kết luận như “hệ thống có reliability cao” cần đi kèm phạm vi: chức năng nào, tải nào, điều kiện phụ thuộc nào và quan sát trong bao lâu.

### Availability — tính sẵn sàng

**Availability** cho biết dịch vụ có thể được sử dụng khi cần hay không. Câu hỏi trọng tâm là: *Trong khoảng thời gian đo, người dùng có thể truy cập và hoàn thành yêu cầu hợp lệ không?*

Một cách tính phổ biến là:

\[
Availability = \frac{\text{Thời gian dịch vụ đáp ứng tiêu chí sẵn sàng}}{\text{Tổng thời gian được đo}} \times 100\%
\]

Trong thực tế, tiêu chí “đáp ứng” phải được định nghĩa bằng SLI. Chẳng hạn, một request chỉ được tính là thành công khi hoàn tất trong giới hạn độ trễ và trả về kết quả hợp lệ. Chỉ kiểm tra tiến trình còn chạy hoặc cổng TCP còn mở sẽ đánh giá availability quá lạc quan.

Với mô hình hệ thống có thời gian hoạt động trung bình giữa các lần hỏng (MTBF) và thời gian sửa chữa trung bình (MTTR), có thể ước tính availability ở trạng thái ổn định bằng:

\[
Availability \approx \frac{MTBF}{MTBF + MTTR}
\]

Công thức này là mô hình đơn giản cho hệ thống có thể sửa chữa; nó không thay thế SLI thực tế của dịch vụ. Cần thống nhất cách tính cửa sổ đo, thời gian bảo trì được loại trừ hay không và thế nào là một lần gián đoạn.

Ví dụ, trong một tháng giả định có 30 ngày, SLO availability 99,9% tương ứng ngân sách gián đoạn khoảng 43,2 phút. Đây là ngân sách theo cửa sổ đo, không phải lời hứa rằng mỗi sự cố riêng lẻ chỉ được kéo dài 43,2 phút.

### Resilience — khả năng chống chịu

**Resilience** là khả năng hệ thống hấp thụ tác động của sự cố, tiếp tục cung cấp chức năng ở mức chấp nhận được, thích nghi hoặc chuyển sang phương án dự phòng, rồi trở lại trạng thái vận hành bình thường. Câu hỏi trọng tâm là: *Khi một thành phần gặp lỗi hoặc tải vượt dự kiến, hệ thống kiểm soát ảnh hưởng như thế nào?*

Resilience thường thể hiện qua các hành vi như:

- Cô lập lỗi ở một thành phần để lỗi không lan sang các dịch vụ khác.
- Giảm chất lượng có kiểm soát (*graceful degradation*), ví dụ tạm ẩn đề xuất sản phẩm nhưng vẫn cho phép thanh toán.
- Dùng timeout, retry có giới hạn, circuit breaker và backpressure để tránh làm sự cố nặng thêm.
- Chuyển lưu lượng sang instance hoặc vùng dự phòng khi thành phần chính không còn phục vụ được.
- Khôi phục hoạt động sau khi nguyên nhân gây lỗi được loại bỏ.

Một hệ thống có thể duy trì availability nhờ failover, dù một node thường xuyên hỏng. Khả năng duy trì dịch vụ trong lúc node hỏng là bằng chứng về resilience; tần suất lỗi của node vẫn là vấn đề reliability cần điều tra. Do đó, cần đo cả mức dịch vụ người dùng nhận được lẫn trạng thái các thành phần bên dưới.

### Recoverability — khả năng khôi phục

**Recoverability** là khả năng đưa dịch vụ và dữ liệu trở lại trạng thái có thể sử dụng sau sự cố nghiêm trọng, chẳng hạn mất node dữ liệu, lỗi triển khai diện rộng, hỏng vùng triển khai hoặc mất dữ liệu. Câu hỏi trọng tâm là: *Sau sự cố, nhóm có thể khôi phục dịch vụ và dữ liệu trong giới hạn đã cam kết không?*

Hai mục tiêu thường dùng để đánh giá recoverability là:

- **RTO (Recovery Time Objective):** khoảng thời gian gián đoạn tối đa mà tổ chức chấp nhận trước khi dịch vụ phải được khôi phục. RTO được tính từ mốc bắt đầu sự cố theo quy ước của kế hoạch khôi phục đến khi dịch vụ đạt tiêu chí phục hồi đã định.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, biểu diễn bằng khoảng thời gian dữ liệu. Ví dụ, RPO 5 phút nghĩa là điểm dữ liệu khôi phục phải nằm trong phạm vi không quá 5 phút trước thời điểm sự cố, theo cách đo đã thống nhất.

Ví dụ, dịch vụ đặt RTO 60 phút và RPO 5 phút. Bài kiểm thử phải chứng minh dịch vụ hoạt động lại trong tối đa 60 phút và dữ liệu sau khôi phục không thiếu quá 5 phút giao dịch theo mốc tham chiếu. Việc máy chủ khởi động lại thành công chưa đủ chứng minh hai mục tiêu này đạt.

## 2. So sánh và mối quan hệ giữa chúng

| Khái niệm | Câu hỏi chính | Bằng chứng thường dùng |
|---|---|---|
| Reliability | Chức năng có hoạt động đúng và ổn định theo điều kiện đã nêu không? | Tỷ lệ giao dịch đúng, lỗi chức năng, tính toàn vẹn dữ liệu, độ trễ và kết quả theo thời gian |
| Availability | Dịch vụ có sử dụng được khi cần không? | Availability SLI, tỷ lệ request thành công, thời lượng và tần suất gián đoạn |
| Resilience | Hệ thống ứng phó thế nào khi có lỗi hoặc quá tải? | Mức suy giảm dịch vụ, phạm vi ảnh hưởng, thời gian failover, khả năng cô lập lỗi và phục hồi |
| Recoverability | Dịch vụ và dữ liệu được khôi phục trong giới hạn nào? | Thời gian phục hồi thực tế, điểm dữ liệu phục hồi, log backup/restore và kết quả đối soát |

Có thể xem availability là một thuộc tính quan trọng của trải nghiệm reliability, còn resilience mô tả cách hệ thống chịu đựng và xử lý gián đoạn. Recoverability tập trung vào việc khôi phục sau khi sự cố đã làm suy giảm hoặc mất khả năng phục vụ. Bốn thuộc tính liên quan chặt chẽ nhưng không thể suy ra hoàn toàn từ nhau.

Ví dụ: một cụm cơ sở dữ liệu có hai node. Node chính hỏng và node dự phòng tiếp quản sau 20 giây. Nếu ứng dụng vẫn đáp ứng SLO trong giới hạn cho phép, đây là bằng chứng tốt về resilience và availability. Nếu một số giao dịch đã xác nhận bị mất sau khi chuyển đổi, reliability và tính toàn vẹn dữ liệu chưa đạt. Nếu cụm không thể khôi phục từ backup trong RTO, recoverability cũng chưa đạt.

## 3. Dùng SLI và SLO để biến mục tiêu thành phép đo

Để kiểm thử có thể đưa ra kết luận kiểm chứng được, nhóm cần chuyển yêu cầu chất lượng thành **SLI** và **SLO**:

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh dịch vụ mà người dùng quan tâm, ví dụ tỷ lệ request hợp lệ hoàn tất thành công, độ trễ p95 hoặc tỷ lệ giao dịch được ghi nhận chính xác.
- **SLO (Service Level Objective):** mục tiêu định lượng cho một SLI trong một cửa sổ thời gian, ví dụ 99,9% request đọc hoàn tất thành công trong 28 ngày.
- **SLA (Service Level Agreement):** cam kết dịch vụ với khách hàng hoặc bên liên quan, có thể gắn với trách nhiệm và chế tài. SLO thường là mục tiêu vận hành nội bộ để giúp đạt cam kết đó.

Một số SLI hữu ích trong kiểm thử độ tin cậy:

| Khía cạnh | Ví dụ SLI | Cần kiểm tra điều gì |
|---|---|---|
| Availability | Request hợp lệ hoàn tất thành công / tổng request hợp lệ | Có tính cả timeout, lỗi phụ thuộc và phản hồi sai định dạng không? |
| Latency | Tỷ lệ request hoàn tất dưới ngưỡng hoặc p95/p99 | Độ trễ có tăng dần khi tải kéo dài hoặc khi retry không? |
| Correctness | Tỷ lệ kết quả khớp với kết quả kỳ vọng | Mã thành công có đi kèm dữ liệu đúng và trạng thái đúng không? |
| Durability | Tỷ lệ bản ghi đã xác nhận vẫn tồn tại sau lỗi và khôi phục | Dữ liệu có bị mất, nhân đôi hoặc hỏng sau failover/restore không? |
| Recovery | Thời gian phục hồi và độ cũ của điểm dữ liệu phục hồi | RTO/RPO thực tế có nằm trong mục tiêu không? |

SLI phải có nguồn dữ liệu, cách lọc request, cửa sổ đo và quy tắc xử lý ngoại lệ rõ ràng. Ví dụ, nếu loại bỏ mọi request timeout khỏi mẫu số, tỷ lệ thành công có thể trông rất cao dù người dùng đang gặp lỗi. Nhóm kiểm thử cần thống nhất cách tính trước khi chạy thử nghiệm.

## 4. Thiết kế kiểm thử cho từng thuộc tính

Một chương trình reliability testing nên kết hợp nhiều kiểu thử nghiệm. Mỗi kiểu cung cấp bằng chứng khác nhau; một lần chạy tải thành công không thể thay thế thử nghiệm phục hồi dữ liệu.

### 4.1. Kiểm thử chạy dài hạn (soak hoặc endurance test)

Kiểm thử chạy dài hạn giữ hệ thống dưới tải ổn định hoặc tải biến thiên trong một khoảng thời gian đủ dài để bộc lộ vấn đề tích lũy. Thời lượng cần dựa trên chu kỳ sử dụng, rủi ro và khả năng môi trường; không có một mốc giờ cố định phù hợp cho mọi hệ thống.

Theo dõi các tín hiệu sau trong toàn bộ lần chạy:

- CPU, bộ nhớ, garbage collection, thread, file handle và connection pool.
- Độ dài hàng đợi, consumer lag, số lần retry, timeout và circuit breaker mở.
- Dung lượng đĩa, tốc độ tăng log, cache hit rate và độ trễ truy cập dữ liệu.
- Tỷ lệ lỗi, latency p95/p99, số giao dịch thành công và tính đúng đắn của dữ liệu.

Điểm cần tìm là xu hướng bất thường theo thời gian: bộ nhớ tăng liên tục dù tải không đổi, hàng đợi không thể thoát, connection pool cạn dần, latency tăng sau mỗi chu kỳ hoặc số bản ghi sai lệch tích lũy. Báo cáo cần so sánh đầu, giữa và cuối lần chạy, đồng thời ghi lại mọi lần thay đổi cấu hình hoặc tải.

Soak test giúp phát hiện rò rỉ tài nguyên và suy giảm dần, nhưng không chứng minh hệ thống sẽ chịu được mọi sự cố hiếm gặp. Cần kết hợp với fault injection, failover và phục hồi.

### 4.2. Fault injection — chủ động tạo lỗi có kiểm soát

Fault injection đưa một lỗi có chủ đích vào thành phần hoặc đường truyền để quan sát phản ứng của hệ thống. Trước khi chạy, nhóm cần nêu giả thuyết rõ ràng, ví dụ: “Khi dịch vụ định danh chậm 2 giây, API tạo đơn vẫn trả kết quả trong giới hạn SLO hoặc từ chối có kiểm soát; hàng đợi không tăng vô hạn.”

Các lỗi có thể mô phỏng gồm:

- Phụ thuộc trả lỗi 5xx, timeout, phản hồi chậm hoặc ngắt kết nối.
- DNS phân giải lỗi, mạng mất gói hoặc kết nối giữa hai vùng bị gián đoạn.
- Cơ sở dữ liệu từ chối kết nối, tăng độ trễ truy vấn hoặc giới hạn số connection.
- Dịch vụ xử lý nền dừng tiêu thụ message, khiến hàng đợi tăng.
- Một instance bị dừng hoặc không còn nhận lưu lượng.

Đánh giá cả phản ứng tức thời và ảnh hưởng dây chuyền. Retry có giới hạn và backoff có thể giúp một lỗi ngắn tự phục hồi; retry đồng loạt, không giới hạn có thể tạo retry storm và làm dịch vụ phụ thuộc quá tải hơn. Circuit breaker, timeout và bulkhead cần được xác minh qua metric, log và trace, không chỉ qua cấu hình.

Thử nghiệm phải có giới hạn phạm vi, điều kiện dừng và cách hoàn tác. Bắt đầu trong môi trường kiểm thử tương đồng với sản xuất; nếu thử trên môi trường thật, cần cơ chế kiểm soát tác động đã được phê duyệt và giám sát liên tục.

### 4.3. Kiểm thử quá tải và suy giảm có kiểm soát

Tăng tải theo nhiều hình dạng để quan sát giới hạn hệ thống:

1. **Tải tăng dần:** xác định điểm mà latency, error rate hoặc hàng đợi bắt đầu vượt ngưỡng.
2. **Tải đột biến (spike):** kiểm tra khả năng hấp thụ một lượng request tăng nhanh.
3. **Tải duy trì trên mức thông thường:** quan sát backpressure, giới hạn tài nguyên và khả năng phục hồi khi tải giảm.
4. **Tải không đồng đều:** tạo một tenant, endpoint hoặc dependency có lưu lượng lớn để kiểm tra khả năng cô lập ảnh hưởng.

Hệ thống có resilience tốt thường giới hạn mức suy giảm: từ chối request vượt khả năng bằng phản hồi phù hợp, ưu tiên chức năng cốt lõi, giữ hàng đợi trong giới hạn và không làm hỏng dữ liệu. Kiểm thử cũng cần xác minh khi tải trở lại bình thường, hàng đợi có giảm, latency có hồi phục và tài nguyên có trở về mức ổn định hay không.

### 4.4. Kiểm thử failover

Failover xác minh hệ thống chuyển sang thành phần dự phòng khi thành phần đang hoạt động gặp lỗi. Các tình huống thường gặp là mất một application instance, node cơ sở dữ liệu chính, broker, hoặc một vùng triển khai.

Đo các mốc thời gian: thời điểm lỗi bắt đầu, thời điểm phát hiện, thời điểm bắt đầu chuyển đổi, thời điểm thành phần dự phòng nhận tải và thời điểm dịch vụ đạt lại tiêu chí SLI. Kiểm tra thêm:

- Lưu lượng có thực sự chuyển sang nơi dự phòng không và có bị định tuyến vòng lặp không?
- Có khoảng thời gian gián đoạn hoặc tăng lỗi vượt SLO không?
- Các phiên làm việc, giao dịch đang xử lý và message chưa xác nhận được xử lý thế nào?
- Có nguy cơ split-brain, hai node cùng nhận quyền ghi hoặc dữ liệu replica chưa đồng bộ không?
- Khi node cũ quay lại, nó có tham gia cụm an toàn và đồng bộ trước khi nhận ghi không?

Failover thành công chứng minh một đường chuyển đổi cụ thể hoạt động trong điều kiện đã thử. Nó không tự chứng minh quy trình khôi phục từ backup hoặc thảm họa toàn vùng đã đạt RTO/RPO.

### 4.5. Kiểm thử tính nhất quán và độ bền dữ liệu

Với các thao tác ghi, cần tạo dữ liệu kiểm thử có định danh duy nhất và lưu lại kết quả mong đợi ở nguồn đối chiếu độc lập. Sau khi gây lỗi, failover hoặc khôi phục, đối chiếu để tìm:

- Bản ghi đã xác nhận nhưng bị mất.
- Bản ghi bị tạo trùng do client retry hoặc message được phát lại.
- Trạng thái giao dịch không nhất quán giữa các dịch vụ.
- Đọc dữ liệu cũ từ replica sau khi hệ thống đã xác nhận ghi mới.
- Message sai thứ tự hoặc bị bỏ qua trong quá trình chuyển đổi.

Không nên chỉ đếm số dòng hoặc kiểm tra mã phản hồi. Với thao tác không thể lặp tùy ý như thanh toán hay tạo đơn, hãy kiểm tra idempotency key, mã giao dịch, tổng giá trị và trạng thái cuối cùng. Với hệ thống bất đồng bộ, cần xác định rõ mức nhất quán kỳ vọng và thời gian replica lag được chấp nhận.

### 4.6. Kiểm thử recoverability bằng backup và restore

Thực hiện quy trình khôi phục gần với hướng dẫn vận hành thực tế: chọn bản backup, khôi phục vào môi trường đích, áp dụng log hoặc dữ liệu tăng dần nếu có, đưa dịch vụ lên và xác minh dữ liệu. Ghi lại thời gian ở từng bước để xác định nút thắt.

Đo RTO từ mốc bắt đầu theo quy ước đã thống nhất đến khi các luồng nghiệp vụ quan trọng đạt tiêu chí phục hồi. Đo RPO bằng cách so sánh điểm dữ liệu mới nhất có thể khôi phục với mốc sự cố hoặc nguồn dữ liệu chuẩn. Cần tính cả thời gian phát hiện, ra quyết định, cấp phát hạ tầng, khôi phục dữ liệu, kiểm tra tính toàn vẹn và mở lại lưu lượng nếu các bước này nằm trong phạm vi RTO của tổ chức.

Một bản backup được tạo thành công chưa phải bằng chứng recoverability. Bằng chứng chỉ hoàn chỉnh khi bản backup được khôi phục, dữ liệu được kiểm tra và ứng dụng có thể thực hiện lại các luồng nghiệp vụ cần thiết.

## 5. Ma trận tình huống và bằng chứng cần thu thập

| Tình huống | Thuộc tính trọng tâm | Quan sát và tiêu chí cần xác minh |
|---|---|---|
| Dependency chậm hoặc trả lỗi | Resilience, reliability, availability | Timeout/retry có giới hạn; lỗi không lan rộng; SLI và latency nằm trong ngưỡng hoặc suy giảm theo quy tắc đã định |
| Tải tăng đột biến hoặc kéo dài | Reliability, availability, resilience | Điểm bão hòa, backpressure, tỷ lệ lỗi, latency, hàng đợi và khả năng hồi phục sau khi giảm tải |
| Mất node chính | Resilience, availability | Thời gian phát hiện và failover; lưu lượng sang node dự phòng; không split-brain; giao dịch được xử lý đúng |
| Replica chậm hoặc mất kết nối | Reliability, resilience, durability | Replica lag, đọc dữ liệu cũ, mất hoặc trùng bản ghi, hành vi khi chuyển quyền ghi |
| Khôi phục từ backup sau sự cố | Recoverability, reliability | RTO/RPO thực tế; log restore; đối soát dữ liệu; các luồng nghiệp vụ hoạt động lại |
| Dịch vụ chạy liên tục trong thời gian dài | Reliability, availability | Xu hướng tài nguyên, lỗi tích lũy, latency, queue lag và tính đúng đắn của dữ liệu |

Với mỗi lần chạy, lưu ít nhất: mục tiêu và SLO liên quan, phiên bản phần mềm/cấu hình, dữ liệu và hình dạng tải, mốc thời gian, thao tác gây lỗi, dashboard SLI, log/trace, cảnh báo, kết quả đối soát và kết luận đạt/không đạt. Nếu kết quả phụ thuộc một giả định hoặc giới hạn môi trường, ghi rõ giới hạn đó.

## 6. Quy trình thực hiện một bài kiểm thử độ tin cậy

1. **Xác định phạm vi nghiệp vụ:** chọn luồng quan trọng, phụ thuộc, dữ liệu và mức suy giảm người dùng có thể chấp nhận.
2. **Chốt mục tiêu đo:** xác định SLI/SLO, cửa sổ đo, ngưỡng latency, tiêu chí dữ liệu đúng, RTO và RPO nếu có.
3. **Thiết lập baseline:** chạy luồng bình thường để ghi nhận latency, throughput, error rate, tài nguyên và trạng thái dữ liệu.
4. **Nêu giả thuyết và thiết kế lỗi:** chọn một lỗi hoặc tổ hợp lỗi có lý do; mô tả phản ứng mong đợi, phạm vi tác động và điều kiện dừng.
5. **Thực thi có kiểm soát:** ghi lại mốc thời gian, tải, cấu hình, tín hiệu quan sát và mọi thay đổi trong quá trình chạy.
6. **Khôi phục và đối soát:** loại bỏ lỗi, xác minh hệ thống ổn định lại, kiểm tra giao dịch và dữ liệu trước khi kết thúc.
7. **Đánh giá bằng bằng chứng:** so sánh kết quả với SLO/RTO/RPO, chỉ ra khoảng cách, nguyên nhân và rủi ro còn lại.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn luồng nghiệp vụ và phạm vi] --> B[Định nghĩa SLI, SLO, RTO, RPO]
    B --> C[Đo baseline]
    C --> D[Thiết kế tình huống và điều kiện dừng]
    D --> E[Chạy soak, tải, fault injection hoặc failover]
    E --> F[Khôi phục hệ thống và đối soát dữ liệu]
    F --> G[So sánh bằng chứng với mục tiêu]
    G --> H[Đạt: lưu bằng chứng / Không đạt: ghi nhận khoảng cách]
```

## 7. Ví dụ thực tế: kiểm thử dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng gọi ba phụ thuộc: dịch vụ thanh toán, kho dữ liệu và message broker. SLO của luồng tạo đơn yêu cầu 99,9% request hợp lệ hoàn tất thành công trong cửa sổ đo; độ trễ p95 dưới 800 ms. Quy trình khôi phục dữ liệu đặt RTO 60 phút và RPO 5 phút. Đây là các con số giả định để minh họa; dự án thực tế phải lấy mục tiêu đã được chủ sở hữu dịch vụ phê duyệt.

**Tình huống A — dịch vụ thanh toán chậm:** nhóm tăng độ trễ của dependency. Hệ thống cần timeout trong giới hạn, tránh retry vô hạn và trả trạng thái có thể xử lý lại an toàn. Kiểm tra đơn hàng không bị tạo trùng khi client gửi lại yêu cầu. Kết quả cho biết resilience và reliability của luồng tạo đơn.

**Tình huống B — broker ngừng tiêu thụ:** nhóm dừng consumer trong khi đơn hàng vẫn được tạo. Hàng đợi có thể tăng tạm thời nhưng phải có giới hạn cảnh báo và cơ chế backpressure phù hợp. Khi consumer hoạt động lại, message phải được xử lý hết mà không làm mất hoặc nhân đôi tác vụ. Kết quả phản ánh khả năng chịu lỗi phụ thuộc và tính đúng đắn dữ liệu.

**Tình huống C — node dữ liệu chính bị lỗi:** nhóm kích hoạt failover. Đo thời gian từ lúc node lỗi đến khi request đạt lại SLI, kiểm tra quyền ghi của node mới và đối chiếu mọi đơn đã xác nhận trước/sau chuyển đổi. Kết quả phản ánh resilience và availability; việc đạt failover không thay thế bài restore backup.

**Tình huống D — cần khôi phục sau mất dữ liệu:** nhóm thực hiện restore theo runbook trên môi trường kiểm thử. Ghi thời gian hoàn tất từng bước, xác định giao dịch mới nhất có thể khôi phục và chạy lại các truy vấn nghiệp vụ. Chỉ kết luận đạt khi thời gian nằm trong RTO, điểm dữ liệu nằm trong RPO và dữ liệu qua đối soát.

Qua bốn tình huống, nhóm có thể đưa ra kết luận tách biệt: luồng nghiệp vụ có thực hiện đúng không (reliability), người dùng có truy cập được không (availability), hệ thống ứng phó với lỗi thế nào (resilience), và có khôi phục được dịch vụ cùng dữ liệu sau sự cố nghiêm trọng không (recoverability).

## 8. Những kết luận sai thường gặp

- **“Máy chủ vẫn chạy nên dịch vụ có availability tốt.”** Tiến trình còn sống không đảm bảo request hoàn tất đúng hoặc đúng hạn. Hãy đo SLI từ góc nhìn người dùng.
- **“Failover thành công nghĩa là đã có disaster recovery.”** Failover chuyển sang thành phần dự phòng; disaster recovery có thể cần khôi phục hạ tầng và dữ liệu từ backup ở phạm vi lớn hơn.
- **“Không có lỗi HTTP nên reliability đạt.”** Phản hồi thành công vẫn có thể chứa kết quả sai, giao dịch trùng hoặc dữ liệu chưa được lưu bền vững.
- **“Backup chạy thành công nên RPO đạt.”** Phải restore và xác minh điểm dữ liệu có thể khôi phục; lịch chạy backup không chứng minh chất lượng bản backup.
- **“Một lần thử nghiệm đạt chứng minh hệ thống luôn tin cậy.”** Kết quả chỉ có giá trị trong điều kiện, tải, phiên bản, thời lượng và phạm vi lỗi đã thử. Cần lưu các giới hạn này trong báo cáo.

## 9. Tiêu chí kết thúc và cách báo cáo

Trước khi kết thúc, xác minh các điều kiện áp dụng cho tình huống:

- SLI được đo đúng cách và kết quả được so sánh với SLO đã thống nhất.
- Dịch vụ giữ được chức năng cốt lõi hoặc suy giảm theo hành vi đã thiết kế khi có lỗi.
- Thời gian phát hiện, chuyển đổi và phục hồi được ghi nhận bằng mốc thời gian có thể đối chiếu.
- Không có giao dịch đã xác nhận bị mất, nhân đôi hoặc sai trạng thái ngoài giới hạn chấp nhận.
- Bài restore chứng minh được RTO/RPO bằng dữ liệu và kết quả kiểm tra thực tế.
- Log, metric, trace, cấu hình, dữ liệu đối chiếu và các bước thực hiện đủ để người khác tái hiện hoặc kiểm tra kết luận.

Trong báo cáo, nêu rõ mục tiêu, điều kiện thử, kết quả đo, bằng chứng, sai lệch và giới hạn. Nếu không đạt, chỉ ra SLI hoặc mục tiêu RTO/RPO nào bị vi phạm, tác động tới người dùng/dữ liệu và bước tiếp theo cần xác minh. Không gộp mọi kết quả thành một nhãn “reliability pass”: availability tốt có thể cùng tồn tại với recoverability yếu, và một hệ thống phục hồi nhanh vẫn có thể thường xuyên tạo ra kết quả sai.

Khi phân biệt đúng bốn khái niệm, nhóm kiểm thử có thể xây dựng bộ kiểm thử cân bằng: đo hành vi bình thường trong thời gian dài, quan sát phản ứng khi phụ thuộc lỗi hoặc quá tải, xác minh failover và cuối cùng chứng minh dữ liệu cùng dịch vụ phục hồi trong giới hạn RTO/RPO. Đó là nền tảng để đánh giá độ tin cậy bằng bằng chứng vận hành có thể kiểm tra lại.
