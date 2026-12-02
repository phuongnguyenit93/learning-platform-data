# Xem mức độ sẵn sàng như trạng thái cần duy trì qua các thay đổi

Một dịch vụ có thể vượt qua đánh giá trước ngày phát hành nhưng vài tuần sau lại không còn đủ điều kiện để vận hành an toàn. Nhóm phát triển có thể thay đổi cấu hình timeout, thêm một nhà cung cấp thanh toán, tăng lưu lượng dự kiến hoặc chuyển trách nhiệm trực ca sang đội khác. Mỗi thay đổi như vậy đều có thể làm sai lệch những giả định đã dùng trong lần đánh giá trước.

Vì vậy, **mức độ sẵn sàng vận hành (operational readiness) cần được xem là trạng thái có điều kiện và phải được duy trì trong suốt vòng đời dịch vụ**. Một dịch vụ sẵn sàng khi đội chịu trách nhiệm có thể vận hành, quan sát, xử lý sự cố và khôi phục dịch vụ trong phạm vi rủi ro đã chấp nhận. Kết luận này phải dựa trên bằng chứng phù hợp với phiên bản, cấu hình, môi trường, tải và mô hình hỗ trợ đang áp dụng.

Trong module `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, cách nhìn này kết nối các nội dung về quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Operational Readiness Review (ORR) là một điểm kiểm tra có cấu trúc trong vòng đời đó; ORR không thay thế việc theo dõi và cập nhật trạng thái sau khi dịch vụ đi vào production.

## 1. Sẵn sàng vận hành là một trạng thái có phạm vi

Không nên ghi nhận đơn giản rằng “dịch vụ đã sẵn sàng” mà không nêu rõ dịch vụ nào, phiên bản nào và trong điều kiện nào. Một đánh giá chỉ có ý nghĩa khi xác định được phạm vi mà bằng chứng đang mô tả.

Phạm vi đánh giá thường gồm:

- **Dịch vụ và phiên bản:** tên dịch vụ, phiên bản ứng dụng, revision cấu hình và các feature flag có ảnh hưởng đến hành vi vận hành.
- **Môi trường:** production, vùng triển khai, cụm hoặc tài khoản hạ tầng cụ thể. Kết quả ở staging không tự động chứng minh production đã sẵn sàng.
- **Tải và giả định sử dụng:** lưu lượng trung bình, đỉnh dự kiến, kiểu tăng tải, mùa vụ, giới hạn quota và các luồng nghiệp vụ quan trọng.
- **Phụ thuộc:** cơ sở dữ liệu, hàng đợi, dịch vụ nội bộ, nhà cung cấp bên ngoài, hệ thống định danh và các đường truyền liên quan.
- **Đội vận hành:** chủ sở hữu dịch vụ, đội trực, kênh liên lạc, cấp hỗ trợ và phạm vi trách nhiệm của từng đội.
- **Thời điểm đánh giá:** ngày kiểm tra và thời điểm của từng bằng chứng. Một kết quả kiểm thử tải từ trước khi thay đổi kiến trúc có thể không còn đại diện cho hệ thống hiện tại.

Do đó, readiness không phải thuộc tính tuyệt đối của tên dịch vụ. Nó là kết luận gắn với một cấu hình và một mô hình vận hành cụ thể. Nếu một trong các giả định cốt lõi thay đổi, nhóm cần xác định phần đánh giá nào bị ảnh hưởng và có cần đánh giá lại hay không.

### Các trạng thái thường dùng

Tổ chức có thể chọn cách biểu diễn trạng thái phù hợp với quy trình nội bộ. Một mô hình đơn giản có thể gồm:

| Trạng thái | Ý nghĩa vận hành |
|---|---|
| **Sẵn sàng** | Các tiêu chí bắt buộc có bằng chứng hiện hành; đội vận hành có thể tiếp nhận và xử lý các tình huống đã xác định. |
| **Sẵn sàng có điều kiện** | Còn một số rủi ro giới hạn đã được người có thẩm quyền chấp nhận, có biện pháp giảm thiểu, người phụ trách và hạn xử lý rõ ràng. |
| **Chưa sẵn sàng** | Thiếu một kiểm soát trọng yếu hoặc còn rủi ro có thể khiến dịch vụ không được hỗ trợ, giám sát hay khôi phục an toàn. |
| **Chưa xác định hoặc mất hiệu lực** | Không đủ bằng chứng để kết luận, hoặc thay đổi mới đã làm mất hiệu lực của kết quả đánh giá trước. |

Đây là một quy ước trạng thái minh họa, không phải bộ trạng thái bắt buộc cho mọi tổ chức. Điều quan trọng là mọi người hiểu cùng một ý nghĩa, biết ai được quyền chấp nhận ngoại lệ và biết điều kiện nào làm trạng thái hết hiệu lực. “Sẵn sàng có điều kiện” không nên trở thành cách hợp thức hóa một thiếu sót nghiêm trọng: ngoại lệ phải có phạm vi, biện pháp kiểm soát thay thế và thời hạn kết thúc.

## 2. Vì sao thay đổi có thể làm trạng thái sẵn sàng mất hiệu lực

Một lần đánh giá chỉ kiểm tra các giả định tại thời điểm đó. Những thay đổi sau đây có thể tác động trực tiếp đến khả năng vận hành:

| Loại thay đổi | Rủi ro có thể phát sinh | Bằng chứng cần xem xét lại |
|---|---|---|
| Thay đổi mã nguồn hoặc luồng nghiệp vụ | Tăng lỗi, thay đổi độ trễ, phát sinh đường đi chưa có giám sát | SLI/SLO, kiểm thử chức năng và tải, dashboard, cảnh báo, runbook |
| Thay đổi timeout, retry, pool hoặc feature flag | Khuếch đại tải, giữ kết nối lâu, tạo vòng lặp retry hoặc thay đổi hành vi khi lỗi | Kiểm thử lỗi, giới hạn tài nguyên, cấu hình production, cảnh báo và hướng dẫn xử lý |
| Thay đổi hạ tầng hoặc topology | Điểm lỗi đơn, giới hạn tài nguyên, vùng lỗi hoặc đường mạng mới | Kiểm thử tải, failover, phục hồi, quota và sơ đồ phụ thuộc |
| Thêm hoặc thay nhà cung cấp | Phụ thuộc mới, giới hạn API, lỗi xác thực hoặc thay đổi hợp đồng dịch vụ | SLO phụ thuộc, timeout, circuit breaker, phương án dự phòng và kênh hỗ trợ |
| Thay đổi schema hoặc dữ liệu | Migration kéo dài, khóa bảng, không tương thích giữa phiên bản | Kế hoạch migration, khả năng rollback/roll-forward, backup và kiểm thử phục hồi |
| Tăng tải hoặc thay đổi mô hình sử dụng | Bão hòa CPU, bộ nhớ, kết nối, hàng đợi hoặc quota | Dự báo tải, kiểm thử ở tải đỉnh, headroom và chính sách giảm tải |
| Thay đổi chủ sở hữu hoặc lịch trực | Cảnh báo không đến đúng người, không rõ quyền quyết định | Danh bạ, lịch trực, escalation path, quyền truy cập và bàn giao kiến thức |
| Thay đổi yêu cầu bảo mật hoặc dữ liệu | Quyền truy cập quá rộng, lộ dữ liệu trong log, thiếu dấu vết kiểm toán | Quyền service account, quản lý secret, audit log và kiểm soát dữ liệu |

Không phải mọi thay đổi nhỏ đều cần tổ chức lại một ORR đầy đủ. Nhóm cần đánh giá mức độ ảnh hưởng và làm mới những bằng chứng liên quan. Ví dụ, đổi nội dung văn bản giao diện có thể không ảnh hưởng đến năng lực vận hành; thay đổi thuật toán tính giá hoặc cơ chế retry khi gọi cổng thanh toán có thể ảnh hưởng trực tiếp đến SLO, tải và xử lý sự cố.

Một quy trình quản lý thay đổi tốt nên yêu cầu người đề xuất trả lời ba câu hỏi:

1. Thay đổi này tác động đến giả định, phụ thuộc, mục tiêu dịch vụ hoặc trách nhiệm vận hành nào?
2. Bằng chứng hiện có nào vẫn còn phù hợp, bằng chứng nào cần chạy lại hoặc cập nhật?
3. Nếu thay đổi gây sự cố, đội trực có thể phát hiện, giảm tác động và khôi phục bằng quy trình hiện tại không?

Nếu không xác định được ảnh hưởng, trạng thái nên được xem là chưa xác định cho đến khi nhóm có đủ thông tin. Không nên tiếp tục dựa vào một kết luận cũ chỉ vì nó từng được phê duyệt.

## 3. Những năng lực cần được duy trì bằng bằng chứng

Readiness bao gồm nhiều năng lực liên kết với nhau. Một dashboard tốt không bù được việc không có người trực; một runbook đầy đủ cũng không giúp khôi phục nếu backup chưa từng được kiểm tra. ORR cần xem xét khả năng vận hành tổng thể và mối liên hệ giữa các kiểm soát.

### 3.1. Quyền sở hữu và mô hình hỗ trợ

Mỗi dịch vụ cần có một chủ sở hữu chịu trách nhiệm về kết quả vận hành, cùng ranh giới hỗ trợ rõ ràng giữa các đội. Hồ sơ sở hữu nên cho biết:

- Đội và cá nhân chịu trách nhiệm chính, người thay thế và kênh liên lạc được sử dụng khi có sự cố.
- Lịch trực, múi giờ, phạm vi trực và cách chuyển cấp khi người trực đầu tiên không xử lý được.
- Đội nào chịu trách nhiệm cho từng phụ thuộc quan trọng, chẳng hạn cơ sở dữ liệu hoặc nhà cung cấp thanh toán.
- Ai có quyền quyết định rollback, tắt feature flag, chuyển traffic hoặc kích hoạt phương án khôi phục.
- Cách tiếp nhận yêu cầu hỗ trợ ngoài giờ và cách bàn giao giữa các ca trực.

Danh sách tên trong tài liệu chưa đủ để chứng minh khả năng hỗ trợ. Nhóm cần kiểm tra lịch trực còn hiệu lực, quyền truy cập thực tế và đường liên lạc có hoạt động. Một bài diễn tập hoặc lần thử chuyển cấp giúp phát hiện sớm số điện thoại cũ, kênh chat sai hoặc quyền truy cập bị thiếu.

### 3.2. SLI, SLO và ngân sách lỗi

SLI (Service Level Indicator) là chỉ số đo một khía cạnh của trải nghiệm hoặc chất lượng dịch vụ. SLO (Service Level Objective) là mục tiêu nội bộ đặt cho chỉ số đó trong một khoảng thời gian xác định. SLA thường là cam kết dịch vụ với khách hàng hoặc bên liên quan và có thể kèm hệ quả hợp đồng. Ba khái niệm này có liên quan nhưng không thể dùng thay thế cho nhau.

SLI nên phản ánh điều người dùng thực sự cảm nhận, chẳng hạn tỷ lệ hoàn tất giao dịch, tỷ lệ yêu cầu thành công hoặc độ trễ của một luồng nghiệp vụ. Chỉ đo CPU hay bộ nhớ không đủ để kết luận dịch vụ có đang phục vụ người dùng tốt hay không. Các chỉ số tài nguyên vẫn hữu ích để chẩn đoán và dự báo bão hòa.

Một bộ SLO có thể xem xét:

- **Tính sẵn sàng:** tỷ lệ yêu cầu hợp lệ hoàn tất thành công trong cửa sổ đo.
- **Độ trễ:** phân vị như p95 hoặc p99 của luồng nghiệp vụ quan trọng, kèm điều kiện lọc phù hợp.
- **Tính đúng đắn:** tỷ lệ kết quả nghiệp vụ hợp lệ, tránh coi phản hồi HTTP thành công là giao dịch thành công nếu dữ liệu nghiệp vụ sai.
- **Khả năng xử lý:** thông lượng hoặc thời gian xử lý hàng đợi khi đây là phần quan trọng của trải nghiệm.

Mỗi SLO cần nêu công thức đo, nguồn dữ liệu, cửa sổ đánh giá, mục tiêu, chủ sở hữu và cách phản ứng khi vi phạm. Ngân sách lỗi (error budget) thể hiện mức suy giảm có thể chấp nhận theo SLO trong khoảng thời gian đó. Khi ngân sách lỗi cạn nhanh, nhóm có thể giảm tốc độ phát hành, ưu tiên độ tin cậy hoặc tập trung xử lý nguyên nhân gây lỗi. Cách phản ứng phải được thống nhất trước, tránh đợi đến lúc có sự cố mới tranh luận.

SLO chỉ hữu ích cho readiness khi nhóm có thể quan sát nó trong production, biết ai theo dõi và có hành động cụ thể khi xu hướng xấu đi. Mục tiêu được viết trong tài liệu nhưng không đo được hoặc không gắn với quyết định vận hành chưa phải bằng chứng đầy đủ.

### 3.3. Năng lực hệ thống và giới hạn tải

Đánh giá năng lực cần trả lời hệ thống có thể phục vụ tải dự kiến trong điều kiện bình thường và khi một thành phần suy giảm hay không. Kiểm thử chỉ ở tải trung bình thường bỏ qua các điểm nghẽn xuất hiện khi lưu lượng tăng đột biến.

Nhóm nên có bằng chứng về:

- Dự báo lưu lượng và tải đỉnh theo mùa vụ, chiến dịch hoặc sự kiện kinh doanh.
- Kết quả kiểm thử tải gần với cấu hình production, gồm dữ liệu, kích thước máy, giới hạn kết nối và phụ thuộc thực tế.
- Headroom còn lại ở CPU, bộ nhớ, kết nối cơ sở dữ liệu, worker, hàng đợi, băng thông và quota của nhà cung cấp.
- Hành vi autoscaling, thời gian mở rộng năng lực và giới hạn tối đa của cơ chế đó.
- Điểm nghẽn và hành vi khi quá tải: từ chối có kiểm soát, xếp hàng, giảm tính năng, giới hạn tốc độ hoặc chuyển sang chế độ suy giảm.
- Khả năng duy trì dịch vụ khi một node, vùng hoặc phụ thuộc quan trọng bị lỗi.

Kết quả kiểm thử cần nêu tải đã tạo, thời lượng, cấu hình, phiên bản, điều kiện môi trường và ngưỡng chấp nhận. Một biểu đồ cho thấy CPU thấp trong một lần chạy ngắn không chứng minh hệ thống chịu được tải đỉnh kéo dài. Tương tự, autoscaling không phải câu trả lời nếu quota hoặc phụ thuộc bên dưới không thể mở rộng theo.

### 3.4. Quan sát được và cảnh báo có thể hành động

Khả năng quan sát (observability) thường kết hợp metrics, logs và traces. Ba nguồn này giúp trả lời các câu hỏi khác nhau: chỉ số cho biết điều gì đang thay đổi, log ghi lại sự kiện cụ thể, còn trace thể hiện đường đi của một yêu cầu qua nhiều thành phần.

Dashboard cần giúp đội trực nhận biết sức khỏe dịch vụ và các luồng nghiệp vụ chính. Cảnh báo cần chỉ ra triệu chứng có ý nghĩa với người dùng hoặc nguy cơ sắp vượt giới hạn, có mức độ ưu tiên, người nhận và hành động tiếp theo. Cảnh báo quá nhiều, trùng lặp hoặc không có người nhận làm giảm khả năng phản ứng dù hệ thống có nhiều telemetry.

Để xác nhận cảnh báo sẵn sàng sử dụng, hãy kiểm tra toàn bộ đường đi: điều kiện kích hoạt, bộ định tuyến, kênh thông báo, lịch trực, xác nhận tiếp nhận và nội dung hướng dẫn. Có thể chủ động tạo một cảnh báo thử trong môi trường và thời điểm được kiểm soát để xác minh người trực thực sự nhận được thông báo. Với cảnh báo SLO, nhóm nên hiểu tốc độ tiêu thụ ngân sách lỗi và mức độ khẩn cấp tương ứng.

Log và trace cũng cần tuân thủ chính sách dữ liệu: không ghi secret, token hoặc dữ liệu cá nhân không cần thiết; quyền truy cập phải phù hợp; thời gian lưu trữ và khả năng truy vấn phải đáp ứng nhu cầu điều tra.

### 3.5. Runbook và khả năng ứng phó sự cố

Runbook mô tả cách xử lý một tình huống vận hành cụ thể. Một runbook hữu ích cần có dấu hiệu nhận biết, bước kiểm tra ban đầu, lệnh hoặc dashboard cần dùng, điều kiện chuyển cấp, hành động giảm tác động, cách xác minh phục hồi và cách hoàn tất xử lý.

Với mỗi tình huống quan trọng, runbook nên làm rõ:

- Triệu chứng nào kích hoạt quy trình và mức độ nghiêm trọng dự kiến.
- Cách xác định phạm vi ảnh hưởng và phân biệt lỗi ứng dụng, hạ tầng hay phụ thuộc.
- Hành động an toàn đầu tiên, bao gồm điều kiện dừng nếu thao tác có thể làm tình hình xấu hơn.
- Cách rollback, tắt feature flag, chuyển traffic hoặc giảm tải; ai được quyền thực hiện.
- Khi nào cần gọi đội phụ thuộc, nhà cung cấp hoặc người quản lý sự cố.
- Tiêu chí xác nhận dịch vụ đã phục hồi và cách cập nhật cho bên liên quan.
- Nơi lưu timeline, quyết định và dữ liệu phục vụ phân tích sau sự cố.

Runbook cần được thử bởi người có thể phải sử dụng nó khi trực. Việc tác giả đọc lại tài liệu không thay thế một lần diễn tập. Nếu các bước không còn đúng với phiên bản hiện tại, thiếu quyền truy cập hoặc tham chiếu đến dashboard đã bị xóa, runbook phải được cập nhật trước khi được coi là bằng chứng readiness.

### 3.6. Khả năng phục hồi, triển khai và bảo vệ dữ liệu

Sẵn sàng vận hành còn phụ thuộc vào khả năng phục hồi sau lỗi và triển khai thay đổi an toàn. Nhóm cần hiểu mục tiêu RTO (thời gian mục tiêu để khôi phục dịch vụ) và RPO (mức mất dữ liệu tối đa có thể chấp nhận), nếu các mục tiêu này áp dụng cho dịch vụ. Backup chỉ có giá trị khi đã thử khôi phục và xác minh dữ liệu sau phục hồi.

Các bằng chứng có thể gồm:

- Kết quả thử restore backup, thời gian thực tế và mức dữ liệu phục hồi.
- Kết quả diễn tập failover hoặc mất một phụ thuộc quan trọng.
- Kế hoạch rollback hoặc roll-forward cho ứng dụng, cấu hình và schema dữ liệu.
- Cách triển khai theo từng đợt, canary hoặc chuyển traffic có kiểm soát.
- Quy trình quản lý secret, quyền truy cập tối thiểu, audit log và xử lý thông tin nhạy cảm.
- Cách xác minh tương thích giữa phiên bản cũ và mới trong thời gian triển khai.

Một phương án rollback chưa được kiểm tra có thể không hoạt động khi schema đã thay đổi hoặc dữ liệu mới không tương thích. Với migration không thể đảo ngược đơn giản, nhóm cần nêu rõ chiến lược phục hồi, điều kiện chuyển tiếp và người có quyền quyết định.

## 4. Tổ chức Operational Readiness Review dựa trên bằng chứng

ORR là buổi đánh giá có cấu trúc để xác định dịch vụ đã có năng lực vận hành cần thiết hay còn rủi ro phải xử lý. Người tham gia thường gồm chủ sở hữu dịch vụ, đại diện đội trực, kỹ sư phát triển, vận hành/nền tảng và các đội phụ thuộc có liên quan. Thành phần cụ thể tùy mức độ quan trọng và rủi ro của dịch vụ.

Một ORR hiệu quả có thể được tổ chức theo các bước sau.

### Bước 1: Xác định phạm vi và tiêu chí quyết định

Ghi rõ dịch vụ, phiên bản, môi trường, luồng nghiệp vụ, tải dự kiến, phụ thuộc và đội tiếp nhận. Thống nhất trước tiêu chí bắt buộc, ai có quyền đưa ra quyết định và loại rủi ro nào cần được chuyển cấp. Tiêu chí phải tương xứng với mức độ ảnh hưởng của dịch vụ; một dịch vụ xử lý giao dịch trọng yếu cần mức bằng chứng khác với một công cụ nội bộ ít quan trọng.

### Bước 2: Chuẩn bị gói bằng chứng

Gói bằng chứng thường có các tài liệu hoặc liên kết sau:

| Nhóm | Bằng chứng cần chuẩn bị | Câu hỏi cần trả lời |
|---|---|---|
| Quyền sở hữu | Service owner, lịch trực, escalation path, danh bạ đội phụ thuộc | Ai nhận trách nhiệm khi có sự cố và liên hệ bằng cách nào? |
| SLI/SLO | Định nghĩa chỉ số, dashboard, lịch sử đo, cảnh báo SLO | Nhóm biết dịch vụ đang đáp ứng trải nghiệm người dùng bằng cách nào? |
| Năng lực | Dự báo tải, kết quả load test, giới hạn và quota | Hệ thống chịu được tải dự kiến và biết suy giảm có kiểm soát ra sao? |
| Quan sát và cảnh báo | Dashboard, rule cảnh báo, kết quả thử thông báo | Sự cố được phát hiện và chuyển đến đúng người như thế nào? |
| Runbook và ứng phó | Runbook, kết quả diễn tập, kênh liên lạc sự cố | Đội trực có thể chẩn đoán, giảm tác động và phối hợp không? |
| Phục hồi | Kết quả restore, failover, rollback hoặc roll-forward | Dịch vụ và dữ liệu được phục hồi trong giới hạn đã thống nhất không? |
| Bảo mật và dữ liệu | Quyền truy cập, secret, audit, chính sách log | Dịch vụ được vận hành với quyền và cách xử lý dữ liệu phù hợp không? |
| Triển khai | Kế hoạch release, canary, migration, tiêu chí dừng | Nhóm có thể phát hành và dừng thay đổi an toàn không? |

Mỗi bằng chứng nên có nguồn tham chiếu, người sở hữu, thời điểm cập nhật, phạm vi phiên bản và kết quả mong đợi. Ưu tiên liên kết đến kết quả kiểm thử, dashboard hoặc hồ sơ vận hành gốc để người đánh giá có thể kiểm tra lại. Một câu khẳng định như “đã test backup” không đủ nếu không có ngày thử, phạm vi dữ liệu và kết quả restore.

### Bước 3: Kiểm tra tính phù hợp và độ tin cậy của bằng chứng

Người đánh giá cần kiểm tra:

- **Đúng phạm vi:** bằng chứng có áp dụng cho phiên bản, cấu hình, môi trường và phụ thuộc đang được xem xét không?
- **Đủ mới:** có thay đổi nào xảy ra sau thời điểm kiểm thử khiến kết quả không còn đại diện không?
- **Có thể kiểm chứng:** có kết quả, log, liên kết hoặc người chịu trách nhiệm để xác nhận không?
- **Đủ bao phủ:** bằng chứng có kiểm tra cả tình huống lỗi và phục hồi, hay chỉ chứng minh đường đi bình thường?
- **Có người chịu trách nhiệm:** ai cập nhật bằng chứng khi hệ thống thay đổi và ai xử lý khi tiêu chí không đạt?

Nếu bằng chứng thiếu hoặc không khớp, ghi rõ khoảng trống và tác động. Không nên suy ra “đạt” từ việc chưa thấy sự cố; không có dữ liệu có thể chỉ có nghĩa là nhóm chưa phát hiện được vấn đề.

### Bước 4: Thử các thao tác vận hành trọng yếu

Tùy mức rủi ro, ORR có thể yêu cầu thực hiện trực tiếp một số kiểm tra: kích hoạt cảnh báo thử, xác minh lịch trực nhận thông báo, chạy một phần quy trình runbook, diễn tập sự cố, kiểm tra rollback hoặc thực hiện restore trong môi trường phù hợp. Những bài thử này kiểm tra khả năng thực thi, không chỉ sự tồn tại của tài liệu.

Thao tác cần được lên kế hoạch, giới hạn phạm vi và có tiêu chí dừng rõ ràng để tránh gây ảnh hưởng ngoài dự kiến. Nếu chưa thể thử trên production, cần nêu môi trường thay thế và giới hạn mà kết quả thử có thể chứng minh.

### Bước 5: Ra quyết định và ghi nhận ngoại lệ

Kết quả ORR có thể được ghi nhận theo các trạng thái đã thống nhất. Với mỗi khoảng trống, cần nêu mức độ rủi ro, tác động, biện pháp giảm thiểu, người phụ trách và hạn hoàn thành. Nếu cho phép tiếp tục với điều kiện, người có thẩm quyền phải chấp nhận rủi ro một cách rõ ràng; ngoại lệ nên có ngày hết hạn hoặc điều kiện buộc phải đánh giá lại.

Một số khoảng trống thường cần chặn phát hành hoặc chuyển cấp trước khi quyết định, chẳng hạn không có đội nhận cảnh báo, không thể khôi phục dữ liệu trọng yếu, không có phương án xử lý lỗi ở phụ thuộc bắt buộc hoặc không đáp ứng giới hạn an toàn đã cam kết. Quyền chấp nhận rủi ro phải theo chính sách của tổ chức và mức độ ảnh hưởng của dịch vụ.

### Bước 6: Bàn giao và theo dõi hành động

Biên bản ORR cần lưu kết luận, phạm vi, bằng chứng đã xem, người tham gia, quyết định, ngoại lệ, hành động tiếp theo và ngày xem xét lại. Khi bàn giao, đội vận hành cần biết dashboard nào cần theo dõi, runbook ở đâu, ai là người liên hệ và cách kích hoạt quy trình sự cố.

Một quyết định “sẵn sàng” không kết thúc trách nhiệm của nhóm phát triển. Chủ sở hữu dịch vụ vẫn phải cập nhật tài liệu, theo dõi SLO, sửa cảnh báo và phối hợp xử lý các hành động còn mở.

## 5. Duy trì trạng thái sau khi đưa vào production

Sau khi phát hành, trạng thái sẵn sàng cần được cập nhật theo tín hiệu từ vận hành và thay đổi của hệ thống. Có thể tổ chức vòng phản hồi như sau:

```mermaid
flowchart TD
    A[Thay đổi dịch vụ hoặc môi trường] --> B[Đánh giá ảnh hưởng và giả định]
    B --> C{Bằng chứng hiện tại còn phù hợp?}
    C -->|Có| D[Giữ bằng chứng và theo dõi]
    C -->|Không hoặc chưa rõ| E[Cập nhật kiểm thử, dashboard, runbook]
    E --> F[Review phần bị ảnh hưởng hoặc ORR lại]
    F --> G{Đạt tiêu chí?}
    G -->|Có| H[Cập nhật trạng thái và bàn giao]
    G -->|Không| I[Giảm thiểu rủi ro hoặc chặn thay đổi]
    H --> J[Theo dõi SLI/SLO và sự cố]
    I --> B
    D --> J
    J --> K[Tín hiệu vận hành hoặc thay đổi mới]
    K --> B
```

Nhóm nên kết hợp hai cách kích hoạt đánh giá lại:

- **Theo sự kiện:** khi đổi kiến trúc, cấu hình trọng yếu, nhà cung cấp, tải dự kiến, quyền sở hữu, lịch trực, mục tiêu SLO hoặc có sự cố cho thấy giả định cũ không còn đúng.
- **Theo chu kỳ:** rà soát định kỳ theo mức độ quan trọng và tốc độ thay đổi của dịch vụ. Dịch vụ có rủi ro cao hoặc phụ thuộc thay đổi thường xuyên cần được rà soát thường xuyên hơn.

Không có một khoảng thời gian cố định phù hợp cho mọi dịch vụ. Tổ chức nên đặt chu kỳ dựa trên rủi ro và khả năng thay đổi, đồng thời không đợi đến kỳ rà soát tiếp theo nếu có sự kiện làm mất hiệu lực của bằng chứng.

Một hồ sơ readiness có thể lưu các trường như sau. Đây là ví dụ minh họa về cấu trúc thông tin, không phải schema bắt buộc:

```yaml
service: checkout
environment: production
assessed_version: "2026.12.1"
config_revision: "checkout-prod-42"
assessed_at: "2026-12-01T09:00:00Z"
assessed_by: "platform-operations"
status: ready_with_conditions
scope:
  expected_peak_rps: 1200
  dependencies:
    - payment-provider
    - orders-database
evidence:
  slo_dashboard:
    result: pass
    owner: checkout-team
    verified_at: "2026-11-30"
  alert_delivery_test:
    result: pass
    owner: on-call-team
    verified_at: "2026-11-29"
  database_restore:
    result: pass
    owner: database-team
    verified_at: "2026-11-20"
conditions:
  - action: "Hoàn tất diễn tập failover của payment-provider"
    owner: checkout-team
    due_date: "2026-12-10"
    mitigation: "Giới hạn tỷ lệ traffic qua nhà cung cấp mới"
reassess_on:
  - "Thay đổi timeout hoặc retry của payment-provider"
  - "Tăng tải đỉnh vượt phạm vi đã kiểm thử"
  - "Thay đổi đội trực hoặc chủ sở hữu dịch vụ"
```

Hồ sơ này giúp người tiếp nhận thấy rõ kết luận đang áp dụng cho phiên bản và cấu hình nào, bằng chứng nào đã được kiểm tra, ngoại lệ còn mở và sự kiện nào buộc phải đánh giá lại. Trong hệ thống thực tế, các giá trị phải trỏ đến bằng chứng gốc và quy ước trạng thái của tổ chức.

## 6. Ví dụ: dịch vụ checkout thay đổi nhà cung cấp thanh toán

Giả sử dịch vụ checkout đã hoàn tất ORR trước khi phát hành. Đội có chủ sở hữu và lịch trực; SLO theo dõi tỷ lệ giao dịch thành công và độ trễ; dashboard hiển thị lỗi từ cơ sở dữ liệu và nhà cung cấp; cảnh báo đã được thử; runbook mô tả cách chuyển sang chế độ suy giảm; backup dữ liệu đã được phục hồi thử nghiệm.

Sau một thời gian, nhóm tích hợp thêm nhà cung cấp thanh toán thứ hai để tăng khả năng dự phòng. Thay đổi này làm xuất hiện các câu hỏi vận hành mới:

1. Nhà cung cấp mới có giới hạn request, quota và thời gian phản hồi khác không?
2. Timeout và retry có thể khiến một giao dịch bị gửi nhiều lần hoặc làm tăng tải khi nhà cung cấp chậm không?
3. SLI giao dịch thành công có phân biệt lỗi nội bộ với lỗi của từng nhà cung cấp không?
4. Cảnh báo có nhận diện được lỗi tập trung ở nhà cung cấp mới và chuyển đến đúng đội không?
5. Runbook có hướng dẫn chuyển traffic, dừng tích hợp hoặc đối soát giao dịch đang xử lý không?
6. Đội trực có quyền truy cập console và kênh hỗ trợ của nhà cung cấp không?

Kết quả ORR trước đó vẫn có giá trị với những phần không bị ảnh hưởng, chẳng hạn quy trình trực chung hoặc kiểm thử restore cơ sở dữ liệu. Tuy nhiên, bằng chứng về phụ thuộc thanh toán, SLO, cảnh báo, giới hạn tải và runbook cần được bổ sung hoặc chạy lại. Nếu chưa kiểm tra được hành vi khi nhà cung cấp mới chậm hoặc trả lỗi, nhóm không nên mặc định rằng dịch vụ vẫn giữ nguyên trạng thái sẵn sàng.

Giả sử nhóm quyết định phát hành có điều kiện với tỷ lệ traffic giới hạn, có người trực theo dõi, cảnh báo riêng và phương án chuyển traffic về nhà cung cấp cũ. Điều kiện này phải có người phê duyệt, tiêu chí tăng traffic và thời điểm hết hạn. Sau khi hoàn tất kiểm thử failover và xác nhận các SLO trong phạm vi tải mới, nhóm cập nhật hồ sơ và trạng thái. Nếu trong quá trình theo dõi xuất hiện lỗi lặp giao dịch hoặc ngân sách lỗi giảm nhanh, nhóm cần đánh giá lại ngay cả khi chưa đến kỳ ORR định kỳ.

Ví dụ này cho thấy trạng thái readiness được duy trì bằng cách giữ các giả định khớp với hệ thống thực tế, làm mới bằng chứng khi giả định thay đổi và chuyển quyết định đến đúng người khi rủi ro vượt giới hạn.

## 7. Những sai lầm làm đánh giá readiness mất giá trị

- **Coi checklist đã đánh dấu là bằng chứng:** mỗi tiêu chí cần kết quả kiểm tra, nguồn tham chiếu, phạm vi và người chịu trách nhiệm.
- **Chỉ đánh giá một lần trước go-live:** thay đổi sau phát hành có thể làm sai lệch giả định về tải, phụ thuộc, cảnh báo hoặc đội hỗ trợ.
- **Dùng tài liệu cũ:** runbook, danh bạ, dashboard và kết quả kiểm thử phải khớp với cấu hình hiện tại.
- **Chỉ kiểm tra đường đi bình thường:** readiness cần xem cả lỗi phụ thuộc, quá tải, rollback, restore và phối hợp sự cố.
- **Đồng nhất có telemetry với có khả năng phản ứng:** cảnh báo phải đến đúng người và dẫn đến hành động cụ thể.
- **Để ngoại lệ không có hạn:** rủi ro được chấp nhận cần người phê duyệt, biện pháp giảm thiểu, hạn xử lý và điều kiện xem xét lại.
- **Không gắn SLO với quyết định:** chỉ số không có người theo dõi hoặc không có hành động khi xấu đi sẽ khó hỗ trợ vận hành.
- **Không kiểm tra quyền và đường bàn giao:** đội trực cần quyền truy cập thực tế, kênh hỗ trợ và quyền quyết định tương ứng.

Khi phát hiện một trong các vấn đề này, chủ sở hữu dịch vụ cần xác định phần readiness bị ảnh hưởng, cập nhật bằng chứng và quyết định có cần giới hạn phát hành, giảm tải hoặc chuyển cấp hay không. Nếu trạng thái hiện tại không còn được chứng minh, hãy ghi nhận là chưa xác định hoặc chưa sẵn sàng cho đến khi khoảng trống được xử lý.

Việc duy trì readiness là trách nhiệm liên tục của chủ sở hữu dịch vụ và các đội tham gia vận hành. ORR tạo ra một quyết định có căn cứ tại một thời điểm; thay đổi, dữ liệu production và kết quả ứng phó sự cố tiếp tục cung cấp bằng chứng để giữ quyết định đó đúng với thực tế.
