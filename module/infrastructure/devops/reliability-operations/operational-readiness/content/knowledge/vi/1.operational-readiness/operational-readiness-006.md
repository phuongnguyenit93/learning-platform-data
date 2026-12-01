# Nhận diện con người, quy trình, kỹ thuật và bằng chứng cần chuẩn bị

Một dịch vụ chỉ sẵn sàng đưa vào production khi tổ chức có thể sở hữu, vận hành, quan sát, hỗ trợ và khôi phục dịch vụ trong những điều kiện thực tế. Việc ứng dụng khởi động thành công hoặc vượt qua kiểm thử chức năng mới chứng minh được một phần nhỏ của yêu cầu đó. Đội ngũ còn phải biết ai chịu trách nhiệm khi có sự cố, cách thay đổi và quay lui phiên bản, cách phát hiện suy giảm, giới hạn tải mà hệ thống có thể xử lý, cũng như cách khôi phục dữ liệu và các phụ thuộc quan trọng.

Operational Readiness Review (ORR) là buổi đánh giá có cấu trúc để kiểm tra các năng lực này trước khi phát hành hoặc trước một thay đổi có ảnh hưởng lớn. ORR dựa trên bằng chứng có thể kiểm tra: cấu hình đang chạy, kết quả kiểm thử, dashboard, cảnh báo, runbook, biên bản diễn tập và quyết định của người có trách nhiệm. Một câu trả lời “đã chuẩn bị” chỉ có giá trị khi người đánh giá có thể xác minh nó.

Bài học này trình bày bốn nhóm cần chuẩn bị: con người, quy trình, kỹ thuật và bằng chứng. Các nhóm liên kết với nhau. Có cảnh báo mà không có người trực thì cảnh báo không tạo ra phản ứng; có runbook mà chưa từng thử thì chưa chứng minh được khả năng xử lý; có người sở hữu nhưng không có quyền truy cập cần thiết thì việc khắc phục vẫn có thể bị đình trệ.

## 1. Mục tiêu và phạm vi đánh giá

Khi đánh giá mức sẵn sàng vận hành, cần trả lời được những câu hỏi sau:

- **Ai sở hữu dịch vụ?** Ai chịu trách nhiệm cuối cùng về độ tin cậy, ai xử lý kỹ thuật, ai trực ngoài giờ và ai có quyền quyết định khi cần dừng phát hành?
- **Đội ngũ sẽ vận hành theo quy trình nào?** Làm thế nào để triển khai, quay lui, phân loại sự cố, thông báo, chuyển cấp và rút kinh nghiệm?
- **Hệ thống có năng lực kỹ thuật phù hợp không?** Dịch vụ có thể quan sát, chịu tải, chống lỗi phụ thuộc, bảo vệ dữ liệu và khôi phục trong giới hạn đã cam kết không?
- **Bằng chứng nào hỗ trợ quyết định?** Kết quả nào đã được đo, kiểm thử hoặc diễn tập; bằng chứng được tạo khi nào, thuộc phiên bản nào và ai xác nhận?

Phạm vi cần bao gồm dịch vụ và những phụ thuộc có thể ảnh hưởng đáng kể đến hoạt động của dịch vụ. Các phụ thuộc thường gặp gồm cơ sở dữ liệu, hàng đợi, bộ nhớ đệm, hệ thống định danh, dịch vụ thanh toán, DNS, mạng, nền tảng container, dịch vụ đám mây và nhà cung cấp bên ngoài. Một dịch vụ có thể hoạt động tốt khi chạy độc lập nhưng vẫn không sẵn sàng nếu một phụ thuộc quan trọng không có phương án xử lý khi gián đoạn.

Mức độ đánh giá phải tương xứng với rủi ro. Dịch vụ xử lý giao dịch quan trọng, dữ liệu nhạy cảm hoặc lưu lượng lớn cần bằng chứng sâu hơn một công cụ nội bộ ít người dùng. Tuy vậy, mọi dịch vụ production đều cần có chủ sở hữu, cách liên hệ khi có sự cố, khả năng quan sát cơ bản và phương án khôi phục phù hợp.

## 2. Nhóm con người: quyền sở hữu và năng lực phản ứng

### 2.1. Xác định người chịu trách nhiệm

Mỗi dịch vụ cần có một đầu mối chịu trách nhiệm xuyên suốt vòng đời vận hành. Trách nhiệm này không nhất thiết thuộc về một cá nhân duy nhất, nhưng phải có vai trò rõ ràng và người thay thế khi người chính vắng mặt.

| Vai trò | Trách nhiệm chính cần xác định |
|---|---|
| Service owner | Chịu trách nhiệm tổng thể về sức khỏe dịch vụ, ưu tiên rủi ro và kế hoạch cải thiện độ tin cậy |
| Technical owner | Nắm kiến trúc, cấu hình, triển khai, phụ thuộc và hướng xử lý kỹ thuật |
| Product hoặc business owner | Xác định mức ảnh hưởng đến người dùng, ưu tiên nghiệp vụ và thông điệp khi gián đoạn |
| On-call primary | Tiếp nhận cảnh báo, đánh giá ban đầu và điều phối xử lý trong ca trực |
| On-call secondary hoặc escalation contact | Hỗ trợ khi sự cố vượt khả năng hoặc quyền hạn của người trực chính |
| Platform, security, data hoặc network owner | Hỗ trợ các nền tảng và miền kỹ thuật mà dịch vụ phụ thuộc |
| Support hoặc customer-facing team | Tiếp nhận phản ánh, cập nhật tình trạng và chuyển thông tin có cấu trúc đến đội kỹ thuật |

Không phải dịch vụ nào cũng cần một người riêng cho từng vai trò. Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng phải công khai sự kiêm nhiệm, phạm vi quyền hạn và người dự phòng. Tránh ghi tên một nhóm chung chung như “Engineering” mà không có kênh liên hệ hoặc cơ chế chuyển cấp cụ thể.

### 2.2. Làm rõ quyền quyết định và chuyển cấp

Đội ngũ cần thống nhất ai có thể:

- Dừng hoặc hoãn một đợt phát hành khi điều kiện an toàn không đạt.
- Kích hoạt quy trình ứng phó sự cố và xác định mức độ nghiêm trọng.
- Yêu cầu hỗ trợ từ nhóm nền tảng, bảo mật, dữ liệu hoặc nhà cung cấp.
- Tắt tính năng, giảm tải, chuyển vùng hoặc thực hiện biện pháp giảm thiểu đã được phê duyệt.
- Phê duyệt quay lui, khôi phục dữ liệu hoặc thay đổi khẩn cấp.
- Gửi thông báo trạng thái cho người dùng và các bên liên quan.

Ma trận RACI có thể giúp làm rõ trách nhiệm: Responsible là người trực tiếp thực hiện; Accountable là người chịu trách nhiệm cuối cùng; Consulted là bên cần tham vấn; Informed là bên cần được thông báo. Mỗi hoạt động nên có một đầu mối Accountable rõ ràng. Nếu nhiều nhóm cùng tham gia, cần chỉ rõ điểm bàn giao để tránh tình trạng mọi người đều nghĩ nhóm khác đang xử lý.

### 2.3. Bảo đảm khả năng trực và quyền truy cập

Lịch trực phải phù hợp với mức độ quan trọng và thời gian hỗ trợ đã cam kết. Cần kiểm tra rằng người trực biết cách nhận cảnh báo, có thể liên hệ người hỗ trợ và có đủ quyền truy cập để thực hiện các thao tác được giao. Quyền truy cập phải theo nguyên tắc tối thiểu cần thiết; thao tác đặc quyền cần có kiểm soát và dấu vết kiểm toán.

Trước khi bàn giao, hãy xác minh các điểm thực tế: kênh liên lạc còn hoạt động, lịch trực có người nhận, tài khoản đã được cấp, quyền truy cập không phụ thuộc vào tài khoản cá nhân sắp hết hạn, và quy trình xin quyền khẩn cấp có thể đáp ứng thời gian xử lý. Nếu dịch vụ phụ thuộc vào nhà cung cấp, phải có thông tin hợp đồng hoặc kênh hỗ trợ, mã dịch vụ cần thiết và đường chuyển cấp.

### 2.4. Chuẩn bị kiến thức vận hành

Người trực không nhất thiết phải biết mọi chi tiết triển khai, nhưng cần hiểu mục đích dịch vụ, các luồng quan trọng, dấu hiệu suy giảm, tác động của các phụ thuộc và những hành động an toàn có thể thực hiện. Đội ngũ cần có buổi bàn giao, hướng dẫn truy cập dashboard và runbook, cùng diễn tập phù hợp với mức rủi ro. Một buổi bàn giao chỉ được xem là hoàn tất khi người nhận có thể tìm đúng thông tin và thực hiện được các bước cơ bản mà không phải phụ thuộc vào trí nhớ của người xây dựng.

## 3. Nhóm quy trình: cách đội ngũ vận hành dịch vụ

### 3.1. Quy trình phát hành và thay đổi

Quy trình thay đổi cần quy định cách lập kế hoạch, đánh giá ảnh hưởng, kiểm tra, phê duyệt, triển khai và xác minh sau triển khai. Với thay đổi có rủi ro cao, cần xác định trước điều kiện dừng, ngưỡng kích hoạt quay lui, người ra quyết định và cách thông báo.

Một kế hoạch phát hành có thể kiểm tra được thường nêu rõ:

1. Phiên bản, cấu hình, schema dữ liệu và thành phần sẽ thay đổi.
2. Phạm vi ảnh hưởng, phụ thuộc liên quan và nhóm người dùng có thể bị tác động.
3. Kết quả kiểm thử cần đạt trước khi phát hành.
4. Cách triển khai theo từng bước, chẳng hạn canary hoặc tăng dần tỷ lệ lưu lượng.
5. Chỉ số cần theo dõi trong và sau phát hành.
6. Điều kiện tiếp tục, tạm dừng hoặc quay lui.
7. Người điều phối, người thực hiện và kênh cập nhật trạng thái.

Quay lui cần được đánh giá cùng với thay đổi dữ liệu. Việc đưa binary về phiên bản cũ không tự động đảo ngược một migration đã phá vỡ tính tương thích. Khi không thể quay lui an toàn, cần có phương án sửa tiến, khôi phục dữ liệu hoặc triển khai theo các bước tương thích ngược.

### 3.2. Quy trình ứng phó sự cố

Quy trình ứng phó sự cố nên thống nhất các bước tiếp nhận, xác nhận, phân loại, điều phối, giảm thiểu, khôi phục, truyền thông và kết thúc sự cố. Tài liệu cần trả lời được:

- Sự kiện nào được xem là sự cố và ai có quyền kích hoạt quy trình?
- Các mức độ nghiêm trọng được định nghĩa theo ảnh hưởng nào đến người dùng hoặc nghiệp vụ?
- Ai giữ vai trò incident commander hoặc điều phối chính khi sự cố lớn?
- Kênh trao đổi nội bộ và kênh cập nhật cho người dùng là gì?
- Khi nào cần chuyển cấp sang đội nền tảng, bảo mật, dữ liệu hoặc nhà cung cấp?
- Ai xác nhận dịch vụ đã phục hồi và theo dõi nguy cơ tái diễn?
- Khi nào cần tổ chức post-incident review và theo dõi hành động khắc phục?

Nên tách người điều phối sự cố khỏi người trực tiếp thực hiện thay đổi kỹ thuật khi quy mô sự cố đủ lớn. Cách phân vai này giúp một người giữ bức tranh tổng thể, quản lý thời gian và truyền thông trong khi các kỹ sư tập trung điều tra.

### 3.3. Các quy trình vận hành liên quan

Tùy dịch vụ, cần chuẩn bị quy trình cho các hoạt động sau:

- **Quản lý dung lượng:** theo dõi xu hướng tăng trưởng, dự báo nhu cầu, xử lý khi gần chạm quota hoặc giới hạn tài nguyên.
- **Sao lưu và khôi phục:** xác định dữ liệu cần sao lưu, lịch sao lưu, thời gian lưu, quyền truy cập bản sao và cách kiểm tra khả năng phục hồi.
- **Khôi phục thảm họa:** xác định tình huống cần chuyển vùng hoặc khôi phục toàn hệ thống, thứ tự phục hồi và cách phối hợp giữa các nhóm.
- **Lỗ hổng và bản vá:** phân loại mức độ ưu tiên, thời hạn xử lý, quy trình cập nhật khẩn cấp và xác minh sau cập nhật.
- **Quản lý chứng thư và bí mật:** theo dõi hạn dùng, luân chuyển khóa, thu hồi quyền và xử lý khi bí mật bị lộ.
- **Quản lý dữ liệu:** xử lý migration, lưu giữ, xóa, truy xuất và yêu cầu liên quan đến quyền riêng tư.
- **Yêu cầu hỗ trợ:** tiếp nhận, phân loại, chuyển nhóm và phản hồi các yêu cầu vận hành thường ngày.

Không cần tạo một tài liệu dài cho từng quy trình nếu thao tác đơn giản. Điều quan trọng là người có trách nhiệm biết quy trình ở đâu, điều kiện nào kích hoạt nó và phải làm gì tiếp theo.

## 4. Nhóm kỹ thuật: năng lực để quan sát, chịu lỗi và phục hồi

### 4.1. Kiến trúc và phụ thuộc

Tài liệu kiến trúc vận hành cần thể hiện các thành phần chính, luồng dữ liệu, điểm vào, vùng triển khai, kho dữ liệu và phụ thuộc bên ngoài. Với mỗi phụ thuộc quan trọng, hãy xác định:

- Mục đích và mức độ quan trọng đối với luồng nghiệp vụ.
- Chủ sở hữu và cách liên hệ khi phụ thuộc gặp lỗi.
- Timeout, retry, giới hạn kết nối và hành vi khi phụ thuộc không khả dụng.
- Cách phát hiện lỗi, giảm tác động và phục hồi.
- Ràng buộc về quota, giới hạn tốc độ, vùng triển khai hoặc SLA của nhà cung cấp.

Sơ đồ cần phản ánh kiến trúc thực tế đang chạy, bao gồm các điểm lỗi tập trung và ranh giới tin cậy. Nếu sơ đồ chỉ mô tả thiết kế dự kiến, phải ghi rõ phần nào chưa được triển khai hoặc chưa được xác minh.

### 4.2. Quan sát hệ thống và cảnh báo

Khả năng quan sát cần giúp đội vận hành trả lời ba câu hỏi: dịch vụ có đang hoạt động đúng không, người dùng đang chịu ảnh hưởng gì, và nguyên nhân có thể nằm ở đâu. Bộ tín hiệu thường gồm:

- **Metrics:** số lượng yêu cầu, tỷ lệ lỗi, độ trễ, mức sử dụng CPU/bộ nhớ, độ sâu hàng đợi, số kết nối và các chỉ số nghiệp vụ quan trọng.
- **Logs:** sự kiện có cấu trúc, thời điểm, mức độ, mã tương quan và thông tin đủ để điều tra mà không làm lộ bí mật hoặc dữ liệu cá nhân.
- **Traces:** đường đi của một yêu cầu qua các thành phần, thời gian ở từng chặng và các lời gọi phụ thuộc.
- **Synthetic checks hoặc health checks:** kiểm tra định kỳ luồng quan trọng và trạng thái thành phần, với phân biệt rõ kiểm tra sống, sẵn sàng nhận tải và kiểm tra nghiệp vụ.

SLI (Service Level Indicator) là chỉ số đo trải nghiệm hoặc độ tin cậy của dịch vụ. SLO (Service Level Objective) là mục tiêu đặt ra cho SLI trong một khoảng thời gian. SLA là cam kết dịch vụ có thể mang tính hợp đồng với người dùng hoặc khách hàng. Ba khái niệm có liên quan nhưng không thay thế nhau: SLI là phép đo, SLO là mục tiêu nội bộ hoặc vận hành, còn SLA là cam kết đã thỏa thuận.

Ví dụ, một SLI về tính sẵn sàng có thể đo tỷ lệ yêu cầu hợp lệ được xử lý thành công trên tổng số yêu cầu hợp lệ. SLO có thể đặt mục tiêu 99,9% trong cửa sổ 30 ngày. Đây chỉ là ví dụ minh họa; mục tiêu thực tế phải dựa trên mức quan trọng của nghiệp vụ, kỳ vọng người dùng, năng lực kỹ thuật và chi phí để đạt mục tiêu đó.

Một SLO hữu ích phải có định nghĩa đo lường rõ: sự kiện nào được tính, sự kiện nào bị loại trừ, nguồn dữ liệu nào được dùng, cửa sổ thời gian là bao lâu và ai chịu trách nhiệm theo dõi. Nếu chỉ số không phản ánh trải nghiệm người dùng, đội ngũ có thể đạt mục tiêu trên dashboard trong khi nghiệp vụ vẫn bị gián đoạn.

Cảnh báo cần gắn với hành động. Mỗi cảnh báo quan trọng nên chỉ rõ điều kiện kích hoạt, mức độ ảnh hưởng, người nhận, runbook liên quan và cách xác nhận đã xử lý. Ưu tiên cảnh báo dựa trên triệu chứng ảnh hưởng đến người dùng hoặc nguy cơ sắp vượt ngưỡng SLO. Cảnh báo quá nhạy, trùng lặp hoặc không có hành động rõ ràng tạo ra mệt mỏi cảnh báo và làm giảm khả năng phát hiện sự cố thật.

Dashboard phục vụ vận hành nên cho thấy sức khỏe tổng thể, xu hướng SLI/SLO, lỗi theo phiên bản, độ trễ, dung lượng và trạng thái các phụ thuộc chính. Người trực phải biết dashboard nào là nguồn thông tin chính và khoảng thời gian nào phù hợp để xem xét.

### 4.3. Năng lực, hiệu năng và giới hạn

Đánh giá năng lực cần bắt đầu từ mô hình tải: lưu lượng trung bình và đỉnh, tỷ lệ đọc/ghi, kích thước dữ liệu, số người dùng đồng thời, mùa vụ, tăng trưởng dự kiến và các đợt tải bất thường. Sau đó đối chiếu với giới hạn của ứng dụng, cơ sở dữ liệu, hàng đợi, kết nối mạng, quota nhà cung cấp và hạ tầng triển khai.

Bằng chứng về năng lực có thể bao gồm:

- Kết quả load test hoặc stress test với kịch bản gần với hành vi thực tế.
- Độ trễ p50/p95/p99, thông lượng và tỷ lệ lỗi ở các mức tải khác nhau.
- Mức sử dụng tài nguyên, giới hạn kết nối, độ sâu hàng đợi và điểm nghẽn quan sát được.
- Cấu hình autoscaling, giới hạn tài nguyên, quota và ngưỡng cảnh báo.
- Dự báo tăng trưởng, biên an toàn và kế hoạch khi chạm giới hạn.

Một bài kiểm thử chỉ có ý nghĩa khi ghi rõ phiên bản, cấu hình, dữ liệu thử, mô hình tải, thời lượng và điều kiện môi trường. Kết quả của môi trường nhỏ hơn production không thể tự động chứng minh production đủ năng lực; cần giải thích cách quy đổi và những giới hạn còn lại.

### 4.4. Khả năng chống lỗi và khôi phục

Thiết kế cần xác định hành vi khi một thành phần chậm, mất kết nối hoặc trả lỗi. Những cơ chế thường dùng gồm timeout, retry có giới hạn và backoff, circuit breaker, bulkhead, giới hạn tốc độ, backpressure, xử lý idempotent và suy giảm chức năng có kiểm soát. Mỗi cơ chế phải được cấu hình phù hợp; retry không giới hạn có thể khuếch đại sự cố và làm quá tải một phụ thuộc đang yếu.

Với dữ liệu, cần phân biệt:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn.

RPO và RTO phải phản ánh nhu cầu nghiệp vụ và được chứng minh bằng thử nghiệm. Có cấu hình backup thành công không đồng nghĩa đã chứng minh có thể khôi phục. Cần thử khôi phục dữ liệu hoặc hệ thống trong phạm vi phù hợp, đo thời gian thực tế và ghi nhận các bước thủ công còn tồn tại.

Kiểm tra cả phương án triển khai và quay lui: artifact có thể truy xuất, cấu hình có thể tái tạo, migration tương thích, feature flag có người quản lý và quy trình phục hồi có thể thực hiện trong thời gian cho phép. Với hệ thống đa vùng hoặc đa cụm, cần thử tình huống mất vùng, lỗi định tuyến hoặc phụ thuộc dùng chung nếu rủi ro yêu cầu.

### 4.5. Bảo mật và bảo vệ dữ liệu

Sẵn sàng vận hành bao gồm khả năng duy trì kiểm soát bảo mật trong hoạt động thường ngày. Cần kiểm tra xác thực và phân quyền, quản lý bí mật, mã hóa khi truyền và khi lưu, phân đoạn mạng, nhật ký kiểm toán, cập nhật bản vá, quét lỗ hổng và quy trình xử lý sự kiện bảo mật.

Logs, traces và dữ liệu kiểm thử không được vô tình chứa mật khẩu, token, khóa bí mật hoặc thông tin cá nhân vượt quá nhu cầu. Cần xác định phân loại dữ liệu, nơi lưu trữ, thời hạn lưu, quyền truy cập và quy trình xử lý khi dữ liệu bị truy cập hoặc tiết lộ trái phép. Các yêu cầu pháp lý hoặc chính sách nội bộ cụ thể phải được xác nhận với người phụ trách phù hợp.

## 5. Nhóm bằng chứng: chứng minh mức sẵn sàng

Bằng chứng giúp chuyển cuộc đánh giá từ nhận định chủ quan sang quyết định có thể kiểm tra. Một bộ bằng chứng tốt cần gắn với đúng dịch vụ, phiên bản và môi trường; có thời điểm tạo; có người chịu trách nhiệm; thể hiện kết quả so với tiêu chí; và có thể truy xuất lại.

### 5.1. Đánh giá chất lượng bằng chứng

Có thể xem xét bằng chứng theo bốn mức:

1. **Được mô tả:** có tài liệu nói rõ thiết kế, quy trình hoặc trách nhiệm dự kiến.
2. **Được cấu hình:** cấu hình hoặc công cụ liên quan đã tồn tại trong môi trường mục tiêu.
3. **Được kiểm thử hoặc diễn tập:** đội ngũ đã thực hiện và ghi nhận kết quả trong một kịch bản có kiểm soát.
4. **Được quan sát trong hoạt động:** có dữ liệu vận hành thực tế chứng minh hành vi của dịch vụ.

Không phải mọi năng lực đều cần dữ liệu production trước lần phát hành đầu tiên. Với dịch vụ mới, có thể dùng kiểm thử tải, kiểm tra tổng hợp, diễn tập, thử nghiệm phục hồi và triển khai canary để bù cho phần dữ liệu thực tế chưa có. Tuy nhiên, cần ghi rõ điều gì đã được chứng minh và điều gì vẫn là giả định cần theo dõi sau phát hành.

Ảnh chụp màn hình đơn lẻ thường yếu hơn liên kết đến dashboard, kết quả pipeline hoặc báo cáo kiểm thử có thể truy xuất. Nếu chỉ có ảnh chụp, cần kèm thời điểm, môi trường, phiên bản và giải thích điều kiện đã quan sát. Tài liệu cũ hoặc bằng chứng từ phiên bản khác không đủ để xác nhận trạng thái hiện tại.

### 5.2. Ma trận bằng chứng tham khảo

| Hạng mục | Bằng chứng nên chuẩn bị | Cách xác minh trong ORR |
|---|---|---|
| Quyền sở hữu | Danh sách owner, lịch trực, kênh liên hệ và ma trận trách nhiệm | Chọn một tình huống sự cố và xác định ai nhận, ai điều phối, ai quyết định |
| Kiến trúc và phụ thuộc | Sơ đồ luồng, danh sách phụ thuộc, chủ sở hữu và giới hạn | Lần theo một yêu cầu quan trọng và nêu hành vi khi từng phụ thuộc lỗi |
| SLI/SLO | Định nghĩa chỉ số, mục tiêu, cửa sổ đo và nguồn dữ liệu | Kiểm tra phép đo, dashboard và cách nhận biết nguy cơ vượt mục tiêu |
| Cảnh báo | Cấu hình cảnh báo, tuyến nhận, mức độ và liên kết runbook | Kích hoạt hoặc mô phỏng cảnh báo và xác nhận đúng người nhận được thông tin |
| Runbook | Hướng dẫn chẩn đoán, giảm thiểu, phục hồi và chuyển cấp | Yêu cầu người trực thực hiện một kịch bản mà không cần tác giả hướng dẫn |
| Năng lực | Mô hình tải, báo cáo load test, giới hạn và dự báo | Đối chiếu tải dự kiến với kết quả và xác định điểm nghẽn |
| Phát hành | Pipeline, kế hoạch triển khai, kiểm tra sau phát hành và phương án quay lui | Xem lại một lần triển khai hoặc diễn tập quy trình quay lui |
| Backup và DR | Chính sách sao lưu, RPO/RTO và kết quả thử khôi phục | Kiểm tra bản sao và kết quả phục hồi gần nhất |
| Bảo mật | Kết quả rà soát quyền, quét lỗ hổng, quản lý bí mật và kiểm soát dữ liệu | Xác minh các phát hiện quan trọng đã có chủ sở hữu và thời hạn xử lý |
| Hỗ trợ và truyền thông | Quy trình tiếp nhận, mẫu thông báo và kênh cập nhật | Mô phỏng việc thông báo khi dịch vụ suy giảm |

Ma trận này là điểm khởi đầu. ORR cần bổ sung bằng chứng theo kiến trúc, mức độ quan trọng và rủi ro riêng của dịch vụ. Không nên đánh dấu hoàn tất chỉ vì một tài liệu có tên phù hợp; người đánh giá cần kiểm tra nội dung và kết quả thực tế.

### 5.3. Quản lý dấu vết và phát hiện khoảng trống

Mỗi bằng chứng nên có tối thiểu các thuộc tính: tên hạng mục, liên kết hoặc vị trí lưu, phiên bản hoặc commit liên quan, môi trường, thời điểm, người sở hữu, kết quả, tiêu chí đạt và các giới hạn đã biết. Với phát hiện chưa đạt, ghi rõ ảnh hưởng, mức ưu tiên, biện pháp giảm thiểu, người chịu trách nhiệm và thời hạn.

Phân biệt rõ ba trạng thái: **đạt** khi tiêu chí được chứng minh; **đạt có điều kiện** khi còn hành động giới hạn rủi ro và có người chịu trách nhiệm; **chưa đạt** khi thiếu bằng chứng hoặc rủi ro vượt mức chấp nhận. “Chưa biết” cũng là một kết quả hợp lệ và cần được xử lý như một khoảng trống, thay vì mặc định là đạt.

## 6. Tổ chức Operational Readiness Review

Một ORR hiệu quả thường đi qua các bước sau:

### Bước 1: Xác định phạm vi và mức rủi ro

Chốt dịch vụ, môi trường, phiên bản, luồng nghiệp vụ quan trọng, dữ liệu được xử lý và phụ thuộc nằm trong phạm vi. Đánh giá mức ảnh hưởng nếu dịch vụ ngừng hoạt động, xử lý sai dữ liệu hoặc bị truy cập trái phép. Phạm vi rõ giúp tránh bỏ sót phụ thuộc và tránh đánh giá lan sang những thành phần không liên quan.

### Bước 2: Thống nhất tiêu chí trước khi xem bằng chứng

Định nghĩa điều kiện tối thiểu về ownership, trực vận hành, SLI/SLO, cảnh báo, runbook, năng lực, bảo mật và phục hồi. Tiêu chí phải có thể kiểm tra và gắn với rủi ro. Nếu thay đổi tiêu chí trong buổi review, cần ghi lại lý do và người chấp thuận.

### Bước 3: Thu thập và kiểm tra bằng chứng

Service owner điều phối việc tập hợp bằng chứng từ các nhóm liên quan. Người đánh giá kiểm tra tính đúng phiên bản, tính mới, phạm vi và kết quả. Các nội dung quan trọng nên được xác minh trực tiếp qua dashboard, pipeline, cấu hình hoặc diễn tập thay vì chỉ đọc mô tả.

### Bước 4: Diễn tập các tình huống có rủi ro cao

Chọn kịch bản đại diện như phụ thuộc chậm, tỷ lệ lỗi tăng, hàng đợi tích tụ, cạn kết nối, triển khai lỗi hoặc cần khôi phục dữ liệu. Quan sát khả năng phát hiện, phân công, chuyển cấp, giảm thiểu và phục hồi. Ghi lại thời gian, điểm vướng và thông tin còn thiếu.

### Bước 5: Ghi nhận phát hiện và quyết định

Mỗi phát hiện cần có mô tả, bằng chứng, tác động, mức ưu tiên, biện pháp xử lý, owner và thời hạn. Có thể nhóm phát hiện thành:

- **Chặn phát hành:** rủi ro nghiêm trọng chưa có biện pháp kiểm soát chấp nhận được, chẳng hạn không có người nhận sự cố, không thể khôi phục dữ liệu quan trọng hoặc lộ bí mật đang hoạt động.
- **Cần xử lý có điều kiện:** có thể phát hành nếu biện pháp giảm thiểu cụ thể đã được áp dụng, có người chịu trách nhiệm và thời hạn hoàn tất rõ ràng.
- **Cải thiện sau phát hành:** vấn đề không chặn phát hành nhưng cần được đưa vào backlog vận hành và theo dõi.

Các nhãn trên là cách phân nhóm tham khảo. Tổ chức cần thống nhất định nghĩa mức độ và quyền chấp nhận rủi ro. Không được biến một phát hiện nghiêm trọng thành “cải thiện sau phát hành” chỉ để đạt quyết định Go.

### Bước 6: Bàn giao và theo dõi sau phát hành

Quyết định Go cần nêu phạm vi, phiên bản, điều kiện, người phê duyệt và thời điểm xem xét lại. Với Go có điều kiện, các hành động phải có owner và hạn hoàn tất. Sau phát hành, theo dõi SLI/SLO, cảnh báo, lỗi theo phiên bản và phản hồi hỗ trợ; đánh giá lại nếu lưu lượng, kiến trúc, phụ thuộc hoặc mức độ quan trọng thay đổi đáng kể.

## 7. Ví dụ minh họa: chuẩn bị đưa Order API vào production

Giả sử một dịch vụ Order API nhận yêu cầu tạo đơn hàng, ghi dữ liệu vào cơ sở dữ liệu và gửi sự kiện sang hàng đợi để các hệ thống khác xử lý. Trước khi phát hành, đội ngũ có thể chuẩn bị như sau:

**Con người:** chỉ định service owner và technical owner; xác định người trực chính, người dự phòng và đầu mối của nhóm cơ sở dữ liệu, nền tảng hàng đợi và hỗ trợ khách hàng. Quy định ai có thể tạm dừng phát hành hoặc tắt luồng xử lý khi có nguy cơ tạo đơn trùng.

**Quy trình:** mô tả các bước phát hành, kiểm tra sau triển khai và quay lui. Vì đơn hàng đã ghi vào cơ sở dữ liệu có thể phát sinh sự kiện không thể thu hồi đơn giản, kế hoạch phải chỉ rõ cách xử lý schema và sự kiện đã phát ra. Quy trình sự cố cần có cách xác định đơn hàng bị kẹt, cách đối soát và người phê duyệt thao tác sửa dữ liệu.

**Kỹ thuật:** theo dõi tỷ lệ tạo đơn thành công, độ trễ xử lý, lỗi cơ sở dữ liệu, độ sâu hàng đợi và tuổi của thông điệp cũ nhất. Dùng khóa idempotency hoặc cơ chế tương đương để hạn chế tạo đơn trùng khi client retry. Đặt timeout và retry có giới hạn cho lời gọi phụ thuộc; có cảnh báo khi hàng đợi tăng kéo dài hoặc tỷ lệ lỗi vượt ngưỡng. Kiểm thử tải với tỷ lệ đọc/ghi và kích thước payload gần với dự kiến.

**Bằng chứng:** lưu kết quả load test gắn với commit và cấu hình; cung cấp dashboard và cấu hình cảnh báo; diễn tập tình huống hàng đợi ngừng tiêu thụ; thử khôi phục bản sao cơ sở dữ liệu trong môi trường phù hợp; kiểm tra người trực có thể tìm runbook và liên hệ đúng nhóm.

Một SLO minh họa có thể đặt mục tiêu tỷ lệ yêu cầu tạo đơn hợp lệ được xử lý thành công trong cửa sổ 30 ngày. Đội ngũ cũng có thể theo dõi tỷ lệ yêu cầu hoàn tất trong giới hạn độ trễ đã thống nhất. Mục tiêu và ngưỡng cảnh báo cần được chủ nghiệp vụ cùng đội kỹ thuật xác nhận dựa trên trải nghiệm khách hàng và năng lực đã đo.

Nếu diễn tập cho thấy cảnh báo hàng đợi đến đúng người nhưng runbook không chỉ cách xác định thông điệp lỗi, ORR phải ghi nhận khoảng trống này. Nếu không có cách ngăn tạo đơn trùng trong lúc retry, đó có thể là rủi ro chặn phát hành tùy mức ảnh hưởng nghiệp vụ. Quyết định cần dựa trên tác động và bằng chứng, không dựa trên số lượng mục checklist đã đánh dấu.

## 8. Checklist chuẩn bị trước buổi ORR

### Con người

- [ ] Có service owner, technical owner và đầu mối nghiệp vụ.
- [ ] Có lịch trực, người dự phòng, kênh liên hệ và quy tắc chuyển cấp.
- [ ] Người trực có quyền truy cập phù hợp và biết cách xin quyền khẩn cấp.
- [ ] Các nhóm phụ thuộc và nhà cung cấp quan trọng có đầu mối hỗ trợ.

### Quy trình

- [ ] Có quy trình phát hành, xác minh sau phát hành và quay lui hoặc sửa tiến.
- [ ] Có quy trình phân loại, điều phối, truyền thông và kết thúc sự cố.
- [ ] Có quy trình cho backup/restore, DR, dung lượng và bản vá khi phù hợp.
- [ ] Có cách ghi nhận post-incident review và theo dõi hành động khắc phục.

### Kỹ thuật

- [ ] Sơ đồ kiến trúc và danh sách phụ thuộc phản ánh hệ thống thực tế.
- [ ] SLI/SLO có định nghĩa, nguồn dữ liệu, cửa sổ đo và owner.
- [ ] Dashboard và cảnh báo quan trọng hoạt động, có người nhận và runbook.
- [ ] Có bằng chứng về tải, giới hạn tài nguyên và kế hoạch tăng trưởng.
- [ ] Có phương án xử lý lỗi phụ thuộc, giảm tải và phục hồi phù hợp.
- [ ] Backup, RPO/RTO và quy trình khôi phục đã được kiểm tra.
- [ ] Quyền truy cập, bí mật, logs và dữ liệu đáp ứng yêu cầu bảo mật.

### Bằng chứng và quyết định

- [ ] Bằng chứng gắn với đúng dịch vụ, phiên bản, môi trường và thời điểm.
- [ ] Kết quả kiểm thử hoặc diễn tập có tiêu chí đạt và giới hạn được ghi nhận.
- [ ] Phát hiện có mức ưu tiên, biện pháp xử lý, owner và thời hạn.
- [ ] Quyết định Go/Go có điều kiện/No-go có người phê duyệt và phạm vi rõ ràng.
- [ ] Có kế hoạch theo dõi sau phát hành và thời điểm đánh giá lại.

## 9. Những sai sót thường gặp

**Có tên owner nhưng không có khả năng liên hệ.** Danh sách trách nhiệm không giúp ích khi thiếu lịch trực, kênh liên lạc hoặc người dự phòng. Hãy kiểm tra một tình huống cụ thể để xác nhận đường chuyển cấp hoạt động.

**Có dashboard nhưng không có cảnh báo hữu ích.** Dashboard chỉ hỗ trợ người chủ động xem. Cảnh báo phải phát hiện tình trạng cần hành động, đến đúng người và liên kết với hướng xử lý.

**Có runbook nhưng chưa ai thử.** Hướng dẫn có thể thiếu quyền truy cập, lệnh đã lỗi thời hoặc giả định sai về kiến trúc. Hãy để người trực thực hiện một kịch bản và cập nhật tài liệu theo kết quả.

**Có backup nhưng chưa thử restore.** Trạng thái job thành công không chứng minh dữ liệu có thể đọc hoặc hệ thống có thể phục hồi trong RTO. Cần thử khôi phục và đo thời gian.

**Có load test nhưng tải thử không giống thực tế.** Kết quả có thể bỏ qua luồng ghi, truy vấn nặng, burst traffic hoặc giới hạn của phụ thuộc. Cần nêu rõ mô hình tải và giới hạn ngoại suy.

**Đặt SLO nhưng không gắn với trải nghiệm người dùng.** Chỉ số hạ tầng có thể ổn định trong khi luồng nghiệp vụ lỗi. Hãy chọn SLI phản ánh điều người dùng cần hoàn thành.

**Coi ORR là thủ tục một lần.** Dịch vụ thay đổi khi thêm tính năng, tăng tải, đổi nhà cung cấp hoặc chuyển vùng. Cần kích hoạt đánh giá lại khi thay đổi làm biến động rủi ro vận hành.

**Bằng chứng cũ hoặc không truy xuất được.** Một báo cáo của phiên bản trước không chứng minh phiên bản hiện tại an toàn. Gắn bằng chứng với commit, cấu hình, môi trường và thời điểm để người khác có thể xác minh.

## 10. Bộ tài liệu bàn giao vận hành

Sau ORR, đội vận hành cần có một bộ thông tin tập trung, dễ tìm và có người duy trì. Tùy quy mô dịch vụ, bộ này thường gồm:

1. Mô tả dịch vụ, luồng nghiệp vụ quan trọng, mức độ quan trọng và owner.
2. Sơ đồ kiến trúc, danh sách phụ thuộc, giới hạn và đầu mối hỗ trợ.
3. Định nghĩa SLI/SLO, dashboard, cảnh báo và hướng dẫn xác minh sức khỏe.
4. Runbook chẩn đoán, giảm thiểu, phục hồi, chuyển cấp và truyền thông.
5. Quy trình triển khai, xác minh, quay lui hoặc sửa tiến.
6. Kết quả kiểm thử năng lực, dự báo tải và ngưỡng tài nguyên.
7. Chính sách backup, kết quả thử restore, RPO/RTO và kế hoạch DR.
8. Thông tin bảo mật, phân quyền, quản lý bí mật và xử lý sự kiện bảo mật.
9. Danh sách phát hiện còn mở, quyết định chấp nhận rủi ro và hành động tiếp theo.

Mỗi tài liệu cần có người sở hữu và được cập nhật khi kiến trúc hoặc quy trình thay đổi. Bộ tài liệu chỉ hữu ích khi người trực có thể tìm thấy nhanh trong lúc chịu áp lực.

## 11. Nguyên tắc ra quyết định

Quyết định sẵn sàng vận hành phải dựa trên mức rủi ro còn lại và bằng chứng hỗ trợ. **Go** phù hợp khi các tiêu chí bắt buộc đã đạt và những rủi ro còn lại nằm trong mức được phép. **Go có điều kiện** chỉ phù hợp khi biện pháp giảm thiểu đã rõ, có owner, thời hạn và cách theo dõi. **No-go** phù hợp khi còn rủi ro nghiêm trọng chưa được kiểm soát hoặc đội ngũ chưa chứng minh được năng lực thiết yếu để vận hành và phục hồi.

Người phê duyệt cần hiểu rõ phạm vi quyết định: dịch vụ nào, phiên bản nào, môi trường nào, điều kiện nào và bằng chứng nào đã được xem xét. Khi có thay đổi đáng kể sau ORR, chẳng hạn đổi kiến trúc, phụ thuộc, mô hình tải hoặc cách xử lý dữ liệu, cần đánh giá lại những tiêu chí bị ảnh hưởng.

Mục tiêu của ORR là bảo đảm tổ chức có thể vận hành dịch vụ một cách có trách nhiệm từ ngày đầu production và tiếp tục cải thiện dựa trên dữ liệu thực tế. Con người biết vai trò, quy trình có thể thực hiện, kỹ thuật có khả năng quan sát và phục hồi, còn bằng chứng giúp mọi bên đưa ra quyết định rõ ràng.
