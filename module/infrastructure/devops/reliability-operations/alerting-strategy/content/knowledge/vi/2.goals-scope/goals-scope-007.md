# Xác định thời gian phát hiện chấp nhận được và khả năng phản ứng

Một chiến lược cảnh báo vận hành chỉ có giá trị khi phát hiện vấn đề đủ sớm để đội ngũ còn thời gian hành động. Vì vậy, trước khi đặt ngưỡng hoặc chọn kênh gửi thông báo, cần xác định hai điều: dịch vụ có thể chịu ảnh hưởng trong bao lâu trước khi rủi ro trở nên không chấp nhận được, và đội vận hành thực tế có thể nhận, hiểu và xử lý cảnh báo nhanh đến mức nào.

Đối với `DEVOPS_ALERTING_STRATEGY`, mục tiêu này phải xuất phát từ tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Một API xử lý giao dịch quan trọng có thể cần phát hiện trong vài phút và có người trực phản ứng ngay. Một tác vụ báo cáo chạy mỗi đêm có thể chấp nhận phát hiện chậm hơn nếu vẫn còn thời gian hoàn thành trước hạn nghiệp vụ. Không có một con số chung phù hợp cho mọi dịch vụ.

## 1. Phân biệt phát hiện, thông báo và phản ứng

Trong một sự cố, nhiều mốc thời gian nối tiếp nhau. Nếu chỉ đo thời điểm rule chuyển sang `firing`, đội ngũ có thể bỏ sót độ trễ ở khâu gửi thông báo, xác nhận hoặc bắt đầu giảm thiểu.

| Mốc | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| Bắt đầu ảnh hưởng (`t0`) | Thời điểm vấn đề bắt đầu tác động tới dịch vụ hoặc người dùng theo định nghĩa đã chọn | Sự cố bắt đầu khi nào và đo bằng tín hiệu nào? |
| Phát hiện (`td`) | Thời điểm hệ thống hoặc người vận hành nhận biết được vấn đề có ý nghĩa | Mất bao lâu để nhận ra sự cố? |
| Cảnh báo tới người nhận (`tn`) | Thời điểm thông báo tới đúng kênh hoặc thiết bị của đội trực | Đường truyền cảnh báo có chậm hoặc thất lạc không? |
| Xác nhận (`ta`) | Thời điểm một người chịu trách nhiệm xác nhận đã nhận và bắt đầu tiếp nhận sự cố | Có người nhận rõ ràng và có phản hồi không? |
| Bắt đầu giảm thiểu (`tm`) | Thời điểm đội xử lý bắt đầu hành động nhằm hạn chế tác động | Đội có đủ quyền, kỹ năng và hướng dẫn để hành động không? |
| Phục hồi (`tr`) | Thời điểm dịch vụ trở lại trạng thái đáp ứng mục tiêu đã xác định | Có bằng chứng xác nhận người dùng đã được phục vụ bình thường không? |

Từ các mốc trên, có thể định nghĩa:

- **Thời gian phát hiện (time to detect):** `td - t0`. Chỉ số này đo thời gian từ khi vấn đề bắt đầu tới khi có nhận biết đủ tin cậy.
- **Độ trễ gửi cảnh báo:** `tn - td`. Khoảng thời gian này phản ánh quá trình chuyển thông báo từ hệ thống cảnh báo tới người nhận.
- **Thời gian xác nhận:** `ta - tn`. Đây là thời gian người trực cần để nhận và xác nhận cảnh báo.
- **Thời gian bắt đầu giảm thiểu:** `tm - ta`. Khoảng này cho thấy đội xử lý cần bao lâu để hiểu tình hình và bắt đầu hành động.
- **Thời gian phục hồi:** `tr - t0`. Đây là thời gian tổng thể người dùng chịu ảnh hưởng, theo cách định nghĩa sự cố của dịch vụ.

Các tổ chức có thể dùng các tên như MTTD, MTTA hoặc MTTR với cách diễn giải hơi khác nhau. Vì vậy, khi đặt mục tiêu hoặc báo cáo, cần ghi rõ điểm bắt đầu, điểm kết thúc và loại sự cố được tính. Không nên so sánh hai nhóm chỉ dựa trên tên chỉ số nếu cách đo khác nhau. Trung bình cũng có thể che giấu những sự cố phát hiện rất chậm; nên xem thêm p50, p90 hoặc p95 và số sự cố vượt mục tiêu.

Phát hiện không đồng nghĩa với khắc phục. Cảnh báo có thể phát ra trong vài giây nhưng người trực không nhận được, không có quyền truy cập hệ thống hoặc không biết bước tiếp theo. Ngược lại, đội ngũ có thể phát hiện qua dashboard hoặc báo cáo của khách hàng trước khi rule tự động kích hoạt. Khi đo hiệu quả, hãy ghi nhận đúng nguồn phát hiện và xem toàn bộ chuỗi từ tác động tới phục hồi.

## 2. Bắt đầu từ mức độ ảnh hưởng và SLO

Mục tiêu thời gian phát hiện cần phản ánh mức độ quan trọng của dịch vụ đối với người dùng và hoạt động kinh doanh. Trước khi chọn một ngưỡng thời gian, hãy trả lời:

1. Hành trình hoặc chức năng nào đang được bảo vệ? Ví dụ: đăng nhập, thanh toán, tạo đơn hàng, đồng bộ dữ liệu hoặc tạo báo cáo.
2. Khi chức năng suy giảm, nhóm người dùng nào bị ảnh hưởng và ở phạm vi nào? Một vùng triển khai, một tenant hay toàn bộ người dùng?
3. Mức ảnh hưởng tăng nhanh đến đâu? Một lỗi kéo dài một phút có thể gây hậu quả lớn với giao dịch trực tiếp nhưng ít nghiêm trọng hơn với tác vụ batch có thể chạy bù.
4. SLI nào thể hiện tác động? Ví dụ tỷ lệ yêu cầu thành công, độ trễ p95, độ mới dữ liệu hoặc thời gian chờ trong hàng đợi.
5. SLO và ngân sách lỗi cho phép bao nhiêu sai lệch trong cửa sổ đánh giá? Một sự cố có thể tiêu thụ ngân sách nhanh tới mức nào?
6. Có yêu cầu nghiệp vụ, hợp đồng hoặc quy định nào đặt giới hạn thời gian phát hiện hay phục hồi không?

SLI nên phản ánh trải nghiệm hoặc kết quả người dùng. CPU, bộ nhớ, dung lượng đĩa, số pod khởi động lại và độ dài hàng đợi là các tín hiệu hữu ích để chẩn đoán hoặc cảnh báo sớm. Tuy nhiên, không nên tự động coi mọi biến động hạ tầng là sự cố có cùng mức ưu tiên. Hãy xác định mối liên hệ giữa tín hiệu đó và nguy cơ không đạt SLO.

SLO cung cấp một giới hạn chất lượng có thể đo được. Ngân sách lỗi (error budget) cho biết phần sai lệch còn được phép trong cửa sổ SLO. Nếu SLO availability là 99,9% và được đo theo thời gian trong một tháng 30 ngày, ngân sách không khả dụng tương đương khoảng 43,2 phút. Con số này chỉ áp dụng cho SLO đo theo thời gian; nếu SLI được tính theo số yêu cầu thì ngân sách phải được tính theo số yêu cầu lỗi được phép.

Không nên dùng toàn bộ ngân sách lỗi để quyết định thời gian phát hiện. Ngân sách còn phải dành cho thời gian xác nhận, điều tra, giảm thiểu, phục hồi và các sự cố khác trong cùng cửa sổ. Mục tiêu phát hiện phải đủ nhỏ để phần thời gian còn lại vẫn cho phép đội ngũ giữ tác động trong giới hạn chấp nhận được.

## 3. Chuyển giới hạn tác động thành mục tiêu thời gian

Một cách thực tế là xác định giới hạn tác động có thể chấp nhận, sau đó chia thời gian thành các phần mà từng khâu có thể kiểm soát. Ví dụ:

`Thời gian ảnh hưởng tối đa = thời gian phát hiện + thời gian gửi + thời gian xác nhận + thời gian bắt đầu giảm thiểu + thời gian phục hồi`

Đây là mô hình lập kế hoạch, không phải giả định rằng mọi sự cố luôn đi qua các bước theo đúng thứ tự hoặc các khoảng thời gian luôn cộng tuyến tính. Trong thực tế, một số hoạt động có thể diễn ra song song. Dù vậy, cách phân rã giúp chỉ ra khâu nào đang tiêu tốn thời gian và ai có thể cải thiện khâu đó.

Ví dụ, giả sử chức năng thanh toán trực tuyến cần bắt đầu xử lý trong vòng vài phút vì lỗi kéo dài có thể làm khách hàng bỏ giao dịch. Đội dịch vụ có thể đặt mục tiêu nội bộ cho sự cố nghiêm trọng như sau:

| Chặng | Mục tiêu minh họa | Cách kiểm soát |
| --- | --- | --- |
| Phát hiện | Trong vòng 2 phút từ khi SLI cho thấy tác động rõ ràng | Chọn cửa sổ ngắn phù hợp, chu kỳ thu thập và đánh giá đủ nhanh |
| Gửi thông báo | Trong vòng 30 giây sau khi alert chuyển sang firing | Kiểm thử receiver, tích hợp pager và đường dự phòng |
| Xác nhận | Trong vòng 2 phút sau khi thông báo tới người trực | Lịch trực có người chính và người dự phòng, quy tắc chuyển cấp rõ ràng |
| Bắt đầu giảm thiểu | Trong vòng 5 phút sau khi xác nhận | Runbook, dashboard, quyền truy cập và quy trình rollback sẵn sàng |
| Phục hồi | Theo mục tiêu phục hồi đã thống nhất cho dịch vụ | Diễn tập, chuẩn bị biện pháp giảm thiểu và xác minh bằng SLI |

Các mốc trên chỉ là ví dụ để minh họa cách phân bổ. Đội sở hữu dịch vụ phải hiệu chỉnh theo mức độ ảnh hưởng, SLO, kiến trúc, khả năng trực và thời gian khắc phục thực tế. Mục tiêu phát hiện 2 phút không có ý nghĩa nếu hệ thống gửi page mất 5 phút hoặc không có người trực vào ban đêm.

Nên đặt mục tiêu theo phân vị và theo loại sự cố, chẳng hạn ít nhất 95% sự cố mức nghiêm trọng được phát hiện trong 2 phút. Mục tiêu này cho phép đánh giá độ tin cậy của hệ thống cảnh báo tốt hơn một giá trị trung bình đơn lẻ. Đồng thời phải theo dõi các trường hợp vượt mục tiêu và phân tích nguyên nhân, thay vì bỏ qua chúng vì phần lớn sự cố khác được phát hiện nhanh.

## 4. Xem xét độ trễ của toàn bộ đường phát hiện

Thời gian phát hiện không chỉ do ngưỡng metric quyết định. Một rule có thể cần chờ nhiều chu kỳ trước khi chuyển sang trạng thái firing, sau đó Alertmanager còn có thể chờ gom nhóm trước khi gửi thông báo.

Các thành phần thường góp phần tạo độ trễ gồm:

- **Chu kỳ thu thập (scrape interval):** hệ thống giám sát lấy mẫu metric theo chu kỳ. Vấn đề xảy ra ngay sau một lần thu thập có thể phải chờ tới lần tiếp theo mới xuất hiện trong dữ liệu.
- **Chu kỳ đánh giá rule (evaluation interval):** biểu thức cảnh báo được tính theo chu kỳ. Rule không nhất thiết được đánh giá ngay khi metric thay đổi.
- **Thời gian duy trì (`for`):** trong Prometheus, điều kiện phải tiếp tục đúng trong khoảng thời gian này trước khi alert chuyển sang `firing`. Giá trị lớn giảm nhiễu do dao động ngắn nhưng làm phát hiện chậm hơn.
- **Thời gian gom nhóm (`group_wait`):** Alertmanager có thể chờ một khoảng để gom các alert liên quan trước khi gửi nhóm đầu tiên.
- **Độ trễ tích hợp và kênh nhận:** webhook, pager, chat hoặc nhà cung cấp bên ngoài có thể gặp độ trễ, lỗi kết nối hoặc giới hạn tốc độ.

Trong trường hợp đơn giản, có thể ước lượng độ trễ phát hiện và gửi ban đầu bằng tổng của độ trễ lấy mẫu, đánh giá rule, thời gian `for`, thời gian `group_wait` và độ trễ tích hợp. Đây là ước lượng bảo thủ để lập ngân sách thời gian; độ trễ thực tế phụ thuộc vào pha của các chu kỳ, cách hệ thống triển khai và trạng thái của từng thành phần. Cần đo bằng timestamp thực tế thay vì chỉ dựa vào phép cộng lý thuyết.

Ví dụ, nếu mục tiêu phát hiện là 2 phút nhưng rule có `for: 2m`, hệ thống đã dùng gần hết ngân sách phát hiện chỉ để chờ điều kiện duy trì, chưa tính scrape, evaluation và gửi tin. Cần chọn cửa sổ ngắn hơn hoặc thiết kế rule khác cho triệu chứng nghiêm trọng, rồi kiểm thử để xác nhận không tạo quá nhiều cảnh báo sai. Không nên giảm mọi khoảng thời gian xuống mức thấp nhất một cách máy móc; metric nhiễu hoặc lưu lượng thấp có thể khiến đội trực nhận nhiều page không cần thiết.

Với các sự cố cần phát hiện rất nhanh, có thể kết hợp hai lớp cảnh báo: một rule triệu chứng có ngưỡng và thời gian duy trì phù hợp để page, cùng các cảnh báo chẩn đoán hoặc cảnh báo sớm có mức ưu tiên thấp hơn. Cần bảo đảm hai lớp có ý nghĩa rõ ràng, không gửi trùng lặp gây nhiễu và không làm mất tín hiệu quan trọng qua inhibition.

## 5. Xác định khả năng phản ứng của đội vận hành

Mục tiêu thời gian chỉ khả thi khi đội trực có đủ năng lực tiếp nhận và hành động. Khả năng phản ứng là tổng hợp của con người, quy trình, quyền truy cập và công cụ. Hãy đánh giá ít nhất các khía cạnh sau:

### Phạm vi trực và người chịu trách nhiệm

- Có đội sở hữu dịch vụ và người chịu trách nhiệm chính cho từng loại cảnh báo không?
- Dịch vụ cần hỗ trợ 24/7, theo giờ làm việc hay chỉ trong cửa sổ batch? Phạm vi này phải dựa trên cam kết dịch vụ và tác động, không dựa vào giả định rằng lúc nào cũng có người sẵn sàng.
- Lịch trực có người chính, người dự phòng, thời gian bàn giao và quy tắc chuyển cấp khi không xác nhận không?
- Khi sự cố liên quan nhiều đội hoặc nhà cung cấp, ai điều phối và ai có quyền quyết định giảm thiểu?

### Kỹ năng và ngữ cảnh

- Người trực có hiểu chức năng, SLI, SLO và các dependency quan trọng của dịch vụ không?
- Thông báo có cho biết tác động, phạm vi, mức độ, thời điểm bắt đầu và liên kết tới dashboard không?
- Runbook có các bước xác nhận, điều tra, giảm thiểu, chuyển cấp và xác minh phục hồi không?
- Có diễn tập để người trực mới có thể xử lý tình huống phổ biến không?

### Công cụ, quyền và phụ thuộc

- Người trực có quyền truy cập logs, metrics, traces, hệ thống triển khai và công cụ vận hành cần thiết không?
- Các hành động như rollback, chuyển traffic hoặc tạm dừng job có quy trình được phê duyệt và người có thẩm quyền rõ ràng không?
- Kênh gửi cảnh báo có được kiểm tra, có phương án dự phòng và có giám sát khi receiver không khả dụng không?
- Có thông tin liên hệ và quy trình phối hợp với nhà cung cấp hoặc đội phụ thuộc không?

Nếu một điều kiện trên chưa đáp ứng, hãy ghi nhận đó là khoảng trống năng lực và đưa vào kế hoạch cải thiện. Không nên đặt mục tiêu xác nhận trong hai phút nếu lịch trực không có người nhận, hoặc đặt mục tiêu giảm thiểu trong năm phút khi người trực phải chờ cấp quyền mới có thể điều tra.

## 6. Phân loại mục tiêu theo mức độ và loại dịch vụ

Không phải mọi cảnh báo cần cùng một cam kết. Có thể lập ma trận theo mức độ ảnh hưởng và yêu cầu phản ứng. Ví dụ sau là điểm bắt đầu để thảo luận, không phải chuẩn bắt buộc:

| Mức xử lý | Điều kiện điển hình | Mục tiêu phát hiện minh họa | Kỳ vọng phản ứng |
| --- | --- | --- | --- |
| Page / nghiêm trọng | Chức năng cốt lõi không dùng được, nhiều người dùng bị ảnh hưởng hoặc ngân sách lỗi tiêu thụ rất nhanh | Trong 1–2 phút kể từ khi tác động rõ ràng | Gửi tới người trực ngay; xác nhận trong vài phút; bắt đầu giảm thiểu ngay theo runbook |
| Cao / cần xử lý sớm | SLI suy giảm đáng kể nhưng vẫn còn phương án sử dụng hoặc phạm vi ảnh hưởng hẹp | Trong khoảng 5 phút hoặc theo giới hạn nghiệp vụ | Đội sở hữu xác nhận trong giờ trực đã cam kết và xử lý theo thời hạn đã đặt |
| Warning / theo dõi | Rủi ro tăng, tài nguyên tiến gần giới hạn hoặc một dependency bất thường nhưng chưa có tác động rõ ràng | Theo chu kỳ đủ sớm để còn thời gian ngăn sự cố | Tạo ticket hoặc thông báo tới kênh đội; không nhất thiết đánh thức người trực |
| Informational | Thay đổi trạng thái hoặc thông tin vận hành không yêu cầu hành động | Không đặt mục tiêu page | Ghi nhận để tham khảo hoặc phân tích xu hướng |

Với tác vụ batch, hãy đặt mục tiêu dựa trên thời điểm hoàn tất cần thiết. Ví dụ, nếu báo cáo phải sẵn sàng lúc 06:00, phát hiện job thất bại lúc 05:55 có thể đã quá muộn dù chỉ vài phút sau khi lỗi xảy ra. Trong trường hợp này, cần cảnh báo sớm khi tiến độ chậm hơn kế hoạch hoặc khi thời gian còn lại không đủ để chạy lại. Với hàng đợi nền, có thể dùng tuổi của thông điệp cũ nhất và tốc độ tăng backlog để dự báo thời điểm vi phạm cam kết xử lý.

Mức độ cảnh báo nên dựa trên tác động và thời gian cần hành động, không chỉ dựa vào loại metric. Một CPU cao trong thời gian ngắn có thể chỉ là warning; một tỷ lệ lỗi nhỏ nhưng ảnh hưởng toàn bộ giao dịch quan trọng trong thời điểm cao điểm có thể cần page.

## 7. Dùng burn rate để ưu tiên thời điểm phát hiện

Tốc độ tiêu thụ ngân sách lỗi (error-budget burn rate) giúp xác định sự suy giảm đang tiêu tốn ngân sách nhanh đến đâu so với tốc độ cho phép của SLO. Burn rate cao trong cửa sổ ngắn cho thấy dịch vụ có thể đang gặp sự cố nghiêm trọng; burn rate thấp kéo dài có thể cần cảnh báo ở mức khác.

Khi thiết kế cảnh báo theo burn rate, cần xác định:

- SLO và cửa sổ đánh giá chính xác, bao gồm cách tính sự kiện tốt và sự kiện lỗi.
- Mức burn rate nào yêu cầu page, warning hoặc theo dõi.
- Cửa sổ ngắn và cửa sổ dài nào được dùng để phân biệt đợt lỗi đột ngột với suy giảm kéo dài.
- Lưu lượng tối thiểu để tỷ lệ lỗi có ý nghĩa thống kê.
- Mục tiêu phát hiện còn lại sau khi tính thời gian thu thập, đánh giá, duy trì điều kiện và gửi thông báo.

Ví dụ, dịch vụ thanh toán có thể page khi burn rate rất cao trong cửa sổ ngắn và đồng thời vượt ngưỡng trong cửa sổ dài hơn. Điều kiện hai cửa sổ giúp tránh page vì một đợt lỗi ngắn, nhưng vẫn phát hiện nhanh khi sự cố đủ nghiêm trọng. Các ngưỡng và cửa sổ cụ thể cần được tính từ SLO, lưu lượng và mức rủi ro mà chủ sở hữu dịch vụ chấp nhận.

Burn rate là tín hiệu về tốc độ tiêu thụ ngân sách, không trực tiếp cho biết nguyên nhân. Cần gắn dashboard và runbook để người trực có thể xem phân bố lỗi, phiên bản triển khai, dependency và vùng bị ảnh hưởng. Khi ngân sách lỗi gần cạn, đội ngũ cũng cần có quy trình ưu tiên độ tin cậy và xem xét tạm dừng thay đổi rủi ro cao theo chính sách tổ chức.

## 8. Xác định phạm vi của mục tiêu cảnh báo

Để mục tiêu có thể triển khai và kiểm chứng, cần mô tả rõ phạm vi áp dụng.

**Trong phạm vi** thường gồm:

- Các dịch vụ, hành trình người dùng và dependency quan trọng cần bảo vệ.
- SLI, SLO, ngưỡng, cửa sổ đánh giá, thời gian duy trì và mục tiêu phát hiện.
- Mức độ cảnh báo, thời gian gửi, xác nhận, chuyển cấp và kỳ vọng bắt đầu giảm thiểu.
- Lịch trực, đội sở hữu, người dự phòng, runbook và quyền truy cập cần thiết.
- Kiểm thử rule, receiver, đường dự phòng, trạng thái resolved và diễn tập phản ứng.
- Đo lường độ trễ phát hiện, gửi, xác nhận, giảm thiểu và phục hồi để cải tiến.

**Ngoài phạm vi hoặc cần một quyết định riêng** có thể gồm:

- Cam kết rằng mọi bất thường đều được phát hiện hoặc mọi sự cố đều được tự động khắc phục.
- Thay thế quy trình quản lý sự cố, điều phối truyền thông hoặc phân tích sau sự cố.
- Tự động thực hiện hành động có rủi ro cao khi chưa có cơ chế phê duyệt và kiểm soát phù hợp.
- Mở rộng trực 24/7 cho dịch vụ chưa có yêu cầu nghiệp vụ hoặc nguồn lực tương ứng.
- Đặt mục tiêu phục hồi toàn hệ thống chỉ bằng cách thay đổi rule cảnh báo; mục tiêu phục hồi còn phụ thuộc kiến trúc, dự phòng và khả năng khắc phục.

Ranh giới này giúp phân biệt mục tiêu phát hiện và phản ứng với các mục tiêu khác như RTO (Recovery Time Objective). RTO là mục tiêu thời gian khôi phục dịch vụ sau gián đoạn theo kế hoạch liên tục kinh doanh hoặc khôi phục thảm họa. Mục tiêu phát hiện chỉ là một phần của thời gian ảnh hưởng; đạt mục tiêu phát hiện không đồng nghĩa chắc chắn đạt RTO.

## 9. Ví dụ xây dựng mục tiêu cho dịch vụ checkout

Giả sử checkout là chức năng giao dịch trực tiếp. SLO availability được đo theo thời gian là 99,9% trong 30 ngày, tương đương ngân sách không khả dụng khoảng 43,2 phút. Đội sở hữu xác định một đợt checkout không khả dụng kéo dài có thể gây mất giao dịch và làm khách hàng rời bỏ quy trình. Đội thống nhất mục tiêu nội bộ cho sự cố nghiêm trọng:

1. Phát hiện trong tối đa 2 phút kể từ khi tỷ lệ yêu cầu thành công cho thấy tác động rõ ràng.
2. Gửi page tới người trực checkout trong tối đa 30 giây sau khi rule firing.
3. Có người xác nhận trong tối đa 2 phút kể từ khi nhận page; nếu không, hệ thống chuyển tới người dự phòng.
4. Bắt đầu hành động giảm thiểu trong tối đa 5 phút sau xác nhận, theo runbook và quyền đã được cấp.
5. Xác minh phục hồi bằng tỷ lệ thành công và độ trễ, đồng thời theo dõi ngân sách lỗi sau khi biện pháp giảm thiểu được áp dụng.

Đội chọn tỷ lệ yêu cầu thanh toán thành công làm SLI chính, theo dõi thêm độ trễ p95 và trạng thái cổng thanh toán. Rule triệu chứng được đánh giá đủ nhanh để đáp ứng ngân sách phát hiện; cảnh báo CPU hoặc pod restart chỉ gửi warning trừ khi có mối liên hệ đã chứng minh với tác động checkout. Page được định tuyến tới lịch trực checkout, có người dự phòng và liên kết runbook.

Trước khi công bố mục tiêu, đội diễn tập một tình huống lỗi tăng sau khi phát hành. Họ đo timestamp từ lúc SLI bắt đầu xấu, lúc alert firing, lúc pager nhận, lúc người trực xác nhận, lúc rollback bắt đầu và lúc tỷ lệ thành công phục hồi. Nếu phát hiện mất 4 phút vì `for` và `group_wait` quá dài, đội điều chỉnh rule hoặc route rồi diễn tập lại. Nếu người trực nhận page đúng hạn nhưng mất 10 phút để tìm dashboard, cần cải thiện nội dung cảnh báo và runbook thay vì chỉ rút ngắn ngưỡng metric.

Một sự cố kéo dài 10 phút sẽ tiêu thụ khoảng 23% ngân sách 43,2 phút trong ví dụ này nếu toàn bộ khoảng thời gian đó được tính là không khả dụng. Điều này cho thấy phát hiện nhanh giúp giữ ngân sách, nhưng đội vẫn cần mục tiêu giảm thiểu và phục hồi phù hợp. Nếu SLI được đo theo số yêu cầu thay vì thời gian, phải tính lại ngân sách theo cách đo đó.

## 10. Ghi nhận mục tiêu thành thỏa thuận vận hành

Mỗi dịch vụ nên có một bản ghi ngắn, được đội sở hữu và đội trực thống nhất. Có thể dùng mẫu sau để chuẩn hóa thông tin:

```yaml
service: checkout
service_owner: payments-team
critical_user_journey: complete-payment
sli:
  name: successful_payment_request_ratio
  measurement: successful_valid_requests / total_valid_requests
slo:
  target: 99.9%
  window: 30d
alerting_objectives:
  critical:
    detection_target: 2m
    notification_target: 30s
    acknowledgement_target: 2m
    mitigation_start_target: 5m
    coverage: 24x7
  warning:
    detection_target: 5m
    notification_channel: team-ticket
response_capability:
  primary_oncall: required
  secondary_oncall: required
  runbook: required
  dashboard: required
  tested_escalation: required
review:
  owner: payments-team
  cadence: quarterly
```

Đây là mẫu minh họa, không phải schema cấu hình Prometheus hay Alertmanager. Các giá trị thời gian, tên đội, cách đo SLI và phạm vi trực phải được xác nhận cho từng dịch vụ. Nếu một trường chưa có dữ liệu, hãy ghi nhận là chưa xác định và giao người chịu trách nhiệm bổ sung thay vì tự suy đoán.

Thỏa thuận vận hành cần có ngày xem xét và các sự kiện kích hoạt việc xem lại, chẳng hạn thay đổi SLO, thay đổi kiến trúc, tăng lưu lượng, thêm dependency, sự cố vượt mục tiêu hoặc thay đổi mô hình trực. Khi mục tiêu không còn phù hợp, cần cập nhật rule, route, runbook và kịch bản kiểm thử đồng bộ.

## 11. Đo lường và rà soát tính khả thi

Sau khi triển khai, hãy theo dõi cả việc đạt mục tiêu lẫn khả năng phản ứng thực tế:

- Phân bố thời gian phát hiện theo mức độ, service và loại sự cố; theo dõi p50, p90, p95 và số lần vượt mục tiêu.
- Độ trễ từ lúc alert firing tới khi receiver nhận được thông báo.
- Tỷ lệ page được xác nhận trong thời hạn và số lần phải chuyển cấp.
- Thời gian từ xác nhận tới hành động giảm thiểu đầu tiên.
- Tỷ lệ cảnh báo dẫn tới hành động, tỷ lệ cảnh báo sai và số page trên mỗi ca trực.
- Số sự cố ảnh hưởng người dùng nhưng không có cảnh báo tự động hoặc chỉ được phát hiện qua báo cáo thủ công.
- Tình trạng runbook, dashboard, quyền truy cập và lịch trực được kiểm tra gần nhất.

Khi mục tiêu không đạt, hãy phân loại nguyên nhân. Nếu alert firing muộn, xem lại SLI, cửa sổ, scrape interval, evaluation interval và `for`. Nếu alert firing đúng nhưng người nhận chậm, kiểm tra Alertmanager, receiver và nhà cung cấp thông báo. Nếu người trực xác nhận chậm, xem lại lịch trực, cách chuyển cấp và tải page. Nếu xác nhận nhanh nhưng giảm thiểu chậm, cải thiện runbook, quyền truy cập, diễn tập hoặc quy trình phối hợp.

Không nên cải thiện một chỉ số bằng cách làm xấu đi chất lượng tổng thể. Giảm `for` có thể làm MTTD tốt hơn nhưng tăng page sai; tăng `group_wait` có thể gom nhóm tốt hơn nhưng kéo dài thời gian gửi; giảm thời gian xác nhận trên giấy tờ không có ý nghĩa nếu người trực đang nhận quá nhiều cảnh báo. Mỗi thay đổi cần được đánh giá trên cả tốc độ phát hiện, độ chính xác, tải của đội trực và kết quả đối với người dùng.

## 12. Nguyên tắc cần ghi nhớ

- Xác định thời gian phát hiện từ thời điểm bắt đầu ảnh hưởng tới thời điểm có nhận biết đủ tin cậy; đo riêng thời gian gửi, xác nhận, giảm thiểu và phục hồi.
- Bắt đầu từ hành trình người dùng, SLI, SLO, ngân sách lỗi và mức độ ảnh hưởng; không áp dụng một mục tiêu thời gian cho mọi dịch vụ.
- Tính cả độ trễ scrape, đánh giá rule, `for`, grouping và tích hợp thông báo khi lập ngân sách phát hiện.
- Chỉ cam kết thời gian phản ứng mà lịch trực, kỹ năng, quyền truy cập, runbook và công cụ có thể đáp ứng.
- Phân biệt mục tiêu phát hiện với mục tiêu phục hồi như RTO; cảnh báo nhanh không tự bảo đảm dịch vụ phục hồi nhanh.
- Đo theo phân vị, kiểm tra đường truyền đầu cuối và diễn tập định kỳ để xác nhận mục tiêu còn khả thi.
- Khi không đạt mục tiêu, sửa đúng khâu gây chậm và đánh giá đồng thời tác động tới người dùng, độ chính xác cảnh báo và tải của đội trực.
