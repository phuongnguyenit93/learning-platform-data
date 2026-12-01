# Xác định tiêu chí kết thúc và theo dõi sau phục hồi

Trong vận hành, một dịch vụ vừa hết báo động chưa chắc đã phục hồi hoàn toàn. Tỷ lệ lỗi có thể giảm sau khi rollback nhưng hàng đợi vẫn còn tồn đọng; độ trễ có thể trở lại bình thường khi lưu lượng thấp rồi tăng vọt khi đến giờ cao điểm; một phụ thuộc có thể tiếp tục chập chờn dù kiểm tra tổng thể đang xanh. Vì vậy, kết thúc sự cố cần dựa trên bằng chứng về trải nghiệm người dùng, các chỉ số dịch vụ và độ ổn định qua một khoảng thời gian phù hợp.

Bài học này thuộc chương **Ngữ cảnh và xử lý** của module **DEVOPS_ALERTING_STRATEGY**. Module tập trung thiết kế cảnh báo vận hành có thể hành động từ tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng; đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền cảnh báo. Trong phạm vi đó, tiêu chí kết thúc và theo dõi sau phục hồi là điểm nối giữa xử lý kỹ thuật, hệ thống cảnh báo và trách nhiệm vận hành.

## 1. Phân biệt khôi phục, theo dõi và kết thúc sự cố

Nên thống nhất trạng thái của sự cố để mọi người hiểu cùng một điều:

| Trạng thái | Ý nghĩa | Hành động chính |
|---|---|---|
| Đang ảnh hưởng | Người dùng hoặc luồng nghiệp vụ vẫn bị tác động | Giảm tác động, khôi phục dịch vụ, cập nhật tình hình |
| Đã khôi phục sơ bộ | Biện pháp xử lý đã làm các chỉ số chính cải thiện | Xác minh trên nhiều tín hiệu, kiểm tra các luồng liên quan |
| Đang theo dõi sau phục hồi | Các tiêu chí phục hồi ban đầu đạt, nhưng cần quan sát thêm để xác nhận ổn định | Theo dõi SLI, tải, hàng đợi, phụ thuộc và cảnh báo tái phát |
| Đã kết thúc | Đạt toàn bộ tiêu chí kết thúc đã thống nhất và có người xác nhận | Thông báo kết thúc, ghi nhận bằng chứng, chuyển phần việc còn lại sang theo dõi thường lệ |
| Đã đóng hồ sơ | Các cập nhật, tài liệu và công việc sau sự cố đã được ghi nhận | Hoàn tất biên bản, hành động khắc phục và rà soát |

“Đã khôi phục sơ bộ” không đồng nghĩa “đã kết thúc”. Cũng cần phân biệt kết thúc xử lý sự cố với đóng hồ sơ: dịch vụ có thể đã ổn định và đội trực được giải phóng, trong khi việc phân tích nguyên nhân gốc hoặc cải thiện dài hạn vẫn tiếp tục qua ticket riêng.

Trước khi áp dụng một thay đổi khẩn cấp, người chỉ huy sự cố và chủ dịch vụ nên xác định ai có quyền xác nhận kết thúc. Nếu chưa có quy ước, incident commander điều phối quyết định cùng service owner và đội trực đang phụ trách.

## 2. Xây dựng tiêu chí kết thúc có thể kiểm chứng

Một tiêu chí tốt phải đo được, có nguồn dữ liệu, có khoảng thời gian đánh giá và có người chịu trách nhiệm xác nhận. Tránh các mô tả chung chung như “hệ thống có vẻ ổn” hoặc “dashboard đã xanh”.

### 2.1. Tác động tới người dùng đã chấm dứt

Bắt đầu từ nghiệp vụ bị ảnh hưởng, không chỉ từ máy chủ hoặc container:

- Các hành trình quan trọng của người dùng hoàn thành được, chẳng hạn đăng nhập, tìm kiếm, thanh toán hoặc gửi yêu cầu.
- Tỷ lệ giao dịch thất bại và số người dùng bị ảnh hưởng đã trở về mức chấp nhận được.
- Không còn nhóm người dùng, khu vực, phiên bản ứng dụng hoặc loại yêu cầu cụ thể nào bị lỗi kéo dài.
- Các kiểm tra tổng hợp (synthetic checks) và kiểm tra từ góc nhìn người dùng thực tế cho kết quả phù hợp.

Một API trả mã HTTP 200 chưa chứng minh nghiệp vụ thành công. Ví dụ, API tạo đơn hàng có thể trả thành công nhưng bước ghi nhận thanh toán hoặc phát sự kiện sang hệ thống kho vẫn thất bại. Hãy kiểm tra toàn bộ hành trình và kết quả cuối cùng mà người dùng mong đợi.

### 2.2. Các SLI quan trọng đã trở về mục tiêu

Chọn SLI theo loại dịch vụ và hành trình quan trọng. Các tín hiệu thường dùng gồm:

| Nhóm tín hiệu | Câu hỏi cần trả lời | Ví dụ phép đo |
|---|---|---|
| Availability / success rate | Yêu cầu hợp lệ có thành công không? | Tỷ lệ yêu cầu thành công, tỷ lệ giao dịch hoàn tất |
| Latency | Người dùng có phải chờ quá lâu không? | p50, p95, p99 theo endpoint hoặc hành trình |
| Traffic | Hệ thống đã nhận đủ lưu lượng đại diện chưa? | Số yêu cầu mỗi giây, số phiên hoạt động |
| Errors | Lỗi còn xuất hiện ở đâu và với mức nào? | Tỷ lệ 5xx, lỗi nghiệp vụ, timeout |
| Saturation | Tài nguyên có còn gần giới hạn không? | CPU, bộ nhớ, connection pool, thread pool, dung lượng đĩa |
| Queue và xử lý nền | Công việc tồn đọng có được xử lý hết không? | Queue lag, độ tuổi thông điệp cũ nhất, tốc độ tiêu thụ |
| Dependency | Các hệ thống phụ thuộc có ổn định không? | Tỷ lệ lỗi và latency của database, cache, payment gateway |

Ưu tiên SLI gắn trực tiếp với SLO đã công bố. Nếu SLO là tỷ lệ thành công tối thiểu 99,9% trong cửa sổ 30 ngày, tiêu chí phục hồi nên xác nhận tỷ lệ thành công hiện tại đã đạt mức cần thiết trong cửa sổ ngắn phù hợp, đồng thời kiểm tra burn rate của error budget không còn ở mức báo động. Cửa sổ ngắn dùng để xác nhận tình trạng hiện tại; nó không thay thế cửa sổ SLO dài hạn.

Không nên kết luận chỉ từ một trung bình tổng hợp. Độ trễ p50 có thể tốt trong khi p99 vẫn rất xấu; tỷ lệ lỗi toàn hệ thống có thể thấp nhưng một endpoint quan trọng vẫn thất bại. Hãy phân tách theo endpoint, vùng triển khai, phiên bản, tenant hoặc phân khúc người dùng khi dữ liệu cho thấy có khác biệt.

### 2.3. Hệ thống đã ổn định đủ lâu

Một lần đo đạt ngưỡng chỉ là ảnh chụp tại một thời điểm. Cần một khoảng ổn định liên tục, gọi là thời gian quan sát sau phục hồi (recovery observation window).

Chọn khoảng này dựa trên:

- Tần suất và kiểu tái phát của lỗi. Sự cố liên quan đến tải đỉnh cần quan sát qua một giai đoạn có tải tương đương.
- Chu kỳ xử lý nền. Nếu job chạy mỗi giờ, cần kiểm tra ít nhất một chu kỳ phù hợp; nếu backlog cần nhiều giờ để tiêu thụ, không thể kết thúc ngay khi hàng đợi bắt đầu giảm.
- Thời gian lan truyền thay đổi. Cache, DNS, replica, autoscaling hoặc rollout có thể cần thời gian để hội tụ.
- Mức độ quan trọng và phạm vi ảnh hưởng. Luồng thanh toán, xác thực hoặc dữ liệu quan trọng thường cần bằng chứng chặt chẽ hơn.
- Lưu lượng mẫu. Khi lưu lượng quá thấp, tỷ lệ lỗi đẹp có thể không có ý nghĩa; cần synthetic check hoặc kiểm tra chủ động.

Không có một khoảng 15 hay 30 phút phù hợp cho mọi dịch vụ. Có thể dùng 30 phút làm ví dụ ban đầu cho API có lưu lượng liên tục, nhưng phải điều chỉnh theo hành vi hệ thống và rủi ro tái phát. Ghi rõ thời điểm bắt đầu, thời điểm kết thúc, các ngưỡng phải giữ ổn định và điều kiện làm khởi động lại khoảng quan sát.

### 2.4. Tồn đọng và tác động dây chuyền đã được xử lý

Sau khi dịch vụ chính hoạt động trở lại, kiểm tra các hậu quả còn sót:

- Hàng đợi đã về mức bình thường hoặc có kế hoạch xử lý backlog với tốc độ và thời hạn rõ ràng.
- Không còn tác vụ bị kẹt, giao dịch ở trạng thái trung gian hoặc dữ liệu cần đối soát.
- Retry không tạo ra tải khuếch đại hoặc giao dịch trùng lặp.
- Database replication lag, connection pool, cache hit rate và giới hạn tài nguyên đã ổn định.
- Các dịch vụ phụ thuộc và consumer đã xử lý được lưu lượng bình thường.
- Các thao tác thủ công, feature flag tạm thời, giới hạn lưu lượng hoặc thay đổi khẩn cấp đã được rà soát và có chủ sở hữu.

Nếu backlog chưa thể xử lý hết trước khi giải phóng đội trực, hãy ghi rõ mức tồn, tác động còn lại, người nhận trách nhiệm và ngưỡng sẽ kích hoạt lại sự cố. Không che giấu tác động còn tồn bằng cách chỉ theo dõi sức khỏe của thành phần vừa được sửa.

### 2.5. Biện pháp khắc phục đã được xác minh

Ghi lại thay đổi đã giúp khôi phục dịch vụ: rollback, cấu hình, bản vá, chuyển vùng, tăng tài nguyên hay biện pháp giảm tải. Xác minh:

1. Thay đổi thực sự được áp dụng trên đúng phạm vi.
2. Có bằng chứng trước và sau thay đổi trên các SLI liên quan.
3. Không tạo ra lỗi mới hoặc làm suy giảm một luồng khác.
4. Có phương án quay lại nếu dấu hiệu xấu xuất hiện.
5. Rủi ro còn lại và công việc dài hạn đã có chủ sở hữu.

Không cần đợi hoàn tất phân tích nguyên nhân gốc mới kết thúc một sự cố đã đáp ứng tiêu chí phục hồi. Tuy nhiên, giả thuyết nguyên nhân, bằng chứng hiện có và việc cần điều tra tiếp phải được ghi rõ.

## 3. Thiết kế thời gian theo dõi sau phục hồi

Thời gian theo dõi phải đủ để phát hiện kiểu tái phát có khả năng xảy ra. Có thể phân thành ba mức:

- **Theo dõi tăng cường:** ngay sau khi khôi phục; đội xử lý giữ dashboard và log liên quan, kiểm tra SLI thường xuyên, xác nhận các luồng nghiệp vụ.
- **Theo dõi có điều kiện:** khi các tín hiệu đã ổn định nhưng còn rủi ro như backlog, tải đỉnh, phụ thuộc chập chờn hoặc rollout chưa hoàn tất; quy định rõ ai theo dõi và khi nào bàn giao.
- **Theo dõi thường lệ:** sau khi đạt tiêu chí kết thúc; các cảnh báo chuẩn tiếp tục bảo vệ dịch vụ và các hành động hậu kiểm được quản lý bằng công việc riêng.

Mỗi mức cần có người phụ trách, thời hạn và điều kiện chuyển trạng thái. Không để chế độ theo dõi tăng cường kéo dài vô thời hạn. Nếu cần giữ một cảnh báo tạm thời nhạy hơn, đặt thời điểm hết hạn và người chịu trách nhiệm xem xét lại.

Một khoảng quan sát kết thúc khi đồng thời thỏa mãn các điều kiện đã định trước, không phải chỉ vì hết giờ. Nếu có tín hiệu tái phát, bắt đầu lại khoảng quan sát sau khi xử lý và xác minh nguyên nhân của tín hiệu đó.

## 4. Theo dõi bằng tín hiệu và cảnh báo có ngữ cảnh

Dashboard và cảnh báo sau phục hồi cần giúp đội trực trả lời nhanh ba câu hỏi: người dùng có còn bị ảnh hưởng không, xu hướng có đang xấu đi không, và thành phần nào cần hành động?

### 4.1. Tập hợp tín hiệu trên cùng một góc nhìn

Một dashboard phục hồi nên có:

- SLI/SLO của hành trình quan trọng, kèm đường ngưỡng mục tiêu.
- Error rate, latency theo percentile và traffic để nhận biết mẫu số nhỏ.
- Error budget burn rate theo cửa sổ ngắn và dài nếu dịch vụ dùng burn-rate alert.
- Saturation và giới hạn tài nguyên.
- Queue depth, queue lag, tuổi thông điệp cũ nhất và tốc độ xử lý.
- Sức khỏe của dependency và kết quả synthetic check.
- Mốc thời gian của rollback, deploy, thay đổi cấu hình và thao tác ứng cứu.

Đặt các biểu đồ cùng trục thời gian để so sánh diễn biến trước và sau hành động khắc phục. Liên kết từ cảnh báo tới dashboard, log, trace và runbook giúp người nhận không phải tự tìm ngữ cảnh.

### 4.2. Giữ cảnh báo có thể hành động

Một cảnh báo sau phục hồi nên có điều kiện rõ ràng, mức độ nghiêm trọng, đối tượng chịu trách nhiệm và hành động kế tiếp. Ví dụ:

- Page đội trực khi SLI quan trọng vi phạm ngưỡng trong thời gian đủ dài hoặc burn rate cho thấy error budget đang bị tiêu thụ nhanh.
- Gửi cảnh báo mức thấp hơn khi backlog giảm chậm nhưng chưa ảnh hưởng người dùng; đính kèm tốc độ xử lý và thời gian ước tính để tiêu thụ hết.
- Tạo cảnh báo riêng cho một dependency nếu lỗi của nó có thể tái gây ảnh hưởng, kèm tên dependency và luồng nghiệp vụ liên quan.

Dùng grouping để gộp các alert cùng nguyên nhân hoặc cùng dịch vụ thành một nhóm có ngữ cảnh. Dùng inhibition để chặn cảnh báo thứ cấp khi một cảnh báo gốc đang hoạt động, chẳng hạn cảnh báo từng instance khi cả vùng đã mất kết nối. Cấu hình này cần được kiểm tra để không che mất một lỗi độc lập hoặc một tác động mới sau phục hồi.

Nếu có silence hoặc mute tạm thời trong lúc ứng cứu, đặt thời hạn rõ ràng, ghi lý do và chủ sở hữu. Trước khi kết thúc, xác nhận silence đã hết hạn hoặc đã được gỡ đúng cách; không để cơ chế giảm nhiễu vô tình làm mất cảnh báo tái phát. Grouping, inhibition và silence không thay thế việc xác minh sức khỏe dịch vụ.

### 4.3. Định tuyến và bàn giao

Cảnh báo phải đến đúng đội có thể hành động. Xác minh route theo service ownership, môi trường, mức độ nghiêm trọng và thời gian trực. Với cảnh báo còn tồn tại trong giai đoạn theo dõi:

- Ghi rõ đội nhận, người trực và kênh escalation.
- Đính kèm liên kết runbook và dashboard liên quan.
- Xác nhận đường truyền bằng một lần kiểm thử phù hợp hoặc kiểm tra sự kiện đã được gửi và nhận.
- Bàn giao trạng thái, ngưỡng tái kích hoạt và hành động cần làm cho ca trực tiếp theo.

Không đóng sự cố chỉ vì notification đã được gửi. Cần biết cảnh báo có đến được người nhận và người nhận có thể thực hiện bước tiếp theo hay không.

## 5. Quy trình quyết định kết thúc

Dùng quy trình tuần tự sau để tránh bỏ sót bằng chứng:

1. **Xác nhận phạm vi ảnh hưởng:** liệt kê dịch vụ, endpoint, khu vực, nhóm người dùng và hành trình nghiệp vụ bị ảnh hưởng.
2. **Chốt tiêu chí trước khi đánh giá:** chọn SLI, ngưỡng, cửa sổ đo, khoảng quan sát, điều kiện backlog và người phê duyệt.
3. **Thu thập bằng chứng phục hồi:** so sánh dashboard, truy vấn, synthetic check, log/trace và phản hồi từ đội nghiệp vụ nếu cần.
4. **Kiểm tra hệ thống liên quan:** xác nhận dependency, queue, dữ liệu, retry, tài nguyên và các thay đổi khẩn cấp.
5. **Chạy thời gian quan sát:** ghi thời điểm bắt đầu; theo dõi liên tục; nếu có tái phát thì xử lý và bắt đầu lại theo tiêu chí đã định.
6. **Đánh giá rủi ro còn lại:** ghi các hạn chế, tác động chưa xử lý, cảnh báo tạm thời và ticket theo dõi.
7. **Xác nhận và thông báo:** incident commander cùng service owner hoặc người được ủy quyền xác nhận đạt tiêu chí; thông báo thời điểm kết thúc và nơi theo dõi phần việc còn lại.
8. **Bàn giao và ghi nhận:** trả hệ thống cảnh báo về cấu hình chuẩn, xác nhận route/silence, cập nhật timeline, runbook và hành động hậu kiểm.

Nếu một tiêu chí chưa đạt, giữ sự cố ở trạng thái theo dõi hoặc đang ảnh hưởng tùy mức tác động. Nêu rõ tiêu chí còn thiếu, bằng chứng cần có, người phụ trách và thời điểm đánh giá tiếp theo.

## 6. Ví dụ: phục hồi API thanh toán

Giả sử API thanh toán có SLO tỷ lệ giao dịch thành công 99,9% và mục tiêu p95 dưới 400 ms. Một đợt triển khai làm tăng timeout, tạo backlog cho consumer ghi nhận kết quả thanh toán. Đội trực rollback phiên bản mới và tỷ lệ lỗi giảm nhanh.

Không kết thúc ngay khi tỷ lệ 5xx giảm. Đội xử lý đặt tiêu chí cụ thể cho sự cố này:

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Giao dịch mới thành công | Tỷ lệ thành công đạt mục tiêu phục hồi đã thống nhất trên lưu lượng đại diện |
| Độ trễ trở lại bình thường | p95 dưới 400 ms và p99 không cho thấy nhóm yêu cầu bị chậm kéo dài |
| Ảnh hưởng người dùng chấm dứt | Synthetic checkout hoàn tất; không có phân khúc hoặc vùng triển khai còn lỗi |
| Consumer theo kịp | Queue lag dưới 60 giây và tuổi thông điệp cũ nhất giảm về ngưỡng bình thường |
| Dependency ổn định | Database và cổng thanh toán không có lỗi hoặc latency tăng bất thường |
| Không tái phát | Các tiêu chí trên giữ ổn định liên tục 30 phút với lưu lượng đủ đại diện |

Khoảng 30 phút trong ví dụ là quyết định theo bối cảnh giả định, không phải quy tắc chung. Nếu sự cố thường xuất hiện khi tải cao vào đầu mỗi giờ, thời gian theo dõi phải bao gồm giai đoạn tải đó hoặc có kiểm thử chủ động đủ đại diện.

Trong thời gian quan sát, đội trực theo dõi dashboard giao dịch, p95/p99, error budget burn rate, queue lag và dependency. Cảnh báo thanh toán được route tới đội trực thanh toán; cảnh báo consumer cùng nguyên nhân được grouping; cảnh báo từng instance bị inhibition khi cảnh báo cấp vùng đã giải thích đầy đủ sự cố. Silence tạm thời dùng trong lúc rollback được kiểm tra và gỡ trước khi kết thúc.

Khi tất cả điều kiện đạt trong toàn bộ cửa sổ quan sát, incident commander ghi bằng chứng, xác nhận với service owner và thông báo kết thúc. Nếu queue lag tăng trở lại hoặc synthetic checkout thất bại, đội trực tiếp tục xử lý và chạy lại thời gian quan sát sau khi phục hồi.

## 7. Mẫu checklist và bản ghi kết thúc

Có thể dùng mẫu sau trong incident record hoặc runbook. Điền ngưỡng thực tế của từng dịch vụ; không sao chép nguyên các giá trị ví dụ vào môi trường sản xuất.

~~~text
SỰ CỐ
- Mã sự cố:
- Dịch vụ / hành trình bị ảnh hưởng:
- Incident commander:
- Service owner:
- Đội trực chịu trách nhiệm:

TIÊU CHÍ PHỤC HỒI
- SLI và ngưỡng mục tiêu:
- Nguồn dashboard / truy vấn:
- Phân khúc cần kiểm tra:
- Tình trạng dependency:
- Tình trạng queue / backlog / dữ liệu:
- Thay đổi khắc phục và bằng chứng:

THEO DÕI SAU PHỤC HỒI
- Thời điểm bắt đầu:
- Thời điểm kết thúc dự kiến:
- Lý do chọn khoảng quan sát:
- Lưu lượng tối thiểu hoặc điều kiện mẫu:
- Người theo dõi:
- Cảnh báo và route đang áp dụng:
- Silence / mute cần gỡ hoặc hết hạn:
- Điều kiện làm mở lại sự cố:

QUYẾT ĐỊNH
- Các tiêu chí đạt / chưa đạt:
- Tác động hoặc rủi ro còn lại:
- Ticket hậu kiểm và người phụ trách:
- Người xác nhận:
- Thời điểm kết thúc:
- Kênh và nội dung thông báo:
~~~ 

Checklist kết thúc nhanh:

- [ ] Hành trình người dùng quan trọng hoạt động và không còn tác động chưa được công bố.
- [ ] SLI đạt ngưỡng trên lưu lượng đủ đại diện trong toàn bộ khoảng quan sát.
- [ ] Queue, tác vụ nền, dữ liệu và dependency đã ổn định hoặc có bàn giao rõ ràng.
- [ ] Biện pháp khắc phục được xác minh, rủi ro còn lại có chủ sở hữu.
- [ ] Cảnh báo tái phát vẫn được bật, route tới đúng đội và runbook có thể truy cập.
- [ ] Grouping/inhibition không che cảnh báo độc lập; silence tạm thời đã được rà soát.
- [ ] Incident commander hoặc người được ủy quyền đã xác nhận và thông báo kết thúc.

## 8. Những sai lầm thường gặp

**Kết thúc ngay khi biểu đồ chuyển xanh.** Một biểu đồ có thể chỉ phản ánh một endpoint, một vùng hoặc một khoảng thời gian ngắn. Đối chiếu các SLI của hành trình người dùng và kiểm tra mẫu lưu lượng.

**Dùng cửa sổ quan sát cố định cho mọi sự cố.** Chọn thời gian dựa trên chu kỳ tải, xử lý nền, lan truyền thay đổi và rủi ro tái phát của dịch vụ.

**Bỏ qua backlog và tác động trễ.** API có thể hoạt động trong khi consumer chưa xử lý xong giao dịch. Theo dõi tuổi backlog, tốc độ tiêu thụ và tính đúng đắn dữ liệu.

**Tắt cảnh báo để tránh bị làm phiền.** Silence kéo dài có thể che một lần tái phát. Mọi silence cần lý do, chủ sở hữu và thời điểm hết hạn; cảnh báo cốt lõi phải tiếp tục bảo vệ dịch vụ.

**Dựa vào một SLI tổng hợp.** Một tỷ lệ toàn hệ thống tốt có thể che lỗi ở endpoint hoặc nhóm người dùng nhỏ nhưng quan trọng. Phân rã theo chiều có ý nghĩa với nghiệp vụ.

**Không bàn giao phần việc còn lại.** Nếu điều tra nguyên nhân gốc, đối soát hoặc dọn backlog tiếp tục sau khi kết thúc sự cố, hãy tạo công việc có người nhận và thời hạn.

## 9. Nguyên tắc cần nhớ

Chỉ kết thúc sự cố khi có bằng chứng rằng tác động tới người dùng đã chấm dứt, các SLI quan trọng đã đạt ngưỡng, hệ thống liên quan đã ổn định và trạng thái đó được duy trì đủ lâu trong điều kiện đại diện. Khoảng theo dõi phải phù hợp với kiểu lỗi và chu kỳ của dịch vụ. Cảnh báo, định tuyến, grouping, inhibition và runbook cần tiếp tục hoạt động để phát hiện tái phát và giúp đội trực hành động. Mọi rủi ro hoặc công việc còn lại phải có người chịu trách nhiệm trước khi bàn giao.

Một quyết định kết thúc tốt trả lời được: điều gì đã phục hồi, dựa trên bằng chứng nào, đã quan sát trong bao lâu, ai xác nhận, và nếu vấn đề quay lại thì cảnh báo sẽ đến đúng người bằng cách nào.
