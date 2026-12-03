# Duy trì khả năng phục hồi

Một tổ chức có thể đã triển khai nhiều biện pháp an toàn thông tin nhưng vẫn gặp sự cố làm gián đoạn hoạt động: hệ thống bị mã hóa bởi mã độc, trung tâm dữ liệu mất điện, nhà cung cấp đám mây ngừng dịch vụ, nhân sự chủ chốt không thể làm việc hoặc dữ liệu quan trọng bị hỏng. Quản trị tốt cần chuẩn bị cho cả khả năng sự cố xảy ra lẫn khả năng tổ chức tiếp tục thực hiện mục tiêu trong và sau sự cố.

**Khả năng phục hồi (resilience)** là năng lực dự đoán, chuẩn bị, chống chịu, ứng phó, khôi phục và thích nghi trước những gián đoạn hoặc thay đổi. Trong phạm vi quản trị rủi ro an toàn thông tin, khả năng phục hồi giúp tổ chức duy trì các hoạt động thiết yếu, bảo vệ con người và tài sản, đáp ứng nghĩa vụ với khách hàng và đối tác, rồi đưa hoạt động trở lại mức phù hợp trong thời gian chấp nhận được.

Khả năng phục hồi không chỉ là khôi phục máy chủ sau thảm họa. Nó liên quan đến con người, quy trình, công nghệ, dữ liệu, địa điểm, nhà cung cấp và quyền ra quyết định. Một hệ thống có thể được khôi phục nhanh nhưng tổ chức vẫn chưa phục hồi nếu không có nhân sự vận hành, không thể xác minh dữ liệu, không có quyền truy cập quản trị hoặc không thể thông báo cho khách hàng. Vì vậy, mục tiêu phục hồi phải gắn với dịch vụ và mục tiêu của tổ chức, không chỉ với tình trạng kỹ thuật của từng thiết bị.

## 1. Khả năng phục hồi trong quản trị và an toàn thông tin

Khả năng phục hồi nối quản trị rủi ro với việc duy trì hoạt động thực tế. Quản trị rủi ro giúp nhận diện những gián đoạn có thể xảy ra, xác định mức tác động có thể chấp nhận và ưu tiên nguồn lực. Quản trị an toàn thông tin thiết lập các biện pháp bảo vệ, phát hiện và ứng phó. Quản trị tính liên tục của hoạt động chuẩn bị cách duy trì dịch vụ thiết yếu khi nguồn lực hoặc hệ thống bị gián đoạn. Khả năng phục hồi kết nối các năng lực này thành một hệ thống có thể vận hành, kiểm tra và cải thiện.

Một số khái niệm liên quan cần được phân biệt:

| Khái niệm | Trọng tâm | Câu hỏi cần trả lời |
|---|---|---|
| An toàn thông tin (information security) | Bảo vệ bí mật, toàn vẹn và sẵn sàng của thông tin và hệ thống | Làm thế nào để ngăn chặn, phát hiện và kiểm soát truy cập hoặc thay đổi trái phép? |
| Quản lý sự cố (incident management) | Phát hiện, phân loại, xử lý và đóng sự cố | Ai tiếp nhận sự cố, hành động nào cần thực hiện và khi nào cần leo thang? |
| Liên tục hoạt động (business continuity) | Duy trì sản phẩm, dịch vụ và quy trình ưu tiên trong khi xảy ra gián đoạn | Hoạt động thiết yếu sẽ tiếp tục bằng cách nào khi phương thức bình thường không dùng được? |
| Khôi phục thảm họa (disaster recovery) | Khôi phục công nghệ, hạ tầng, dữ liệu và dịch vụ sau sự cố nghiêm trọng | Hệ thống và dữ liệu được phục hồi theo trình tự và mục tiêu nào? |
| Khả năng phục hồi (resilience) | Dự đoán, chống chịu, ứng phó, khôi phục và thích nghi ở cấp tổ chức | Tổ chức có thể duy trì mục tiêu, phục hồi và học hỏi trước những gián đoạn ra sao? |

Các hoạt động trên có phần giao nhau và cần phối hợp. Kế hoạch khôi phục công nghệ hỗ trợ kế hoạch liên tục hoạt động; quy trình xử lý sự cố cung cấp thông tin để kích hoạt phương án khẩn cấp; quản trị rủi ro giúp xác định mức đầu tư và thứ tự ưu tiên. Không nên xem mỗi kế hoạch là một tài liệu độc lập không liên kết với nhau.

## 2. Xác định mục tiêu và hoạt động cần duy trì

Không phải mọi hệ thống đều cần được phục hồi cùng lúc hoặc ở cùng mức. Tổ chức cần bắt đầu bằng việc xác định mục tiêu, dịch vụ và quy trình mà sự gián đoạn có thể gây hậu quả nghiêm trọng. Ví dụ, với một doanh nghiệp thương mại điện tử, khả năng tiếp nhận đơn hàng, xử lý thanh toán, bảo vệ dữ liệu khách hàng và hỗ trợ người mua có thể là những hoạt động ưu tiên. Một công cụ báo cáo nội bộ có thể tạm thời dừng mà không gây hậu quả tương đương.

### Phân tích tác động kinh doanh

**Phân tích tác động kinh doanh (Business Impact Analysis – BIA)** giúp xác định hoạt động nào quan trọng, hậu quả của gián đoạn tăng lên theo thời gian ra sao và nguồn lực nào cần để duy trì hoặc khôi phục hoạt động. BIA cần có sự tham gia của chủ sở hữu quy trình và các bên phụ thuộc, bởi đội kỹ thuật thường không thể tự xác định đầy đủ tác động kinh doanh, pháp lý hoặc khách hàng.

Khi thực hiện BIA, cần xem xét:

- **Dịch vụ và quy trình:** hoạt động tạo ra sản phẩm, dịch vụ hoặc thực hiện nghĩa vụ nào; ai là người sử dụng và ai chịu trách nhiệm.
- **Mức độ ưu tiên:** tác động nếu hoạt động dừng trong các khoảng thời gian khác nhau, chẳng hạn vài phút, vài giờ, một ngày hoặc lâu hơn.
- **Tác động:** doanh thu, chi phí, hợp đồng, pháp lý, tuân thủ, uy tín, quyền lợi khách hàng, an toàn con người và khả năng thực hiện các quy trình khác.
- **Phụ thuộc:** ứng dụng, dữ liệu, mạng, danh tính và quyền truy cập, thiết bị, địa điểm, nhân sự, nhà cung cấp và dịch vụ bên ngoài.
- **Nguồn lực tối thiểu:** số người, năng lực hệ thống, dữ liệu, phương tiện liên lạc và quyền phê duyệt cần thiết để tiếp tục hoạt động ở mức tối thiểu.
- **Thời gian và dữ liệu:** thời hạn hoạt động có thể bị gián đoạn, thời điểm cần khôi phục và mức mất dữ liệu có thể chấp nhận.

BIA cần xem xét cả sự phụ thuộc gián tiếp. Chẳng hạn, ứng dụng bán hàng có thể hoạt động nhưng không thể xử lý đơn nếu dịch vụ định danh ngừng hoạt động; trung tâm hỗ trợ khách hàng có thể có nhân viên nhưng không thể tra cứu thông tin nếu mạng hoặc hệ thống dữ liệu không sẵn sàng. Bản đồ phụ thuộc giúp phát hiện điểm lỗi đơn lẻ và các nhà cung cấp mà tổ chức cần đưa vào phương án phục hồi.

### Các mốc thời gian phục hồi

Một số chỉ tiêu thường dùng trong BIA và kế hoạch phục hồi:

- **MTPD (Maximum Tolerable Period of Disruption):** khoảng thời gian gián đoạn tối đa mà tổ chức có thể chịu trước khi hậu quả trở nên không thể chấp nhận. Một số tài liệu sử dụng thuật ngữ MAO (Maximum Acceptable Outage) cho khái niệm gần tương đương; tổ chức cần thống nhất cách dùng.
- **RTO (Recovery Time Objective):** mục tiêu thời gian khôi phục một hoạt động, hệ thống hoặc dịch vụ sau gián đoạn. RTO cần nằm trong giới hạn gián đoạn mà hoạt động có thể chịu.
- **RPO (Recovery Point Objective):** mục tiêu điểm khôi phục dữ liệu, thể hiện lượng dữ liệu có thể mất tính theo thời gian. Ví dụ, RPO một giờ có nghĩa là tổ chức đặt mục tiêu khôi phục dữ liệu đến một thời điểm không cũ hơn một giờ trước khi sự cố xảy ra.

RTO và RPO trả lời hai câu hỏi khác nhau. RTO tập trung vào thời gian để dịch vụ hoạt động trở lại; RPO tập trung vào mức mất dữ liệu có thể chấp nhận. RTO không phải cam kết tự động của công nghệ sao lưu, còn RPO không chỉ phụ thuộc vào tần suất sao lưu mà còn vào khả năng sao lưu nhất quán, bảo vệ bản sao và kiểm tra phục hồi.

Ví dụ: tổ chức xác định dịch vụ xử lý đơn hàng có MTPD là 8 giờ, đặt RTO là 4 giờ và RPO là 30 phút. Phương án phục hồi cần chứng minh có thể đưa dịch vụ trở lại trong 4 giờ và khôi phục dữ liệu với mức mất tối đa mục tiêu 30 phút. Nếu diễn tập cho thấy hệ thống thường cần 7 giờ mới phục hồi hoặc bản sao lưu gần nhất cách thời điểm sự cố 2 giờ, phương án hiện tại chưa đáp ứng mục tiêu đã đặt.

Các con số phải được xác định dựa trên tác động và khả năng thực hiện, không sao chép máy móc từ tổ chức khác. Mục tiêu càng ngắn thường đòi hỏi chi phí, năng lực dự phòng và độ phức tạp vận hành càng cao. Chủ sở hữu hoạt động, bộ phận công nghệ và cấp quản trị cần cùng thống nhất mục tiêu, nguồn lực và rủi ro còn lại.

## 3. Nhận diện rủi ro làm suy giảm khả năng phục hồi

Sau khi xác định hoạt động ưu tiên, tổ chức cần phân tích các kịch bản có thể khiến hoạt động không đạt mục tiêu phục hồi. Kịch bản có thể đến từ tấn công mạng, lỗi kỹ thuật, thiên tai, mất điện, lỗi con người, đình công, thiếu nhân sự, sự cố tại nhà cung cấp hoặc nhiều sự kiện đồng thời.

Một đánh giá có ích cần kết nối:

1. **Hoạt động bị ảnh hưởng:** dịch vụ, quy trình hoặc nghĩa vụ nào không thể thực hiện.
2. **Nguyên nhân và sự kiện:** điều gì có thể gây gián đoạn, chẳng hạn mã độc mã hóa máy chủ, tài khoản quản trị bị chiếm, hỏng thiết bị lưu trữ hoặc nhà cung cấp ngừng dịch vụ.
3. **Điểm phụ thuộc:** thành phần nào là điểm lỗi đơn lẻ, có dùng chung hạ tầng hay nhà cung cấp với hệ thống khác không.
4. **Biện pháp hiện có:** dự phòng, sao lưu, kiểm soát truy cập, giám sát, quy trình thủ công, thỏa thuận hỗ trợ và năng lực nhân sự.
5. **Khoảng trống phục hồi:** điều gì khiến tổ chức không thể đạt RTO, RPO hoặc mức dịch vụ tối thiểu.
6. **Tác động và quyết định:** mức rủi ro còn lại có phù hợp với khẩu vị rủi ro hay cần hành động bổ sung.

Không nên chỉ phân tích từng thành phần riêng lẻ. Nhiều hệ thống có thể cùng phụ thuộc vào một dịch vụ định danh, một nhà cung cấp mạng, một vùng đám mây hoặc một nhóm quản trị nhỏ. Một sự cố ở điểm dùng chung có thể đồng thời làm mất tác dụng của nhiều phương án dự phòng. Đây là rủi ro tập trung (concentration risk) cần được nhận diện ở cấp tổ chức và chuỗi cung ứng.

Các biện pháp an toàn thông tin hỗ trợ khả năng phục hồi bằng cách giảm xác suất và phạm vi sự cố. Phân quyền tối thiểu, xác thực mạnh, phân đoạn mạng, quản lý bản vá và giám sát giúp hạn chế xâm nhập và lan truyền. Sao lưu tách biệt, kiểm tra tính toàn vẹn, phương án vận hành thay thế và kế hoạch khôi phục giúp giảm tác động khi sự cố vẫn xảy ra. Cần kết hợp phòng ngừa với năng lực ứng phó và phục hồi, bởi không một lớp kiểm soát nào loại bỏ được mọi kịch bản.

## 4. Thiết kế năng lực chống chịu và phục hồi

Chiến lược phục hồi cần phù hợp với mức độ quan trọng của hoạt động, kịch bản rủi ro và nguồn lực có thể duy trì. Một chiến lược đầy đủ thường xem xét bốn nhóm năng lực.

### Dự đoán và chuẩn bị

Tổ chức cần theo dõi thay đổi trong môi trường, xác định dấu hiệu cảnh báo và chuẩn bị nguồn lực trước khi gián đoạn xảy ra. Các hoạt động có thể gồm đánh giá rủi ro định kỳ, rà soát nhà cung cấp, kiểm tra năng lực nhân sự dự phòng, cập nhật danh bạ liên lạc, xây dựng kịch bản và diễn tập.

Chuẩn bị cũng bao gồm việc giảm phụ thuộc không cần thiết: tránh để một người duy nhất nắm quyền vận hành thiết yếu, bảo đảm thông tin khẩn cấp có thể truy cập khi hệ thống chính ngừng hoạt động, duy trì tài liệu cấu hình và quy trình ở nơi lưu trữ phù hợp, và xác định quyền phê duyệt trong tình huống khẩn cấp.

### Chống chịu và duy trì hoạt động

Chống chịu là khả năng tiếp tục cung cấp dịch vụ ở mức phù hợp trong khi một phần nguồn lực bị suy giảm. Tùy nhu cầu, tổ chức có thể sử dụng:

- Dự phòng hạ tầng, đường truyền, nguồn điện hoặc năng lực xử lý.
- Phân vùng và cô lập hệ thống để hạn chế sự cố lan rộng.
- Sao lưu dữ liệu theo lịch phù hợp, có bản sao tách biệt hoặc bất biến và kiểm soát quyền truy cập.
- Phương án làm việc hoặc địa điểm thay thế cho nhân sự thiết yếu.
- Quy trình thủ công có kiểm soát khi hệ thống tự động tạm thời không hoạt động.
- Thỏa thuận hỗ trợ và phương án thay thế cho nhà cung cấp trọng yếu.

Dự phòng chỉ có giá trị khi thực sự độc lập với sự cố chính. Hai máy chủ đặt cùng một địa điểm có thể cùng mất điện; bản sao lưu luôn kết nối với tài khoản quản trị bị chiếm có thể bị xóa cùng dữ liệu chính; hai ứng dụng dùng chung một nhà cung cấp có thể cùng ngừng hoạt động. Cần kiểm tra các giả định về độc lập, quyền truy cập, dung lượng, năng lực và khả năng chuyển đổi.

### Ứng phó và khôi phục

Khi sự cố xảy ra, tổ chức cần phát hiện, đánh giá phạm vi, phân công chỉ huy, bảo vệ con người và tài sản, ngăn sự cố lan rộng, duy trì hoạt động ưu tiên và khôi phục theo trình tự. Phương án phải nêu rõ điều kiện kích hoạt, người có quyền quyết định, kênh liên lạc thay thế, các bước kỹ thuật và cách xác nhận hệ thống an toàn trước khi đưa trở lại vận hành.

Khôi phục không nên chỉ tập trung vào việc bật lại hệ thống. Tổ chức cần xác minh nguồn gốc dữ liệu, tính toàn vẹn, cấu hình bảo mật, tài khoản quản trị, kết nối với các hệ thống phụ thuộc và khả năng xử lý giao dịch thực tế. Nếu khôi phục từ bản sao lưu đã bị xâm nhập hoặc đưa hệ thống chưa được làm sạch trở lại mạng, sự cố có thể tái diễn.

### Thích nghi và cải thiện

Sau sự cố hoặc diễn tập, tổ chức cần đánh giá điều gì đã hoạt động, điều gì thất bại, giả định nào không đúng và thay đổi nào cần thực hiện. Bài học cần được chuyển thành hành động có chủ sở hữu, thời hạn và cách xác minh. Khả năng phục hồi phải thích nghi khi kiến trúc, quy trình, nhân sự, nhà cung cấp, mối đe dọa hoặc yêu cầu pháp lý thay đổi.

## 5. Kế hoạch liên tục hoạt động và khôi phục công nghệ

Tổ chức thường cần một bộ kế hoạch phối hợp, có phạm vi và người chịu trách nhiệm rõ ràng:

| Kế hoạch hoặc năng lực | Nội dung chính | Kết quả cần có |
|---|---|---|
| Kế hoạch ứng phó sự cố an toàn thông tin | Phân loại, điều tra, cô lập, xử lý và truyền thông về sự cố an toàn thông tin | Sự cố được kiểm soát và thông tin được chuyển đến đúng vai trò |
| Kế hoạch liên tục hoạt động (BCP) | Cách duy trì hoạt động ưu tiên, quy trình thay thế và nguồn lực tối thiểu | Dịch vụ thiết yếu tiếp tục ở mức đã xác định |
| Kế hoạch khôi phục thảm họa (DRP) | Trình tự khôi phục hạ tầng, ứng dụng, dữ liệu và kết nối | Hệ thống được phục hồi theo RTO/RPO đã thống nhất |
| Kế hoạch quản lý khủng hoảng | Cơ chế chỉ huy, quyết định cấp tổ chức, truyền thông nội bộ và bên ngoài | Quyết định nhất quán trong tình huống có tác động rộng |

Các kế hoạch có thể nằm trong một bộ tài liệu hoặc được quản lý riêng, tùy quy mô tổ chức. Dù cấu trúc thế nào, chúng phải thống nhất về thuật ngữ, mức độ nghiêm trọng, người có thẩm quyền, điều kiện kích hoạt, thông tin liên hệ, trình tự bàn giao và tiêu chí kết thúc. Ví dụ, đội ứng phó sự cố có thể cô lập máy chủ bị xâm nhập, trong khi nhóm liên tục hoạt động kích hoạt quy trình xử lý đơn hàng thay thế; ban quản lý khủng hoảng quyết định việc thông báo khách hàng và cơ quan liên quan.

Một kế hoạch có thể hành động được cần trả lời rõ:

- Ai có quyền tuyên bố tình trạng khẩn cấp và kích hoạt kế hoạch?
- Dựa trên tiêu chí nào để phân loại mức độ và quyết định leo thang?
- Ai điều phối kỹ thuật, hoạt động, pháp lý, nhân sự và truyền thông?
- Kênh liên lạc nào được sử dụng khi email, mạng nội bộ hoặc hệ thống danh bạ không truy cập được?
- Hoạt động nào được ưu tiên, hoạt động nào tạm dừng và cách xử lý công việc tồn đọng ra sao?
- Điều kiện nào phải đạt trước khi khôi phục dịch vụ hoặc chuyển từ phương án thay thế về vận hành bình thường?
- Ai xác nhận việc phục hồi, thông báo kết thúc và theo dõi các hành động sau sự cố?

Tài liệu cần đủ chi tiết để người được giao nhiệm vụ thực hiện trong điều kiện áp lực, nhưng phải được cập nhật và dễ tìm. Một kế hoạch dài nhưng không có người sở hữu, không thể truy cập khi cần hoặc chứa số điện thoại đã lỗi thời sẽ không tạo ra năng lực phục hồi.

## 6. Quản lý nhà cung cấp và phụ thuộc bên ngoài

Nhiều tổ chức phụ thuộc vào nhà cung cấp đám mây, trung tâm dữ liệu, dịch vụ định danh, viễn thông, thanh toán, lưu trữ, hỗ trợ kỹ thuật và xử lý dữ liệu. Việc thuê ngoài không làm mất đi nhu cầu quản trị rủi ro của tổ chức. Nếu một nhà cung cấp trọng yếu ngừng hoạt động, tổ chức vẫn phải xử lý tác động đối với khách hàng và nghĩa vụ của mình.

Đối với mỗi nhà cung cấp quan trọng, cần hiểu:

- Dịch vụ nào phụ thuộc vào nhà cung cấp và mức độ quan trọng của phụ thuộc đó.
- Cam kết về tính sẵn sàng, thông báo sự cố, hỗ trợ khẩn cấp, sao lưu, khôi phục và vị trí dữ liệu.
- Thời gian phản hồi và khôi phục theo hợp đồng có đáp ứng mục tiêu BIA của tổ chức không.
- Khả năng xuất dữ liệu, chuyển đổi nhà cung cấp hoặc vận hành tạm thời khi dịch vụ không sẵn sàng.
- Cách phối hợp điều tra, bảo toàn bằng chứng và thông báo khi xảy ra sự cố an toàn thông tin.
- Rủi ro tập trung nếu nhiều dịch vụ quan trọng cùng phụ thuộc một nhà cung cấp hoặc một nền tảng.

Điều khoản hợp đồng là một phần của phương án, nhưng không thay thế việc xác minh năng lực thực tế. Tổ chức cần xem xét báo cáo kiểm soát, kết quả diễn tập phù hợp, lịch sử sự cố, cơ chế hỗ trợ và khả năng thực hiện nghĩa vụ. Khi phụ thuộc thay đổi, hợp đồng hết hạn hoặc nhà cung cấp thay đổi kiến trúc, đánh giá rủi ro và kế hoạch liên tục cũng cần được cập nhật.

## 7. Vai trò và trách nhiệm quản trị

Khả năng phục hồi cần sự tham gia của nhiều bộ phận. Trách nhiệm nên được phân định trước khi xảy ra sự cố để tránh chậm trễ hoặc quyết định mâu thuẫn.

- **Lãnh đạo và cấp quản trị:** phê duyệt mục tiêu phục hồi, mức rủi ro có thể chấp nhận, nguồn lực và cơ chế chỉ huy khủng hoảng.
- **Chủ sở hữu dịch vụ hoặc quy trình:** xác định mức độ quan trọng, tác động gián đoạn, nguồn lực tối thiểu và thứ tự ưu tiên phục hồi.
- **Chủ sở hữu rủi ro:** theo dõi các kịch bản có thể làm gián đoạn hoạt động, đánh giá rủi ro còn lại và đề xuất xử lý.
- **Bộ phận công nghệ và an toàn thông tin:** duy trì biện pháp bảo vệ, giám sát, sao lưu, khôi phục và bằng chứng kỹ thuật.
- **Nhóm liên tục hoạt động và quản lý khủng hoảng:** duy trì kế hoạch, điều phối diễn tập, kích hoạt phương án và phối hợp các bộ phận.
- **Nhân sự, pháp lý, truyền thông và mua sắm:** hỗ trợ nhân lực, nghĩa vụ thông báo, thông tin cho các bên liên quan và quản lý hợp đồng nhà cung cấp.
- **Kiểm toán hoặc chức năng đánh giá độc lập:** xem xét tính phù hợp của quản trị, chất lượng bằng chứng và việc khắc phục các điểm yếu.

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng quyền quyết định và trách nhiệm phải được ghi nhận rõ. Đặc biệt, người vận hành biện pháp không nhất thiết là người có thẩm quyền chấp nhận rủi ro còn lại. Những ngoại lệ vượt ngưỡng cần được đưa đến đúng cấp phê duyệt.

## 8. Kiểm tra, diễn tập và đo lường năng lực phục hồi

Kế hoạch chỉ có giá trị khi tổ chức chứng minh được rằng con người có thể sử dụng, công nghệ có thể phục hồi và các bên có thể phối hợp. Cần kết hợp nhiều hình thức kiểm tra:

- **Rà soát tài liệu:** kiểm tra tính đầy đủ, người liên hệ, quyền phê duyệt, phụ thuộc và tính nhất quán giữa BCP, DRP và kế hoạch ứng phó.
- **Diễn tập tình huống (tabletop exercise):** các vai trò cùng thảo luận một kịch bản và đưa ra quyết định theo thông tin giả định.
- **Kiểm thử kỹ thuật:** phục hồi bản sao lưu, chuyển đổi dự phòng, kiểm tra quyền truy cập khẩn cấp và xác minh tính toàn vẹn dữ liệu.
- **Diễn tập vận hành:** thực hiện quy trình thủ công, chuyển địa điểm, kích hoạt kênh liên lạc hoặc vận hành ở mức dịch vụ tối thiểu.
- **Diễn tập tích hợp:** kết hợp các nhóm kỹ thuật, kinh doanh, nhà cung cấp và truyền thông để kiểm tra toàn bộ chuỗi ứng phó và phục hồi.

Phạm vi diễn tập cần được lựa chọn an toàn và có kiểm soát. Trước khi thực hiện thử nghiệm có thể ảnh hưởng hệ thống thật, cần xác định phạm vi, người phê duyệt, điều kiện dừng, phương án quay lui và cách bảo vệ dữ liệu. Kết quả cần được ghi nhận, bao gồm mục tiêu đã đạt, thời gian thực tế, điểm nghẽn, giả định sai và hành động khắc phục.

Một số chỉ số có thể hỗ trợ theo dõi:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tỷ lệ dịch vụ trọng yếu có BIA cập nhật | Mức độ bao phủ của việc phân tích tác động | Phát hiện dịch vụ chưa có mục tiêu và nguồn lực phục hồi rõ ràng |
| Tỷ lệ kế hoạch được rà soát hoặc diễn tập đúng kỳ | Mức độ duy trì tính sẵn sàng của kế hoạch | Xác định kế hoạch lỗi thời hoặc ít được kiểm chứng |
| Thời gian phục hồi thực tế so với RTO | Khả năng đáp ứng mục tiêu thời gian | Phát hiện khoảng cách giữa mục tiêu và năng lực thực tế |
| Điểm khôi phục dữ liệu thực tế so với RPO | Mức độ đáp ứng mục tiêu mất dữ liệu | Đánh giá tần suất, chất lượng và khả năng phục hồi bản sao lưu |
| Tỷ lệ bản sao lưu phục hồi thành công | Khả năng sử dụng bản sao lưu khi cần | Theo dõi kết quả kiểm tra phục hồi thay vì chỉ đếm tác vụ sao lưu thành công |
| Số hành động sau diễn tập hoặc sự cố quá hạn | Mức độ xử lý điểm yếu đã nhận diện | Đưa vấn đề tồn đọng đến chủ sở hữu và cấp quản trị phù hợp |
| Mức độ bao phủ nhà cung cấp trọng yếu trong kế hoạch | Khả năng phối hợp với bên phụ thuộc | Phát hiện nhà cung cấp hoặc dịch vụ chưa có phương án thay thế |

Chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, chủ sở hữu và ngưỡng cần hành động. Một con số tổng hợp có thể che khuất vấn đề: thời gian phục hồi trung bình đạt mục tiêu nhưng một dịch vụ thiết yếu vẫn phục hồi quá chậm. Vì vậy, cần phân tích theo từng dịch vụ, kịch bản và mức độ quan trọng. Chỉ số phục hồi nên được xem cùng chất lượng dữ liệu, mức độ an toàn và khả năng duy trì dịch vụ, không chỉ tốc độ đưa hệ thống trực tuyến trở lại.

## 9. Ví dụ: phục hồi dịch vụ sau sự cố mã độc tống tiền

Giả sử một doanh nghiệp cung cấp dịch vụ trực tuyến sử dụng hệ thống quản lý đơn hàng, cơ sở dữ liệu khách hàng và nền tảng thanh toán. Một tài khoản có quyền cao bị chiếm, mã độc lan đến máy chủ và làm gián đoạn hệ thống quản lý đơn hàng. Một số bản sao lưu kết nối thường xuyên với môi trường chính cũng có nguy cơ bị ảnh hưởng.

**Trước sự cố**, BIA đã xác định hệ thống quản lý đơn hàng là dịch vụ trọng yếu, có mục tiêu RTO và RPO cụ thể. Tổ chức duy trì bản sao lưu tách biệt, phân quyền quản trị, giám sát đăng nhập bất thường, phương án xử lý đơn hàng giới hạn bằng quy trình thay thế và danh sách liên hệ khẩn cấp.

**Khi sự cố xảy ra**, nhóm ứng phó xác nhận dấu hiệu xâm nhập, cô lập các máy chủ bị ảnh hưởng và bảo toàn bằng chứng. Người chỉ huy kích hoạt quy trình xử lý sự cố; chủ sở hữu dịch vụ quyết định chuyển sang phương án tiếp nhận đơn hàng thay thế trong phạm vi cho phép. Bộ phận truyền thông và hỗ trợ khách hàng sử dụng kênh liên lạc đã chuẩn bị để cung cấp thông tin được phê duyệt.

**Trong giai đoạn khôi phục**, nhóm công nghệ xác định phạm vi bị ảnh hưởng, làm sạch hoặc xây dựng lại môi trường, xác minh tính an toàn của tài khoản quản trị và chọn bản sao lưu phù hợp. Dữ liệu được kiểm tra tính toàn vẹn và đối chiếu giao dịch trước khi hệ thống trở lại hoạt động. Nhóm vận hành xác nhận các quy trình liên quan như thanh toán, thông báo và hỗ trợ khách hàng hoạt động đúng.

**Sau khi phục hồi**, tổ chức so sánh thời gian thực tế với RTO, lượng dữ liệu bị mất với RPO, xác định bản sao lưu nào bị ảnh hưởng và vì sao tài khoản quản trị bị chiếm. Hành động tiếp theo có thể gồm tách quyền sao lưu khỏi quyền quản trị hệ thống, tăng cường xác thực, cải thiện giám sát, rút ngắn thời gian phát hiện, cập nhật kế hoạch và diễn tập lại. Lãnh đạo xem xét rủi ro còn lại và phê duyệt nguồn lực để xử lý những khoảng trống vượt ngưỡng.

Ví dụ này cho thấy khả năng phục hồi dựa vào sự phối hợp giữa kiểm soát an toàn thông tin, phương án duy trì hoạt động, khôi phục dữ liệu, quyết định quản trị và truyền thông. Sao lưu là một thành phần quan trọng, nhưng không thể tự mình bảo đảm tổ chức phục hồi.

## 10. Bằng chứng và cải tiến liên tục

Để chứng minh năng lực phục hồi, tổ chức cần lưu giữ bằng chứng có thể truy xuất và gắn với mục tiêu đã phê duyệt. Hồ sơ có thể bao gồm:

- Kết quả BIA, danh sách dịch vụ trọng yếu, bản đồ phụ thuộc và tiêu chí ưu tiên.
- Đánh giá rủi ro, khẩu vị rủi ro, quyết định chấp nhận rủi ro còn lại và kế hoạch xử lý.
- Mục tiêu RTO/RPO, chiến lược phục hồi và căn cứ phê duyệt nguồn lực.
- BCP, DRP, kế hoạch ứng phó sự cố, kế hoạch khủng hoảng và lịch sử phiên bản.
- Danh sách vai trò, người liên hệ, quyền kích hoạt và biên bản bàn giao trách nhiệm.
- Nhật ký sao lưu, kết quả kiểm tra khôi phục, biên bản diễn tập và kết quả đo lường.
- Hồ sơ sự cố, quyết định ứng phó, thông tin đã truyền thông và báo cáo sau sự cố.
- Danh sách hành động cải tiến, chủ sở hữu, thời hạn và bằng chứng hoàn thành.

Bằng chứng cần phản ánh việc thực hiện thực tế. Chính sách yêu cầu kiểm tra sao lưu không chứng minh rằng dữ liệu đã được phục hồi thành công; lịch diễn tập không chứng minh diễn tập đã đạt mục tiêu; cam kết của nhà cung cấp không chứng minh dịch vụ đáp ứng RTO của tổ chức. Cần lưu kết quả, vấn đề phát hiện và quyết định xử lý.

Khả năng phục hồi nên được xem xét lại khi có thay đổi đáng kể về dịch vụ, kiến trúc, dữ liệu, nhà cung cấp, địa điểm, nhân sự, mối đe dọa hoặc yêu cầu pháp lý. Sự cố và diễn tập là nguồn thông tin để cập nhật BIA, đánh giá rủi ro, mục tiêu phục hồi, kế hoạch và ngân sách. Các hành động cải tiến cần được theo dõi đến khi có bằng chứng xác nhận hiệu quả.

## 11. Những cách hiểu dễ nhầm

- **“Có sao lưu là đã có khả năng phục hồi.”** Sao lưu chỉ là một thành phần. Cần bảo vệ bản sao, kiểm tra khả năng khôi phục, xác minh dữ liệu và bảo đảm có nhân sự, hạ tầng cùng quy trình để đưa dịch vụ trở lại.
- **“Mục tiêu RTO càng ngắn càng tốt.”** RTO cần dựa trên tác động và mức đầu tư có thể duy trì. Mục tiêu không thực tế sẽ tạo ra cam kết không thể đáp ứng và làm sai lệch quyết định.
- **“Nhà cung cấp chịu trách nhiệm nên tổ chức không cần phương án.”** Tổ chức vẫn cần quản lý phụ thuộc, xác minh cam kết, chuẩn bị liên lạc và xác định cách tiếp tục hoạt động khi dịch vụ bên ngoài bị gián đoạn.
- **“Kế hoạch đã được viết là đủ.”** Kế hoạch có thể lỗi thời hoặc không thể thực hiện. Cần rà soát, diễn tập, đo thời gian và khắc phục điểm yếu.
- **“Khả năng phục hồi chỉ là trách nhiệm của bộ phận công nghệ.”** Duy trì dịch vụ cần quyết định kinh doanh, nhân sự, pháp lý, truyền thông, nhà cung cấp và cấp quản trị.
- **“Phục hồi nhanh đồng nghĩa với phục hồi an toàn.”** Hệ thống cần được xác minh về nguồn gốc, dữ liệu, cấu hình và quyền truy cập trước khi đưa trở lại hoạt động.

## 12. Cách xây dựng chương trình duy trì khả năng phục hồi

Một chương trình có thể bắt đầu theo trình tự sau:

1. **Xác định phạm vi và người chịu trách nhiệm:** liệt kê dịch vụ, quy trình và nghĩa vụ quan trọng; chỉ định chủ sở hữu và cấp phê duyệt.
2. **Thực hiện BIA:** đánh giá tác động theo thời gian, phụ thuộc và nguồn lực tối thiểu; xác định MTPD, RTO và RPO phù hợp.
3. **Đánh giá kịch bản rủi ro:** xem xét đe dọa, điểm yếu, sự cố dùng chung, rủi ro tập trung và năng lực nhà cung cấp.
4. **Chọn chiến lược:** quyết định biện pháp phòng ngừa, dự phòng, duy trì hoạt động, khôi phục và phương án thay thế theo mức ưu tiên.
5. **Xây dựng và liên kết kế hoạch:** thống nhất BCP, DRP, xử lý sự cố và quản lý khủng hoảng; xác định điều kiện kích hoạt và kênh liên lạc.
6. **Phân bổ nguồn lực và triển khai:** giao chủ sở hữu, ngân sách, năng lực kỹ thuật, nhân sự dự phòng và thỏa thuận nhà cung cấp.
7. **Kiểm tra và diễn tập:** thử nghiệm bản sao lưu, chuyển đổi dự phòng, quy trình thay thế và phối hợp giữa các vai trò; so sánh kết quả với mục tiêu.
8. **Theo dõi và cải tiến:** quản lý chỉ số, rủi ro còn lại, hành động khắc phục và cập nhật kế hoạch khi bối cảnh thay đổi.

Một chương trình hiệu quả giúp lãnh đạo biết tổ chức cần duy trì điều gì, có thể chịu gián đoạn trong bao lâu và nguồn lực nào cần được ưu tiên. Người vận hành biết phải làm gì khi sự cố xảy ra; các nhóm phối hợp dựa trên vai trò và kế hoạch đã kiểm chứng; bằng chứng cho phép đánh giá liệu năng lực phục hồi có đáp ứng mục tiêu hay không. Nhờ đó, tổ chức có thể tiếp tục thực hiện những mục tiêu thiết yếu, khôi phục có kiểm soát và điều chỉnh trước những rủi ro mới.
