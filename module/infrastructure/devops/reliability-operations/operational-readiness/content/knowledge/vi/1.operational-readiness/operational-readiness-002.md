# Phân biệt phần mềm chạy được với dịch vụ có thể vận hành bền vững

Một ứng dụng khởi động thành công, trả về HTTP 200 và vượt qua bộ kiểm thử chức năng vẫn có thể gây gián đoạn nghiêm trọng khi đưa vào production. Cơ sở dữ liệu có thể cạn kết nối lúc tải cao, hàng đợi có thể tích tụ mà không ai nhận cảnh báo, chứng chỉ có thể hết hạn, hoặc nhóm phát triển có thể không biết phải liên hệ ai khi dịch vụ gặp sự cố lúc nửa đêm.

Đó là khoảng cách giữa **phần mềm chạy được** và **dịch vụ có thể vận hành bền vững**. Trạng thái thứ nhất chủ yếu chứng minh một phiên bản phần mềm hoạt động trong điều kiện đã kiểm thử. Trạng thái thứ hai chứng minh tổ chức có khả năng triển khai, quan sát, hỗ trợ, thay đổi và khôi phục dịch vụ trong điều kiện production thực tế.

Trong Operational Readiness, câu hỏi cốt lõi không chỉ là “Ứng dụng có chạy không?” mà còn là “Khi có tải, lỗi, thay đổi hoặc sự cố, ai sẽ nhận biết, quyết định và khôi phục dịch vụ; họ có đủ thông tin và công cụ để làm việc đó không?”. Operational Readiness Review (ORR) tập hợp bằng chứng để trả lời câu hỏi này trước khi phát hành hoặc bàn giao dịch vụ.

## 1. “Chạy được” và “vận hành được” là hai mức độ khác nhau

Một lần khởi động thành công chỉ xác nhận một lát cắt rất nhỏ của hệ thống. Nó không chứng minh hệ thống chịu được tải đỉnh, hoạt động khi một dependency chậm, phục hồi sau khi mất vùng triển khai, hay có người chịu trách nhiệm khi cảnh báo xuất hiện.

| Khía cạnh | Phần mềm chạy được | Dịch vụ có thể vận hành bền vững |
|---|---|---|
| Khởi động và chức năng | Tiến trình khởi động, luồng chính hoạt động trong môi trường kiểm thử | Có kiểm tra sức khỏe phù hợp, hành vi khi lỗi được xác định và có thể triển khai lặp lại |
| Trách nhiệm | Nhóm phát triển biết mã nguồn | Có service owner, nhóm vận hành, lịch trực và tuyến escalation rõ ràng |
| Độ tin cậy | Có thể chạy trong một lần thử | Có SLI/SLO, dữ liệu theo dõi và chính sách xử lý khi độ tin cậy suy giảm |
| Năng lực | Hoạt động với dữ liệu và tải mẫu | Đã kiểm tra tải dự kiến, giới hạn tài nguyên, điểm nghẽn và phương án mở rộng |
| Quan sát | Có log hoặc endpoint health | Có metrics, logs, traces, dashboard và cảnh báo gắn với tác động người dùng |
| Sự cố | Người phát triển có thể tự debug | Người trực có runbook, quyền truy cập, quy trình phối hợp và khả năng khôi phục |
| Thay đổi | Có thể triển khai phiên bản mới | Có chiến lược rollout, rollback, quản lý migration và kiểm soát rủi ro |
| Phục hồi | Có thể khởi động lại ứng dụng | Có backup, restore đã thử nghiệm, RTO/RPO và phương án xử lý lỗi diện rộng |

Vì vậy, “production-ready” không có nghĩa là dịch vụ sẽ không bao giờ gặp lỗi. Nó có nghĩa là rủi ro đã được hiểu, có người sở hữu, có cách phát hiện và có khả năng phản ứng, giảm tác động cũng như phục hồi trong giới hạn đã thống nhất.

## 2. Đánh giá cả dịch vụ, không chỉ một ứng dụng

Một dịch vụ production là một hệ thống gồm phần mềm, hạ tầng, dữ liệu, dependency, con người và quy trình. Một API có thể hoạt động tốt nhưng vẫn phụ thuộc vào cơ sở dữ liệu do nhóm khác quản lý, nhà cung cấp bên ngoài, hàng đợi, hệ thống định danh hoặc quy trình hỗ trợ khách hàng.

Khi đánh giá mức sẵn sàng, cần xác định ranh giới dịch vụ và các luồng quan trọng mà người dùng thực sự trải nghiệm. Với mỗi luồng, hãy xác định:

- Người dùng hoặc hệ thống nào phụ thuộc vào luồng đó?
- Thành phần nào nằm trong ranh giới trách nhiệm của nhóm?
- Dependency nào có thể làm luồng thất bại hoặc chậm đi?
- Tác động sẽ là gì nếu từng thành phần bị lỗi, quá tải hoặc không thể truy cập?
- Ai có quyền quyết định giảm tính năng, dừng rollout hoặc khôi phục phiên bản?

Phạm vi đánh giá phải phản ánh rủi ro của lần phát hành. Một thay đổi giao diện ít ảnh hưởng có thể cần bằng chứng khác với một dịch vụ thanh toán, xác thực hoặc xử lý dữ liệu quan trọng. Tuy nhiên, mọi dịch vụ đều cần có chủ sở hữu, khả năng quan sát và con đường xử lý sự cố phù hợp.

## 3. Quyền sở hữu và trách nhiệm vận hành

Không thể vận hành bền vững nếu không xác định được ai chịu trách nhiệm. Một tên nhóm chung chung hoặc một kênh chat không thay thế được trách nhiệm rõ ràng.

Thông tin ownership tối thiểu nên trả lời được:

- **Service owner:** người hoặc vai trò chịu trách nhiệm cuối cùng về mục tiêu, rủi ro và vòng đời dịch vụ.
- **Technical owner:** nhóm hiểu kiến trúc, mã nguồn, cấu hình và có khả năng sửa lỗi.
- **Operations/on-call owner:** nhóm hoặc lịch trực nhận cảnh báo và điều phối phản ứng ban đầu.
- **Dependency owner:** đầu mối của các hệ thống phụ thuộc quan trọng, kèm cách liên hệ khi sự cố vượt ranh giới nhóm.
- **Business/support contact:** đầu mối đánh giá tác động tới khách hàng, thông báo trạng thái và xử lý yêu cầu hỗ trợ.

Các vai trò này có thể do cùng một nhóm đảm nhiệm ở tổ chức nhỏ, nhưng trách nhiệm vẫn phải được ghi rõ. Hồ sơ dịch vụ nên có tên dịch vụ, môi trường, owner, kênh liên hệ, lịch trực, dependency, dashboard, runbook, repository, quy trình triển khai và đường dẫn tới các tài liệu liên quan.

Lịch trực phải có người nhận trách nhiệm trong toàn bộ khoảng thời gian dịch vụ được cam kết hỗ trợ. Cần xác định cách chuyển cấp khi người trực không phản hồi, khi lỗi liên quan đến dependency, hoặc khi cần quyền quyết định từ cấp quản lý. Trước khi bàn giao, hãy kiểm tra rằng người nhận có quyền truy cập thực tế vào hệ thống cần thiết; một danh sách tên mà không có quyền truy cập sẽ không giúp xử lý sự cố.

## 4. Định nghĩa độ tin cậy bằng SLI và SLO

Operational Readiness cần một cách đo lường thống nhất để biết dịch vụ đang hoạt động tốt đến mức nào. Ba khái niệm thường dùng là:

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh chất lượng mà người dùng trải nghiệm, chẳng hạn tỷ lệ yêu cầu thành công, độ trễ hoặc độ mới của dữ liệu.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho một SLI trong một khoảng thời gian xác định.
- **SLA (Service Level Agreement):** cam kết dịch vụ với khách hàng hoặc bên sử dụng, thường đi kèm phạm vi và hệ quả khi không đáp ứng.

SLI cần có định nghĩa đo lường rõ ràng. Ví dụ, “availability” phải nêu yêu cầu nào được tính, yêu cầu nào bị loại trừ, đo tại điểm nào và lấy dữ liệu từ đâu. Nếu dashboard, báo cáo và nhóm vận hành dùng các cách tính khác nhau, SLO sẽ không tạo được cơ sở quyết định đáng tin cậy.

| Loại dịch vụ hoặc luồng | SLI có thể dùng | Điều cần làm rõ |
|---|---|---|
| API đồng bộ | Tỷ lệ yêu cầu thành công; tỷ lệ yêu cầu hoàn thành dưới ngưỡng độ trễ | Mã lỗi nào được tính, đo p95/p99 hay tỷ lệ dưới ngưỡng, loại trừ lưu lượng nào |
| Xử lý nền | Tỷ lệ công việc hoàn thành; tuổi của công việc lâu nhất trong hàng đợi | Thời điểm bắt đầu tính thời gian, retry và dead-letter được xử lý ra sao |
| Đồng bộ dữ liệu | Độ trễ hoặc độ mới của dữ liệu; tỷ lệ bản ghi được đồng bộ đúng hạn | Nguồn dữ liệu, độ trễ cho phép và cách phát hiện dữ liệu thiếu |
| Dịch vụ lưu trữ | Tỷ lệ thao tác đọc/ghi thành công; độ bền dữ liệu theo thiết kế | Phạm vi dữ liệu, lỗi được quan sát và cơ chế kiểm chứng phục hồi |

SLO phải gắn với nhu cầu người dùng và khả năng kỹ thuật. Không nên chọn một con số chỉ vì dịch vụ khác đang dùng con số đó. Mục tiêu cần có cửa sổ đo, nguồn dữ liệu, cách tính và người sở hữu.

**Error budget** là phần lỗi hoặc gián đoạn có thể chấp nhận tương ứng với SLO trong cửa sổ đo. Ví dụ, nếu một dịch vụ đặt mục tiêu 99,9% yêu cầu hợp lệ thành công trong tháng, phần còn lại của ngân sách là 0,1%. Nhóm có thể dùng ngân sách này để cân bằng tốc độ phát hành với độ tin cậy. Khi ngân sách bị tiêu thụ nhanh, chính sách đã thống nhất có thể yêu cầu giảm rủi ro phát hành, ưu tiên khắc phục độ tin cậy hoặc tạm dừng thay đổi không thiết yếu.

Trước khi đưa dịch vụ vào production, nhóm cần chứng minh rằng SLI có thể đo được, SLO có người chịu trách nhiệm theo dõi và có quy tắc hành động khi mục tiêu bị đe dọa. Nếu chưa đủ dữ liệu lịch sử, hãy ghi rõ đây là mục tiêu ban đầu, cách thu thập dữ liệu và thời điểm xem xét lại.

## 5. Năng lực hệ thống và khả năng chịu lỗi

Kiểm thử chức năng thường chạy với dữ liệu nhỏ và tải thấp. Production có thể có lưu lượng đột biến, dữ liệu tăng dần, truy vấn phân bố khác, nhiều request đồng thời và dependency có giới hạn riêng. Vì vậy, readiness phải có bằng chứng về năng lực và giới hạn hệ thống.

Đánh giá năng lực nên bao gồm:

1. **Tải dự kiến:** lưu lượng trung bình, đỉnh, burst, số người dùng đồng thời, kích thước dữ liệu và tốc độ tăng trưởng.
2. **Kiểm thử tải:** chạy workload gần với thực tế, đo throughput, latency, error rate, CPU, memory, connection pool, I/O và độ dài hàng đợi.
3. **Giới hạn:** xác định ngưỡng của database, API bên ngoài, quota, thread pool, file descriptor, storage và các tài nguyên dùng chung.
4. **Headroom:** duy trì khoảng dự phòng đủ để xử lý biến động và sự cố của một phần hệ thống; nêu rõ điều kiện cần scale hoặc giảm tải.
5. **Mô hình suy giảm:** xác định hành vi khi dependency chậm, timeout, mất kết nối hoặc trả lỗi liên tục.

Khả năng chịu lỗi cần được thiết kế có chủ đích. Timeout ngăn một yêu cầu chờ vô hạn. Retry có giới hạn, backoff và jitter giúp giảm áp lực khi dependency đang phục hồi. Idempotency giúp xử lý an toàn khi một thao tác có thể được gửi lại. Circuit breaker, bulkhead, rate limiting và load shedding có thể ngăn lỗi lan rộng giữa các thành phần. Retry không giới hạn hoặc retry đồng loạt có thể tạo retry storm và làm hệ thống đang suy yếu sụp đổ nhanh hơn.

Với xử lý bất đồng bộ, cần theo dõi queue depth, tuổi của message lâu nhất, tốc độ tiêu thụ, số lần retry và dead-letter. Một worker vẫn trả health check thành công trong khi hàng đợi tăng liên tục không thể được xem là dịch vụ khỏe mạnh.

Kế hoạch phục hồi dữ liệu và thảm họa cần có mục tiêu cụ thể:

- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

Backup chỉ là bằng chứng ban đầu. Nhóm phải thử restore, xác minh tính toàn vẹn dữ liệu, đo thời gian phục hồi và ghi lại các bước cần thiết. Nếu có migration dữ liệu, cần đánh giá khả năng tương thích giữa phiên bản cũ và mới, thời gian chạy migration, cách theo dõi tiến trình và phương án xử lý khi migration thất bại.

## 6. Observability và cảnh báo có thể hành động

Observability giúp người vận hành suy luận trạng thái bên trong hệ thống từ dữ liệu mà hệ thống phát ra. Ba nguồn tín hiệu thường phối hợp với nhau:

- **Metrics:** chuỗi số liệu theo thời gian như request rate, latency, error rate, CPU, memory, queue depth và connection usage.
- **Logs:** sự kiện có ngữ cảnh, thời điểm, mức độ, service/version và correlation ID để lần theo một yêu cầu.
- **Traces:** đường đi của một request qua nhiều service hoặc dependency, giúp xác định nơi phát sinh độ trễ hay lỗi.

Dashboard nên cho thấy sức khỏe của luồng người dùng quan trọng và các tín hiệu vận hành cần thiết. Bốn nhóm tín hiệu thường hữu ích là latency, traffic, errors và saturation. Không phải mọi chỉ số hạ tầng đều phản ánh trải nghiệm người dùng; cần kết hợp chỉ số kỹ thuật với SLI của dịch vụ.

Một cảnh báo tốt có thể trả lời: điều gì đang bất thường, mức độ ảnh hưởng, ai cần nhận, cần làm gì đầu tiên và tài liệu nào hướng dẫn xử lý. Cảnh báo nên gắn với triệu chứng hoặc mức tiêu thụ error budget, có ngưỡng và khoảng thời gian phù hợp để tránh báo động do nhiễu ngắn hạn. Những cảnh báo chỉ mang tính thông tin có thể gửi vào dashboard hoặc kênh theo dõi thay vì đánh thức người trực.

Trước khi phát hành, hãy kiểm tra đường đi hoàn chỉnh của cảnh báo: tín hiệu được tạo, rule được kích hoạt, thông báo đến đúng người, người nhận có thể mở dashboard và runbook, rồi xác nhận hoặc chuyển cấp. Cần có người sở hữu từng cảnh báo và cách xử lý khi hệ thống thông báo gặp lỗi.

Logs, metrics và traces phải tránh ghi bí mật, token, thông tin xác thực hoặc dữ liệu cá nhân không cần thiết. Quyền truy cập và thời gian lưu trữ telemetry cũng cần phù hợp với yêu cầu bảo mật và vận hành.

## 7. Runbook và khả năng ứng phó sự cố

Runbook biến kiến thức vận hành thành hướng dẫn mà người trực có thể dùng trong tình huống áp lực. Một runbook hữu ích thường có:

- Triệu chứng và cảnh báo dẫn tới tài liệu.
- Tác động có thể có tới người dùng và cách xác định phạm vi ảnh hưởng.
- Dashboard, log query và trace cần kiểm tra.
- Các bước chẩn đoán theo thứ tự, kèm kết quả mong đợi.
- Hành động giảm thiểu an toàn, điều kiện cần dừng và bước rollback nếu có.
- Cách liên hệ owner hoặc dependency owner và tiêu chí chuyển cấp.
- Điều kiện xác nhận dịch vụ đã phục hồi, cùng bước theo dõi sau khôi phục.

Các bước có thể làm thay đổi dữ liệu hoặc ảnh hưởng người dùng cần nêu rõ quyền hạn và điều kiện thực hiện. Không nên đưa mật khẩu, token hoặc bí mật truy cập trực tiếp vào runbook.

Quy trình incident response cần xác định cách phân loại mức độ nghiêm trọng, người điều phối sự cố, người xử lý kỹ thuật và người phụ trách thông tin. Với sự cố lớn, vai trò Incident Commander giúp điều phối quyết định và giữ cho nhóm xử lý tập trung; người phụ trách truyền thông cập nhật trạng thái cho các bên liên quan theo nhịp đã thống nhất. Nhật ký sự cố nên ghi thời điểm, tác động, quyết định, hành động và kết quả để hỗ trợ bàn giao cũng như phân tích sau sự cố.

Runbook cần được diễn tập. Một tài liệu chưa từng được người trực sử dụng có thể thiếu quyền truy cập, lệnh đã lỗi thời hoặc bỏ qua một dependency quan trọng. Tabletop exercise, diễn tập failover hoặc thử khôi phục có kiểm soát giúp phát hiện những khoảng trống đó trước khi sự cố thật xảy ra.

## 8. Triển khai, thay đổi và bảo mật

Một dịch vụ sẵn sàng vận hành cần có quy trình đưa thay đổi vào production và xử lý khi thay đổi gây lỗi. Quy trình nên chỉ rõ người phê duyệt, điều kiện bắt đầu, cách quan sát rollout, tiêu chí dừng và cách rollback.

Canary hoặc progressive delivery giới hạn phạm vi ảnh hưởng khi phát hành. Blue-green deployment có thể hỗ trợ chuyển đổi giữa hai môi trường nếu hạ tầng và dữ liệu cho phép. Feature flag giúp tắt một tính năng có rủi ro mà không cần triển khai lại, nhưng flag phải có owner và kế hoạch dọn dẹp. Rollback cần được kiểm tra với migration dữ liệu: phiên bản cũ có còn tương thích với schema mới không, và có dữ liệu nào không thể đảo ngược không?

Các yêu cầu bảo mật cũng là một phần của khả năng vận hành:

- Quyền truy cập production tuân theo nguyên tắc quyền tối thiểu, có quy trình cấp và thu hồi.
- Secrets được lưu và luân chuyển qua cơ chế quản lý phù hợp, không nhúng vào mã nguồn hoặc log.
- Có cách cập nhật bản vá, dependency dễ bị tổn thương và chứng chỉ trước khi chúng ảnh hưởng dịch vụ.
- Hoạt động nhạy cảm có audit trail và người chịu trách nhiệm rà soát.
- Dữ liệu được phân loại, bảo vệ, lưu giữ và xóa theo yêu cầu áp dụng.

Nhóm cần biết ai có quyền thực hiện thao tác production, cách truy cập khẩn cấp được kiểm soát ra sao và cách xác minh quyền truy cập sau khi bàn giao. Quy trình khẩn cấp phải có dấu vết và được rà soát sau khi sử dụng.

## 9. Tổ chức Operational Readiness Review dựa trên bằng chứng

ORR là buổi đánh giá có cấu trúc để xác định dịch vụ đã sẵn sàng cho phạm vi phát hành hoặc bàn giao cụ thể hay chưa. Đây không phải cuộc họp chỉ đọc checklist. Mỗi kết luận cần gắn với bằng chứng có thể kiểm tra, người sở hữu và thời điểm cập nhật.

### Chuẩn bị trước buổi review

Service owner xác định phạm vi phát hành, luồng người dùng quan trọng, thay đổi so với phiên bản trước và các rủi ro đáng chú ý. Nhóm chuẩn bị tài liệu và bằng chứng có liên quan, chẳng hạn:

- Sơ đồ kiến trúc, ranh giới dịch vụ và dependency.
- Danh sách owner, lịch trực, escalation và kênh hỗ trợ.
- Định nghĩa SLI/SLO, dashboard và dữ liệu thử nghiệm hoặc vận hành.
- Kết quả kiểm thử tải, giới hạn năng lực và kế hoạch mở rộng.
- Cấu hình cảnh báo, kết quả kiểm tra notification và runbook.
- Kế hoạch triển khai, rollback, migration và quản lý thay đổi.
- Kết quả kiểm thử backup/restore, RTO/RPO và diễn tập sự cố nếu phù hợp.
- Đánh giá bảo mật, quyền truy cập và các rủi ro còn mở.

Mỗi bằng chứng nên có phạm vi, ngày thực hiện, người chịu trách nhiệm và liên kết tới nguồn gốc. Ảnh chụp màn hình không có ngữ cảnh hoặc một tuyên bố “đã kiểm thử” thường không đủ để đánh giá. Người review cần có khả năng truy cập dữ liệu gốc hoặc kết quả có thể tái kiểm tra.

### Nội dung review

Một buổi ORR có thể đi theo trình tự sau:

1. **Xác nhận phạm vi:** phiên bản, môi trường, luồng người dùng, nhóm sử dụng và mức độ quan trọng của dịch vụ.
2. **Xác nhận ownership:** ai chịu trách nhiệm, ai trực, cách liên hệ và cách chuyển cấp.
3. **Đánh giá độ tin cậy:** SLI/SLO, dashboard, cảnh báo, error budget và các rủi ro đã biết.
4. **Đánh giá năng lực và phục hồi:** kết quả tải, giới hạn, dependency, backup/restore và phương án suy giảm.
5. **Đánh giá vận hành:** runbook, incident response, quyền truy cập, triển khai, rollback và hỗ trợ.
6. **Ghi nhận quyết định:** vấn đề còn mở, mức độ ảnh hưởng, biện pháp giảm thiểu, owner và hạn hoàn thành.

| Miền đánh giá | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Ownership | Có người chịu trách nhiệm và lịch trực hoạt động không? | Service catalog, roster, escalation test |
| SLI/SLO | Có đo được chất lượng mà người dùng trải nghiệm không? | Định nghĩa SLI, SLO, dashboard và dữ liệu |
| Capacity | Dịch vụ chịu được tải dự kiến và biết giới hạn của mình không? | Load test, capacity estimate, quota và headroom |
| Observability | Người trực có phát hiện được lỗi và xác định phạm vi không? | Metrics, logs, traces, dashboard, alert test |
| Incident response | Có thể giảm thiểu và khôi phục theo quy trình không? | Runbook, incident roles, diễn tập |
| Change/release | Có thể phát hành an toàn và dừng hoặc rollback khi cần không? | Release plan, rollback evidence, migration plan |
| Recovery/security | Dữ liệu, quyền truy cập và hoạt động phục hồi được kiểm soát không? | Restore test, RTO/RPO, access review, audit |

### Quyết định sau review

Kết quả cần thể hiện rõ điều kiện để phát hành:

- **Go:** bằng chứng đáp ứng yêu cầu của phạm vi đã đánh giá; các rủi ro còn lại nằm trong mức chấp nhận.
- **Conditional Go:** có thể phát hành khi những điều kiện cụ thể được đáp ứng hoặc có biện pháp kiểm soát tạm thời đã được người có thẩm quyền chấp nhận. Mỗi điều kiện phải có owner, thời hạn và cách xác minh.
- **No-Go:** còn thiếu năng lực thiết yếu hoặc có rủi ro không thể chấp nhận, chẳng hạn không có người trực, không thể phát hiện lỗi nghiêm trọng, không có phương án khôi phục dữ liệu phù hợp hoặc chưa có cách rollback an toàn.

Không nên dùng “Conditional Go” để trì hoãn vô thời hạn các vấn đề nghiêm trọng. Nếu rủi ro được chấp nhận, quyết định phải ghi ai chấp nhận, vì sao, trong phạm vi nào, biện pháp giảm thiểu là gì và khi nào xem xét lại. Sau khi điều kiện được hoàn thành, cần xác minh bằng chứng và cập nhật quyết định.

ORR có thể được tổ chức lại khi kiến trúc thay đổi đáng kể, chuyển owner, thay đổi dependency trọng yếu, mở rộng quy mô hoặc sau một sự cố cho thấy giả định vận hành không còn đúng. Mức độ review nên tương xứng với mức độ thay đổi và tác động có thể xảy ra.

## 10. Ví dụ: API đặt hàng vẫn trả HTTP 200 nhưng chưa sẵn sàng

Giả sử một API đặt hàng đã triển khai thành công ở môi trường staging. Health endpoint trả về 200, các kiểm thử tạo đơn hàng đều qua. Tuy nhiên, khi nhóm chuẩn bị ORR, họ phát hiện:

- Chưa có lịch trực chính thức; cảnh báo lỗi database chỉ gửi vào kênh của nhóm phát triển.
- Dashboard theo dõi request rate và CPU, nhưng không có tỷ lệ tạo đơn thành công hoặc độ trễ p95.
- Connection pool của database chưa được kiểm thử ở mức tải đỉnh dự kiến.
- Khi dịch vụ thanh toán chậm, API retry nhiều lần mà không có giới hạn thống nhất.
- Runbook chưa hướng dẫn cách xác định đơn hàng đã được tạo nhưng phản hồi bị timeout hay chưa.
- Backup database có cấu hình, nhưng chưa có bằng chứng restore và thời gian phục hồi.

Ở góc độ chức năng, ứng dụng đang chạy. Ở góc độ vận hành, nhóm chưa thể biết chắc khách hàng có tạo được đơn hay không, người trực không có tuyến xử lý rõ ràng, và một dependency chậm có thể tạo tải dây chuyền. ORR vì vậy nên đưa ra **No-Go** cho phát hành đầy đủ.

Nhóm có thể xử lý các khoảng trống bằng cách xác lập owner và lịch trực, bổ sung SLI cho luồng tạo đơn, kiểm thử tải và giới hạn kết nối, thiết kế retry có kiểm soát cùng idempotency key, viết runbook tra cứu trạng thái đơn và thực hiện restore test. Khi các bằng chứng này được kiểm tra lại, ORR mới có cơ sở xem xét quyết định phát hành.

Ví dụ này cho thấy readiness phụ thuộc vào khả năng bảo vệ trải nghiệm người dùng khi hệ thống hoạt động ngoài điều kiện lý tưởng. Một endpoint xanh không thể đại diện cho toàn bộ sức khỏe của dịch vụ.

## 11. Những sai lầm thường gặp

- **Đồng nhất health check với readiness:** health check có thể chỉ xác nhận tiến trình còn sống. Cần phân biệt liveness, readiness và các chỉ số phản ánh chất lượng dịch vụ.
- **Đo quá nhiều chỉ số nhưng thiếu chỉ số người dùng:** hàng chục dashboard hạ tầng không thay thế SLI cho luồng quan trọng.
- **Cảnh báo không có người nhận:** cảnh báo phải có owner, kênh định tuyến, mức độ và hướng xử lý.
- **Runbook chỉ tồn tại trên giấy:** cần kiểm tra quyền truy cập và diễn tập với người trực thực tế.
- **Có backup nhưng chưa thử restore:** chưa thể kết luận khả năng phục hồi nếu chưa xác minh dữ liệu và thời gian khôi phục.
- **Không xác định dependency:** sự cố ở hệ thống bên ngoài có thể làm dịch vụ mất khả năng phục vụ dù mã nguồn không thay đổi.
- **Chấp nhận rủi ro không có thời hạn:** vấn đề còn mở cần owner, thời hạn, biện pháp giảm thiểu và tiêu chí đóng.
- **Xem ORR là thủ tục một lần:** readiness thay đổi cùng kiến trúc, lưu lượng, đội ngũ và dependency; bằng chứng cần được duy trì.

## 12. Tiêu chí thực tế để kết luận một dịch vụ có thể vận hành

Trước khi phát hành hoặc bàn giao, nhóm cần có khả năng chứng minh những điều sau:

1. Có thể xác định owner, người trực và tuyến escalation trong thời gian dịch vụ được hỗ trợ.
2. Có thể mô tả luồng người dùng quan trọng, dependency và tác động khi từng thành phần gặp lỗi.
3. Có SLI/SLO rõ ràng, nguồn dữ liệu đáng tin cậy và quy tắc hành động khi mục tiêu suy giảm.
4. Có bằng chứng về tải, giới hạn, headroom và hành vi khi dependency chậm hoặc mất kết nối.
5. Có dashboard, logs, traces và cảnh báo giúp người trực phát hiện, khoanh vùng vấn đề.
6. Có runbook được kiểm tra, quy trình incident response và quyền truy cập cần thiết.
7. Có cách triển khai, dừng rollout, rollback và xử lý migration an toàn.
8. Có phương án backup/restore, RTO/RPO phù hợp và bằng chứng phục hồi đã được thử nghiệm.
9. Có rủi ro còn mở được ghi nhận, phân công và quyết định chấp nhận rõ ràng.

Khi những bằng chứng này tồn tại và được người có trách nhiệm xem xét, nhóm có thể đưa ra quyết định triển khai dựa trên rủi ro thực tế. Mục tiêu của Operational Readiness là giúp dịch vụ được bàn giao cùng trách nhiệm, tín hiệu, quy trình và năng lực phục hồi cần thiết để tiếp tục phục vụ người dùng sau ngày phát hành.
