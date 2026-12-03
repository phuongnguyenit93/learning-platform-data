# Monitoring nhà cung cấp

Nhiều hoạt động quan trọng của tổ chức phụ thuộc vào nhà cung cấp: hạ tầng đám mây, trung tâm dữ liệu, phần mềm, dịch vụ xử lý dữ liệu, hỗ trợ kỹ thuật, thanh toán, vận chuyển và các dịch vụ thuê ngoài. Việc thẩm định trước khi ký hợp đồng giúp hiểu năng lực và rủi ro ban đầu, nhưng không bảo đảm nhà cung cấp sẽ duy trì chất lượng và kiểm soát trong suốt thời gian hợp tác. Dịch vụ có thể thay đổi, nhân sự có thể luân chuyển, lỗ hổng mới có thể xuất hiện, nhà thầu phụ có thể được bổ sung và điều kiện tài chính hoặc vận hành có thể suy giảm.

**Monitoring nhà cung cấp (third-party monitoring)** là hoạt động theo dõi liên tục hoặc định kỳ để xác minh nhà cung cấp đang thực hiện đúng nghĩa vụ, duy trì kiểm soát và đáp ứng mức dịch vụ đã thống nhất; đồng thời phát hiện thay đổi, sự cố và dấu hiệu rủi ro mới có thể ảnh hưởng đến tổ chức. Monitoring kết hợp dữ liệu vận hành, chỉ số, báo cáo kiểm soát, bằng chứng, trao đổi với nhà cung cấp và đánh giá độc lập theo mức độ trọng yếu.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Giám sát nhà cung cấp kết nối các hoạt động đó với bên thứ ba đang tham gia xử lý dữ liệu hoặc cung cấp dịch vụ. Mục tiêu là duy trì hiểu biết cập nhật về rủi ro, bảo đảm trách nhiệm được thực hiện và có căn cứ để tiếp tục, điều chỉnh, hạn chế hoặc chấm dứt quan hệ dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và nguyên tắc giám sát nhà cung cấp trong suốt vòng đời quan hệ dịch vụ.
- Phân tầng nhà cung cấp theo mức độ trọng yếu, dữ liệu, quyền truy cập, khả năng thay thế và tác động gián đoạn.
- Xác định nghĩa vụ hợp đồng, kiểm soát, SLA, KPI, KRI và bằng chứng cần theo dõi.
- Thiết kế kế hoạch monitoring theo rủi ro, tần suất và sự kiện kích hoạt.
- Đánh giá báo cáo kiểm soát, chứng nhận, kết quả kiểm thử và dữ liệu vận hành của nhà cung cấp.
- Theo dõi sự cố, lỗ hổng, thay đổi dịch vụ, nhà thầu phụ và rủi ro tập trung.
- Phân tích sai lệch, yêu cầu khắc phục, leo thang và chấp nhận rủi ro còn lại.
- Duy trì hồ sơ, chỉ số và báo cáo giám sát có thể truy xuất.
- Chuẩn bị giám sát khi gia hạn, chuyển đổi hoặc kết thúc dịch vụ.

## 1. Monitoring nhà cung cấp là gì?

Monitoring nhà cung cấp là quá trình thu thập và đánh giá thông tin trong thời gian cung cấp dịch vụ để xác định liệu nhà cung cấp có tiếp tục đáp ứng các yêu cầu đã thỏa thuận và mức rủi ro có còn phù hợp hay không. Hoạt động này có thể bao gồm theo dõi SLA, kiểm tra báo cáo kiểm soát, rà soát sự cố, xác minh bằng chứng, đánh giá tại chỗ, kiểm tra nhà thầu phụ và rà soát thay đổi.

Ví dụ:

- Theo dõi tỷ lệ sẵn sàng, thời gian phản hồi và thời gian khôi phục của dịch vụ đám mây.
- Rà soát báo cáo kiểm soát truy cập và nhật ký truy cập hỗ trợ của nhà cung cấp xử lý dữ liệu.
- Kiểm tra nhà cung cấp có thông báo sự cố đúng thời hạn hợp đồng hay không.
- Xác minh các phát hiện trong báo cáo assurance của nhà cung cấp đã được khắc phục.
- Theo dõi thay đổi địa điểm xử lý dữ liệu hoặc việc bổ sung nhà thầu phụ.
- Đánh giá năng lực tài chính, nhân sự chủ chốt và khả năng duy trì dịch vụ khi nhà cung cấp gặp biến động.

### Monitoring khác với thẩm định ban đầu

Thẩm định trước hợp đồng tạo đánh giá tại một thời điểm để hỗ trợ lựa chọn và phê duyệt nhà cung cấp. Monitoring cập nhật đánh giá trong thời gian hợp tác, vì rủi ro và điều kiện dịch vụ thay đổi. Một nhà cung cấp từng đạt yêu cầu có thể không còn đáp ứng sau khi thay đổi kiến trúc, chuyển dữ liệu, gặp sự cố hoặc thuê thêm nhà thầu phụ.

### Monitoring không chỉ là theo dõi SLA

SLA thường đo chất lượng dịch vụ như thời gian sẵn sàng hoặc thời gian phản hồi. Tuy nhiên, một dịch vụ có thể đạt SLA nhưng vẫn có điểm yếu bảo mật, quản lý quyền kém hoặc không đáp ứng nghĩa vụ thông báo sự cố. Monitoring cần bao gồm cả hiệu suất dịch vụ, kiểm soát an toàn thông tin, tuân thủ, khả năng phục hồi và rủi ro kinh doanh.

### Monitoring là trách nhiệm của tổ chức sử dụng dịch vụ

Nhà cung cấp chịu trách nhiệm thực hiện nghĩa vụ của mình, nhưng tổ chức vẫn cần quản lý rủi ro liên quan đến dịch vụ được thuê. Việc thuê ngoài không tự động chuyển giao toàn bộ trách nhiệm quản trị, bảo vệ dữ liệu hoặc giám sát nghĩa vụ của tổ chức.

## 2. Vì sao cần giám sát nhà cung cấp?

### Phát hiện suy giảm kiểm soát

Kiểm soát có thể được triển khai tốt khi bắt đầu hợp đồng nhưng suy giảm do thay đổi nhân sự, cấu hình, công cụ, quy trình hoặc nhà thầu phụ. Monitoring giúp nhận diện dấu hiệu suy giảm trước khi trở thành sự cố nghiêm trọng.

### Xác minh cam kết dịch vụ

Các chỉ số và báo cáo định kỳ cho biết nhà cung cấp có đáp ứng thời hạn, chất lượng, năng lực và nghĩa vụ báo cáo hay không. Dữ liệu này hỗ trợ quản lý hợp đồng, thanh toán, gia hạn và điều chỉnh phạm vi dịch vụ.

### Quản lý rủi ro an toàn thông tin và dữ liệu

Nhà cung cấp có thể truy cập hệ thống, dữ liệu, tài khoản đặc quyền hoặc môi trường vận hành. Theo dõi quyền truy cập, lỗ hổng, mã hóa, nhật ký và xử lý sự cố giúp giảm nguy cơ rò rỉ, sửa đổi hoặc mất dữ liệu.

### Quản lý thay đổi và phụ thuộc

Nhà cung cấp có thể thay đổi địa điểm, nền tảng, nhà thầu phụ, mô hình hỗ trợ hoặc quy trình xử lý. Những thay đổi này có thể ảnh hưởng đến phạm vi pháp lý, dữ liệu, kiến trúc và mức rủi ro. Monitoring tạo cơ chế phát hiện và đánh giá tác động.

### Bảo đảm khả năng liên tục và phục hồi

Một nhà cung cấp có thể gặp sự cố hạ tầng, thiếu nhân sự, mất thanh khoản hoặc bị tấn công. Theo dõi kết quả kiểm thử khôi phục, kế hoạch liên tục, năng lực dự phòng và phụ thuộc giúp tổ chức chuẩn bị phương án ứng phó.

### Hỗ trợ quyết định tiếp tục hay thay đổi quan hệ

Thông tin giám sát cung cấp căn cứ để yêu cầu khắc phục, giới hạn quyền, tăng kiểm tra, thay đổi điều khoản, chuyển dịch vụ hoặc chấm dứt hợp đồng. Quyết định dựa trên dữ liệu giúp tránh phản ứng tùy tiện hoặc chờ đến khi sự cố xảy ra.

## 3. Phạm vi và vòng đời giám sát

Monitoring nên được thiết kế theo vòng đời của quan hệ bên thứ ba, từ phân loại đến kết thúc dịch vụ.

### Trước khi bắt đầu dịch vụ

Tổ chức xác định chủ sở hữu dịch vụ, mức trọng yếu, dữ liệu, quyền truy cập, phụ thuộc, nghĩa vụ và tiêu chí giám sát. Điều khoản hợp đồng cần quy định quyền nhận báo cáo, thông báo sự cố, quyền kiểm tra, quản lý nhà thầu phụ, khắc phục và hỗ trợ kết thúc dịch vụ.

### Khi triển khai và chuyển giao

Xác minh phạm vi dịch vụ thực tế, tài khoản, kết nối, dữ liệu, cấu hình, điểm tích hợp và kiểm soát được kích hoạt. Thiết lập baseline để so sánh hiệu suất và rủi ro trong các kỳ tiếp theo.

### Trong thời gian vận hành

Theo dõi chỉ số, báo cáo, kiểm soát, sự cố, thay đổi và hành động khắc phục theo tần suất dựa trên rủi ro. Thực hiện đánh giá định kỳ và đánh giá bổ sung khi có sự kiện quan trọng.

### Khi gia hạn hoặc thay đổi hợp đồng

Đánh giá kết quả monitoring, phát hiện mở, rủi ro còn lại, thay đổi dịch vụ, điều khoản và khả năng thay thế. Không nên tự động gia hạn chỉ vì dịch vụ vẫn hoạt động; cần xác nhận điều kiện và mức rủi ro hiện tại.

### Khi chuyển đổi hoặc kết thúc

Theo dõi kế hoạch chuyển dữ liệu, thu hồi tài khoản và quyền truy cập, trả hoặc xóa dữ liệu, bàn giao tài sản, lưu hồ sơ và xác nhận các phụ thuộc đã được xử lý. Rủi ro có thể tiếp tục tồn tại sau ngày chấm dứt nếu dữ liệu, bản sao hoặc quyền truy cập chưa được thu hồi.

## 4. Phân tầng nhà cung cấp theo rủi ro

Không phải nhà cung cấp nào cũng cần cùng tần suất và mức độ giám sát. Phân tầng giúp tập trung nguồn lực vào những bên có khả năng gây tác động lớn.

### Tiêu chí phân tầng

- **Mức độ trọng yếu dịch vụ:** dịch vụ có hỗ trợ quy trình thiết yếu hoặc hệ thống quan trọng không?
- **Dữ liệu:** nhà cung cấp xử lý dữ liệu cá nhân, dữ liệu nhạy cảm, bí mật kinh doanh hay dữ liệu được quản lý đặc biệt không?
- **Quyền truy cập:** có quyền truy cập từ xa, tài khoản đặc quyền, khóa, mã nguồn hoặc môi trường sản xuất không?
- **Mức độ phụ thuộc:** tổ chức có thể tiếp tục hoạt động nếu dịch vụ bị gián đoạn không?
- **Khả năng thay thế:** có nhà cung cấp khác hoặc phương án nội bộ khả thi không, và thời gian chuyển đổi là bao lâu?
- **Phạm vi kết nối:** dịch vụ kết nối bao nhiêu hệ thống, pháp nhân hoặc đơn vị?
- **Mức độ thuê ngoài tiếp:** nhà cung cấp sử dụng nhà thầu phụ hoặc phụ thuộc nền tảng khác đến mức nào?
- **Lịch sử và năng lực:** có sự cố, phát hiện lặp lại, vấn đề tài chính hoặc thiếu năng lực không?
- **Nghĩa vụ và quyền kiểm tra:** hợp đồng có điều khoản đặc biệt về dữ liệu, thông báo, kiểm toán hoặc duy trì dịch vụ không?

### Ví dụ phân tầng

| Mức | Đặc điểm minh họa | Cách giám sát tham khảo |
|---|---|---|
| Trọng yếu / Critical | Hỗ trợ dịch vụ thiết yếu, xử lý dữ liệu nhạy cảm, có quyền đặc quyền hoặc khó thay thế | Theo dõi chỉ số thường xuyên, rà soát kiểm soát định kỳ, đánh giá độc lập và báo cáo lãnh đạo |
| Cao / High | Có dữ liệu quan trọng, tích hợp sâu hoặc tác động đáng kể nếu gián đoạn | Rà soát định kỳ theo quý hoặc theo rủi ro, theo dõi phát hiện và thay đổi |
| Trung bình / Medium | Phạm vi hạn chế, có kiểm soát và có phương án thay thế tương đối khả thi | Rà soát theo chu kỳ phù hợp, tập trung SLA, sự cố và nghĩa vụ chính |
| Thấp / Low | Ít dữ liệu, không có quyền truy cập quan trọng, tác động hạn chế | Xác nhận định kỳ, theo dõi sự kiện và điều khoản cơ bản |

Các mức và tần suất chỉ là ví dụ. Tổ chức cần định nghĩa ngưỡng, phương pháp chấm điểm và cấp phê duyệt phù hợp với khẩu vị rủi ro của mình.

### Không chỉ dựa vào điểm số

Một nhà cung cấp có điểm tổng hợp thấp vẫn có thể là trọng yếu nếu nắm giữ dữ liệu đặc biệt hoặc là điểm phụ thuộc duy nhất. Cần có tiêu chí bắt buộc để nâng tầng, chẳng hạn quyền quản trị sản xuất, xử lý dữ liệu nhạy cảm, hỗ trợ dịch vụ thiết yếu hoặc không có phương án thay thế trong thời gian chấp nhận được.

### Rà soát lại phân tầng

Phân tầng cần được cập nhật khi dịch vụ mở rộng, dữ liệu thay đổi, có quyền mới, nhà thầu phụ mới, sự cố nghiêm trọng hoặc thay đổi mức độ phụ thuộc. Không nên giữ nguyên mức ban đầu trong suốt thời hạn hợp đồng nếu điều kiện đã khác.

## 5. Xác định yêu cầu và nghĩa vụ cần theo dõi

Kế hoạch monitoring cần bắt nguồn từ những gì nhà cung cấp đã cam kết và những rủi ro mà tổ chức cần kiểm soát.

### Nguồn yêu cầu

- Hợp đồng chính, phụ lục, SLA và thỏa thuận xử lý dữ liệu.
- Chính sách và tiêu chuẩn an toàn thông tin của tổ chức.
- Yêu cầu pháp lý hoặc quy định áp dụng cho hoạt động liên quan.
- Yêu cầu khách hàng hoặc đối tác mà tổ chức phải chuyển tiếp cho nhà cung cấp.
- Kết quả thẩm định ban đầu và quyết định chấp nhận rủi ro.
- Kế hoạch khắc phục, cam kết sau kiểm toán hoặc điều kiện cấp ngoại lệ.
- Tài liệu kiến trúc, mô tả dịch vụ và ma trận trách nhiệm.

### Chuyển yêu cầu thành tiêu chí giám sát

Một yêu cầu nên được chuyển thành tiêu chí có thể kiểm tra. Ví dụ, “nhà cung cấp bảo vệ quyền truy cập” cần được cụ thể hóa thành cách quản lý tài khoản, MFA, phê duyệt quyền, rà soát định kỳ, ghi nhật ký, thu hồi và bằng chứng.

### Phân biệt trách nhiệm của hai bên

Trong mô hình dịch vụ dùng chung, nhà cung cấp và khách hàng có thể cùng chịu trách nhiệm cho các lớp kiểm soát khác nhau. Cần lập ma trận trách nhiệm để xác định ai cấu hình, ai vận hành, ai giám sát và ai cung cấp bằng chứng. Không nên giả định nhà cung cấp chịu trách nhiệm cho mọi cấu hình hoặc dữ liệu do tổ chức kiểm soát.

### Liên kết với risk register

Mỗi nghĩa vụ hoặc điểm giám sát nên liên kết với Risk ID, Control ID, System ID và owner liên quan khi phù hợp. Nếu một nhà cung cấp hỗ trợ nhiều hệ thống, cần xác định rủi ro chung và tác động riêng của từng dịch vụ để tránh bỏ sót hoặc đếm trùng.

## 6. Thiết kế kế hoạch monitoring

Kế hoạch giám sát mô tả điều gì cần theo dõi, ai thực hiện, bằng nguồn dữ liệu nào, tần suất ra sao và khi nào phải hành động.

### Nội dung kế hoạch

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Nhà cung cấp và dịch vụ | Đối tượng giám sát là ai, cung cấp dịch vụ nào? |
| Mức trọng yếu | Mức phân tầng và căn cứ là gì? |
| Phạm vi | Hệ thống, dữ liệu, địa điểm, pháp nhân và quy trình nào liên quan? |
| Nghĩa vụ | Hợp đồng, chính sách và tiêu chí nào cần theo dõi? |
| Rủi ro | Kịch bản rủi ro trọng yếu và rủi ro còn lại là gì? |
| Chỉ số | KPI, KRI, SLA và ngưỡng cảnh báo nào được sử dụng? |
| Bằng chứng | Báo cáo, log, chứng nhận, kết quả kiểm thử hoặc xác nhận nào cần có? |
| Tần suất | Theo dõi liên tục, hằng tháng, quý, năm hay theo sự kiện? |
| Owner | Ai thu thập, rà soát, xác nhận và phê duyệt? |
| Escalation | Điều kiện nào cần báo cáo, yêu cầu khắc phục hoặc hạn chế dịch vụ? |
| Lưu hồ sơ | Lưu ở đâu, ai truy cập và thời hạn lưu giữ là gì? |

### Chọn tần suất theo rủi ro

Tần suất cần dựa trên mức trọng yếu, tốc độ thay đổi, khả năng phát hiện, mức độ phơi nhiễm và độ trễ chấp nhận được. Chỉ số sẵn sàng có thể theo dõi liên tục hoặc hằng tháng; báo cáo kiểm soát độc lập có thể rà soát theo chu kỳ; thay đổi nhà thầu phụ cần được thông báo trước hoặc ngay khi phát sinh theo hợp đồng.

### Kết hợp giám sát định kỳ và theo sự kiện

Rà soát theo lịch giúp duy trì nhịp kiểm soát. Giám sát theo sự kiện giúp phản ứng khi có sự cố, thay đổi địa điểm, lỗ hổng nghiêm trọng, mua bán doanh nghiệp, thay đổi nhà thầu phụ hoặc dấu hiệu tài chính suy giảm. Hai cách cần bổ trợ nhau.

### Đặt tiêu chí chấp nhận và ngưỡng cảnh báo

Mỗi chỉ số cần định nghĩa công thức, nguồn dữ liệu, kỳ đo, ngưỡng, cách xử lý khi vượt ngưỡng và người có quyền quyết định. Nếu chỉ ghi “theo dõi SLA” mà không định nghĩa phép đo và ngưỡng, báo cáo khó dùng để ra quyết định.

### Xác định trường hợp miễn hoặc giảm giám sát

Nếu nhà cung cấp ít trọng yếu hoặc không xử lý dữ liệu, có thể áp dụng cách giám sát nhẹ hơn. Tuy nhiên, cần có căn cứ, người phê duyệt và điều kiện xem xét lại; không nên loại khỏi monitoring chỉ vì giá trị hợp đồng thấp.

## 7. Theo dõi SLA, KPI và KRI

SLA, KPI và KRI cung cấp các góc nhìn khác nhau. Cần dùng chúng đúng mục đích và kết hợp với bằng chứng định tính.

### SLA – Cam kết mức dịch vụ

SLA mô tả mức dịch vụ đã cam kết, chẳng hạn thời gian sẵn sàng, thời gian phản hồi, thời gian khôi phục, thời gian xử lý yêu cầu hoặc thời gian thông báo sự cố. Cần xác định cách đo, lịch bảo trì được loại trừ, nguồn dữ liệu, cách tính và cơ chế xử lý khi không đạt.

### KPI – Chỉ số hiệu suất

KPI theo dõi hiệu quả thực hiện, ví dụ tỷ lệ yêu cầu hỗ trợ xử lý đúng hạn, tỷ lệ thay đổi thành công, thời gian hoàn thành hành động hoặc tỷ lệ báo cáo gửi đúng lịch. KPI giúp đánh giá năng lực và chất lượng vận hành.

### KRI – Chỉ số rủi ro

KRI phản ánh dấu hiệu rủi ro tăng, ví dụ số lỗ hổng nghiêm trọng quá hạn, số tài khoản đặc quyền chưa rà soát, số sự cố lặp lại, tỷ lệ kiểm soát thất bại hoặc mức độ tập trung vào một nhà thầu phụ. KRI giúp cảnh báo trước khi tác động xảy ra hoặc tăng lên.

### Ví dụ chỉ số

| Nhóm | Chỉ số | Cách sử dụng |
|---|---|---|
| SLA | Tỷ lệ sẵn sàng dịch vụ | So sánh với ngưỡng hợp đồng và phân tích thời gian gián đoạn |
| SLA | Thời gian phản hồi và khôi phục sự cố | Kiểm tra theo mức độ nghiêm trọng và thời điểm bắt đầu/kết thúc |
| KPI | Tỷ lệ yêu cầu hỗ trợ đúng hạn | Đánh giá hiệu quả xử lý công việc |
| KPI | Tỷ lệ báo cáo định kỳ gửi đúng hạn | Theo dõi kỷ luật báo cáo và phụ thuộc dữ liệu |
| KRI | Số lỗ hổng nghiêm trọng quá hạn | Cảnh báo mức phơi nhiễm chưa được xử lý |
| KRI | Số sự cố an toàn thông tin theo mức độ | Theo dõi xu hướng và tác động |
| KRI | Tỷ lệ tài khoản hỗ trợ được rà soát | Đánh giá khả năng kiểm soát quyền truy cập |
| KRI | Số phát hiện assurance quá hạn | Theo dõi rủi ro kiểm soát tồn tại |
| KRI | Mức phụ thuộc vào một nhà cung cấp hoặc nhà thầu phụ | Nhận diện rủi ro tập trung |

### Tránh chỉ số bị thao túng hoặc gây hiểu nhầm

Một SLA có thể đạt nếu nhà cung cấp loại trừ thời gian bảo trì hoặc sự cố theo định nghĩa hợp đồng. Cần hiểu công thức và đối chiếu với trải nghiệm dịch vụ thực tế. Tỷ lệ sự cố thấp cũng có thể do báo cáo thiếu; nên kiểm tra nguồn log, khiếu nại, cảnh báo và sự kiện từ tổ chức.

### Phân biệt kết quả và xu hướng

Một kỳ báo cáo đạt mục tiêu không chứng minh rủi ro luôn thấp. Cần theo dõi xu hướng, biến động, sự cố lặp lại và khoảng thời gian phơi nhiễm. Nếu chỉ số được cải thiện do thay đổi cách tính, cần ghi rõ để tránh so sánh sai.

## 8. Giám sát kiểm soát an toàn thông tin

Monitoring nhà cung cấp cần kiểm tra các kiểm soát phù hợp với loại dịch vụ, quyền truy cập và dữ liệu được xử lý.

### Quản lý danh tính và truy cập

Theo dõi tài khoản nhà cung cấp, quyền đặc quyền, MFA, truy cập từ xa, phê duyệt, rà soát và thu hồi. Cần xác minh tài khoản dùng chung, tài khoản khẩn cấp và tài khoản dịch vụ được quản lý đúng cách.

### Quản lý lỗ hổng và bản vá

Theo dõi quy trình phát hiện, phân loại, khắc phục và xác minh lỗ hổng. Cần xem xét mức độ nghiêm trọng, khả năng khai thác, thời gian tồn tại, hệ thống bị ảnh hưởng và ngoại lệ chưa xử lý.

### Bảo vệ dữ liệu và mã hóa

Kiểm tra phân loại, quyền truy cập, mã hóa khi lưu và truyền, quản lý khóa, lưu giữ, xóa và cách nhà cung cấp xử lý bản sao. Với dịch vụ xử lý dữ liệu, cần xác minh cả dữ liệu chính, bản sao lưu và môi trường hỗ trợ nếu thuộc phạm vi.

### Ghi nhật ký và giám sát

Theo dõi phạm vi log, thời gian lưu, đồng bộ thời gian, khả năng truy xuất và cơ chế cảnh báo. Xác định nhà cung cấp có thông báo sự kiện quan trọng đúng thời hạn và cung cấp thông tin đủ để điều tra hay không.

### Quản lý thay đổi

Kiểm tra thay đổi cấu hình, kiến trúc, phiên bản, luồng dữ liệu, quyền truy cập và môi trường có được đánh giá, phê duyệt, kiểm thử và thông báo đúng điều kiện không.

### Sao lưu và khôi phục

Theo dõi kết quả sao lưu, kiểm tra tính toàn vẹn, thử khôi phục, mục tiêu RTO/RPO và phụ thuộc của phương án dự phòng. Một báo cáo “backup thành công” không chứng minh dữ liệu có thể khôi phục đầy đủ.

### Ứng phó sự cố

Đánh giá quy trình thông báo, phối hợp điều tra, bảo toàn bằng chứng, hỗ trợ khôi phục và phân tích nguyên nhân. Theo dõi các cam kết sau sự cố và kiểm tra biện pháp phòng ngừa tái diễn.

### Nhân sự và nhận thức

Với dịch vụ có nhân sự nhà cung cấp truy cập dữ liệu hoặc hệ thống, có thể theo dõi kiểm tra lý lịch theo phạm vi được phép, đào tạo, cam kết bảo mật, thay đổi nhân sự và thu hồi quyền khi kết thúc nhiệm vụ.

## 9. Đánh giá báo cáo assurance và chứng nhận của nhà cung cấp

Nhà cung cấp có thể cung cấp báo cáo kiểm toán, chứng nhận, kết quả penetration test hoặc báo cáo kiểm soát. Các tài liệu này hữu ích nhưng cần đọc phạm vi và giới hạn trước khi dựa vào.

### Kiểm tra đối tượng và phạm vi

Xác định pháp nhân, dịch vụ, hệ thống, địa điểm, quy trình và nhà thầu phụ được bao phủ. Một báo cáo của tập đoàn có thể không bao gồm dịch vụ hoặc trung tâm dữ liệu mà tổ chức đang sử dụng.

### Kiểm tra thời kỳ và ngày phát hành

Xác định kỳ kiểm tra, ngày phát hành, thời gian từ kỳ kết thúc đến hiện tại và sự kiện trọng yếu xảy ra sau đó. Một báo cáo cũ có thể không phản ánh kiến trúc hoặc kiểm soát hiện tại.

### Đọc loại kết luận

Phân biệt báo cáo đánh giá thiết kế tại một thời điểm với báo cáo kiểm tra hiệu lực vận hành trong một khoảng thời gian. Đọc ý kiến, ngoại lệ, phát hiện, giới hạn và phản hồi quản lý.

### Kiểm tra complementary user entity controls

Một số báo cáo nêu các kiểm soát mà khách hàng cần tự thực hiện để mô hình kiểm soát tổng thể đạt mục tiêu. Tổ chức phải xác định các trách nhiệm này và kiểm tra mình đã triển khai chưa; không thể giả định nhà cung cấp đã bao phủ toàn bộ.

### Kiểm tra phát hiện và hành động

Đánh giá mức độ nghiêm trọng, phạm vi, trạng thái khắc phục và bằng chứng xác minh. Nếu phát hiện liên quan dịch vụ đang sử dụng chưa được đóng, cần đánh giá rủi ro còn lại và yêu cầu kế hoạch cụ thể.

### Bổ sung đánh giá khi báo cáo chưa đủ

Nếu báo cáo không bao phủ phạm vi, thời kỳ hoặc kiểm soát trọng yếu, có thể cần yêu cầu bằng chứng bổ sung, xác nhận của nhà cung cấp, đánh giá độc lập riêng hoặc kiểm tra theo quyền hợp đồng. Không nên xem chứng nhận là bằng chứng bao quát mọi rủi ro.

## 10. Giám sát nhà thầu phụ và chuỗi cung ứng

Nhà cung cấp chính có thể sử dụng nhà thầu phụ, nền tảng hoặc dịch vụ khác để hoàn thành nghĩa vụ. Rủi ro có thể phát sinh ở bất kỳ mắt xích nào trong chuỗi.

### Lập danh mục nhà thầu phụ

Ghi nhận tên, dịch vụ, địa điểm, loại dữ liệu, quyền truy cập, mức trọng yếu và quan hệ với nhà cung cấp chính. Xác định bên nào có thể thay đổi nhà thầu phụ và điều kiện thông báo hoặc chấp thuận.

### Theo dõi thay đổi

Yêu cầu nhà cung cấp thông báo trước hoặc trong thời hạn hợp đồng khi bổ sung, thay thế hoặc chấm dứt nhà thầu phụ. Đánh giá tác động đến dữ liệu, địa điểm, quyền truy cập, nghĩa vụ và khả năng kiểm tra.

### Trách nhiệm xuyên suốt

Hợp đồng cần làm rõ nhà cung cấp chính chịu trách nhiệm thế nào đối với hành vi của nhà thầu phụ, cách chuyển tiếp yêu cầu bảo mật, thông báo sự cố, quyền kiểm toán và khắc phục. Không nên giả định nghĩa vụ được chuyển đầy đủ chỉ vì nhà cung cấp nói rằng đã ký hợp đồng với bên phụ.

### Rủi ro tập trung

Nhiều nhà cung cấp có thể cùng sử dụng một nền tảng, trung tâm dữ liệu hoặc dịch vụ định danh. Một sự cố ở nhà thầu phụ dùng chung có thể ảnh hưởng nhiều dịch vụ. Tổ chức cần nhận diện điểm tập trung và đánh giá phương án dự phòng.

### Khi không thể có đầy đủ thông tin

Nếu nhà cung cấp không thể công bố một số chi tiết vì bí mật thương mại, cần xác định thông tin tối thiểu để đánh giá rủi ro, chẳng hạn loại dịch vụ, địa điểm, chứng nhận hoặc kết quả kiểm tra độc lập. Ghi rõ giới hạn và xem xét liệu mức minh bạch đó có phù hợp với mức trọng yếu hay không.

## 11. Theo dõi sự cố, lỗ hổng và thay đổi trọng yếu

Monitoring cần có cơ chế phản ứng khi xuất hiện sự kiện có thể làm thay đổi đáng kể mức rủi ro.

### Sự cố an toàn thông tin

Khi nhà cung cấp báo sự cố, tổ chức cần xác định dịch vụ, dữ liệu, hệ thống, thời điểm, phạm vi, tác động và nghĩa vụ thông báo. Theo dõi quá trình điều tra, bảo toàn bằng chứng, khôi phục, thông tin cập nhật và hành động phòng ngừa.

### Lỗ hổng nghiêm trọng

Yêu cầu nhà cung cấp thông tin về thành phần bị ảnh hưởng, khả năng khai thác, biện pháp giảm thiểu, thời hạn vá và bằng chứng xác minh. Đánh giá liệu tổ chức có cần cô lập kết nối, hạn chế quyền hoặc chuyển dịch vụ tạm thời.

### Thay đổi kiến trúc hoặc địa điểm

Thay đổi vùng đám mây, trung tâm dữ liệu, vị trí xử lý, mô hình mã hóa hoặc giao diện có thể ảnh hưởng nghĩa vụ và rủi ro. Cần thực hiện đánh giá tác động trước khi thay đổi có hiệu lực nếu hợp đồng yêu cầu thông báo hoặc chấp thuận.

### Thay đổi quyền và nhân sự

Theo dõi người hỗ trợ, quản trị viên, tài khoản dịch vụ và nhà thầu phụ. Khi nhân sự thay đổi, quyền phải được cập nhật hoặc thu hồi theo quy trình và bằng chứng.

### Suy giảm tài chính hoặc vận hành

Dấu hiệu như chậm trả lương, cắt giảm nhân sự trọng yếu, tái cấu trúc, tranh chấp, gián đoạn kéo dài hoặc thay đổi quyền sở hữu có thể ảnh hưởng khả năng cung cấp dịch vụ. Cần đánh giá tính liên tục và phương án chuyển đổi.

### Kích hoạt đánh giá lại

Sự kiện trọng yếu cần mở đánh giá rủi ro mới hoặc cập nhật hồ sơ hiện tại. Không chờ đến kỳ rà soát thường niên nếu điều kiện thay đổi đáng kể.

## 12. Đánh giá định kỳ và họp rà soát dịch vụ

Rà soát định kỳ giúp tổng hợp dữ liệu rời rạc và thống nhất quyết định giữa nhà cung cấp với tổ chức.

### Chuẩn bị trước cuộc họp

- Thu thập SLA, KPI, KRI và báo cáo vận hành kỳ trước.
- Tổng hợp sự cố, lỗ hổng, thay đổi, phát hiện và hành động mở.
- Rà soát báo cáo assurance, chứng nhận và kết quả kiểm thử.
- Kiểm tra nhà thầu phụ, địa điểm, quyền truy cập và phụ thuộc mới.
- Xác định vấn đề cần quyết định, nguồn lực hoặc leo thang.
- Gửi agenda và dữ liệu trước để các owner chuẩn bị.

### Nội dung cuộc họp

1. Tình trạng dịch vụ và kết quả SLA.
2. Sự cố, nguyên nhân, tác động và bài học.
3. Kiểm soát an toàn thông tin và thay đổi trọng yếu.
4. Lỗ hổng, phát hiện assurance và kế hoạch khắc phục.
5. Nhà thầu phụ và phụ thuộc chuỗi cung ứng.
6. Khả năng liên tục, khôi phục và kiểm thử.
7. Rủi ro còn lại, ngoại lệ và vấn đề vượt ngưỡng.
8. Hành động, owner, thời hạn và quyết định tiếp theo.

### Biên bản và theo dõi

Biên bản cần ghi người tham dự, dữ liệu được xem xét, quyết định, bất đồng, hành động, owner, hạn và vấn đề cần leo thang. Hành động cần được theo dõi trong hệ thống có mã định danh; không chỉ lưu trong biên bản họp.

### Tần suất rà soát

Nhà cung cấp trọng yếu có thể cần rà soát hằng tháng hoặc theo quý; nhà cung cấp ít trọng yếu có thể theo chu kỳ dài hơn. Tần suất phải phù hợp với rủi ro, thay đổi và yêu cầu hợp đồng. Sự cố nghiêm trọng có thể cần cuộc họp bất thường.

## 13. Quản lý sai lệch, khắc phục và leo thang

Khi nhà cung cấp không đạt yêu cầu, tổ chức cần xử lý có cấu trúc để giảm rủi ro và bảo đảm hành động có hiệu quả.

### Phân loại sai lệch

Sai lệch có thể là không đạt SLA, thiếu bằng chứng, kiểm soát thất bại, phát hiện lỗ hổng, vi phạm điều khoản, thông báo chậm, thay đổi không được phê duyệt hoặc sự cố lặp lại. Mỗi loại cần xác định mức độ, tác động và tuyến xử lý.

### Yêu cầu kế hoạch khắc phục

Kế hoạch nên nêu nguyên nhân gốc, phạm vi ảnh hưởng, hành động sửa chữa, hành động phòng ngừa tái diễn, owner, nguồn lực, mốc trung gian, hạn hoàn thành và bằng chứng xác minh. Một lời cam kết “sẽ cải thiện” không đủ để đóng vấn đề.

### Biện pháp tạm thời

Trong khi chờ khắc phục, tổ chức có thể giới hạn quyền truy cập, tăng giám sát, giảm dữ liệu chia sẻ, tạm dừng chức năng, chuyển một phần tải hoặc kích hoạt phương án dự phòng. Biện pháp cần được đánh giá rủi ro và phê duyệt đúng thẩm quyền.

### Xác minh hoàn thành

Không đóng phát hiện chỉ dựa trên trạng thái do nhà cung cấp tự khai báo. Cần kiểm tra bằng chứng, kết quả thử nghiệm hoặc báo cáo độc lập phù hợp. Nếu khắc phục một phần, giữ lại các vấn đề còn mở và đánh giá rủi ro còn lại.

### Leo thang

Điều kiện leo thang có thể gồm sự cố nghiêm trọng, vi phạm nghĩa vụ bắt buộc, SLA không đạt lặp lại, hành động quá hạn, không cung cấp bằng chứng, thay đổi trái phép hoặc rủi ro vượt khẩu vị. Tuyến leo thang có thể từ service manager đến vendor manager, risk owner, lãnh đạo và ủy ban rủi ro theo ma trận thẩm quyền.

### Chấp nhận rủi ro còn lại

Nếu không thể khắc phục ngay, risk owner cần đánh giá rủi ro còn lại và trình cấp có thẩm quyền. Quyết định phải ghi phạm vi, thời hạn, biện pháp bù đắp, trigger rà soát và kế hoạch kết thúc. Việc nhà cung cấp chưa khắc phục không tự động tạo ra chấp nhận rủi ro.

## 14. Rủi ro tập trung và khả năng thay thế

Tổ chức có thể phụ thuộc vào một nhà cung cấp cho nhiều dịch vụ hoặc vào một nhà thầu phụ dùng chung. Sự cố ở điểm tập trung có thể ảnh hưởng nhiều hệ thống cùng lúc.

### Nhận diện tập trung

Phân tích theo nhà cung cấp, công ty mẹ, nhà thầu phụ, nền tảng, vùng địa lý, trung tâm dữ liệu, công nghệ và nhóm nhân sự chủ chốt. Cần xác định các quan hệ gián tiếp thay vì chỉ nhìn nhà cung cấp ký hợp đồng trực tiếp.

### Đánh giá tác động dây chuyền

Xác định dịch vụ, quy trình, pháp nhân và khách hàng nào bị ảnh hưởng nếu nhà cung cấp hoặc nền tảng chung ngừng hoạt động. Xem xét tác động đến dữ liệu, thanh toán, định danh, hỗ trợ, sao lưu và giám sát.

### Khả năng thay thế

Đánh giá có thể chuyển sang nhà cung cấp khác hoặc phương án nội bộ không, thời gian chuyển đổi, khả năng tương thích, quyền di chuyển dữ liệu, phụ thuộc định dạng và năng lực nhân sự. Một phương án thay thế chỉ có giá trị nếu đã được lập kế hoạch và kiểm thử phù hợp.

### Kế hoạch giảm tập trung

Có thể giảm rủi ro bằng đa dạng hóa, dự phòng, thiết kế có khả năng chuyển đổi, lưu bản sao độc lập, điều khoản hỗ trợ chuyển giao hoặc giảm phạm vi phụ thuộc. Cần cân nhắc chi phí, độ phức tạp và rủi ro mới do nhiều nhà cung cấp tạo ra.

### Không nhầm đa nhà cung cấp với dự phòng độc lập

Hai nhà cung cấp có thể cùng phụ thuộc một nền tảng, nhà thầu phụ hoặc khu vực. Cần xác minh tính độc lập thực tế của chuỗi cung ứng trước khi kết luận đã giảm rủi ro tập trung.

## 15. Quản lý hồ sơ và bằng chứng monitoring

Hồ sơ giám sát cần cho phép tổ chức truy xuất nhà cung cấp nào được theo dõi, tiêu chí nào được sử dụng, ai đã rà soát, phát hiện gì và quyết định ra sao.

### Hồ sơ cốt lõi

- Danh mục nhà cung cấp, dịch vụ và mức phân tầng.
- Hợp đồng, SLA, phụ lục và ma trận trách nhiệm.
- Kế hoạch monitoring, KPI, KRI và ngưỡng cảnh báo.
- Báo cáo SLA, vận hành, bảo mật và khả năng liên tục.
- Báo cáo assurance, chứng nhận, penetration test và kết quả kiểm thử.
- Danh sách nhà thầu phụ, địa điểm và thay đổi liên quan.
- Incident log, vulnerability log và change log.
- Biên bản rà soát dịch vụ và quyết định.
- Phát hiện, kế hoạch khắc phục, bằng chứng xác minh và trạng thái.
- Đánh giá rủi ro, ngoại lệ và quyết định chấp nhận rủi ro.
- Hồ sơ gia hạn, chuyển đổi và kết thúc dịch vụ.

### Chất lượng bằng chứng

Bằng chứng nên có nguồn, thời điểm, phạm vi, người tạo, người rà soát và kết quả. Một biểu đồ SLA không có định nghĩa phép đo hoặc nguồn dữ liệu có thể không đủ để chứng minh. Một chứng nhận không có phạm vi dịch vụ cũng không đủ để kết luận mọi kiểm soát liên quan đều được bao phủ.

### Bảo vệ thông tin

Hồ sơ nhà cung cấp có thể chứa dữ liệu cá nhân, thông tin hợp đồng, điểm yếu kỹ thuật và bí mật thương mại. Cần phân loại, giới hạn truy cập, lưu trữ an toàn, chia sẻ theo mục đích và lưu lịch sử thay đổi.

### Liên kết dữ liệu

Liên kết hồ sơ với Supplier ID, Contract ID, Service ID, System ID, Risk ID, Control ID, Incident ID và Action ID khi phù hợp. Mã định danh ổn định giúp tổng hợp và tránh nhầm nhà cung cấp có tên tương tự.

## 16. Chỉ số đánh giá hiệu quả monitoring

Chỉ số cần phản ánh chất lượng giám sát và khả năng kiểm soát rủi ro, không chỉ số lượng cuộc họp hoặc báo cáo nhận được.

| Khía cạnh | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Phạm vi | Tỷ lệ nhà cung cấp trọng yếu có kế hoạch monitoring được phê duyệt | Đo mức bao phủ chương trình |
| Đúng hạn | Tỷ lệ báo cáo và rà soát hoàn thành đúng lịch | Theo dõi kỷ luật monitoring |
| SLA | Tỷ lệ chỉ số dịch vụ đạt ngưỡng | Đánh giá chất lượng cam kết |
| Bảo mật | Số lỗ hổng nghiêm trọng quá hạn và phát hiện kiểm soát mở | Nhận diện rủi ro chưa xử lý |
| Sự cố | Số sự cố theo mức độ và thời gian thông báo | Đánh giá khả năng phát hiện và phối hợp |
| Khắc phục | Tỷ lệ hành động khắc phục được xác minh đúng hạn | Đánh giá hiệu quả xử lý vấn đề |
| Bằng chứng | Tỷ lệ yêu cầu bằng chứng được đáp ứng đầy đủ và đúng hạn | Đánh giá khả năng giải trình |
| Chuỗi cung ứng | Tỷ lệ nhà cung cấp trọng yếu có danh sách nhà thầu phụ cập nhật | Theo dõi mức minh bạch chuỗi cung ứng |
| Tập trung | Số dịch vụ trọng yếu phụ thuộc một nhà cung cấp hoặc nền tảng | Nhận diện điểm tập trung |
| Gia hạn | Tỷ lệ hợp đồng trọng yếu được rà soát rủi ro trước khi gia hạn | Bảo đảm quyết định có dữ liệu cập nhật |
| Exit readiness | Tỷ lệ dịch vụ trọng yếu có kế hoạch chuyển đổi hoặc kết thúc được rà soát | Đánh giá khả năng rời dịch vụ |

Mỗi chỉ số cần định nghĩa công thức, mẫu số, nguồn dữ liệu, tần suất, owner và ngưỡng. Không nên dùng một chỉ số đơn lẻ để kết luận nhà cung cấp an toàn hoặc không an toàn.

### Báo cáo theo mức trọng yếu

Lãnh đạo cần nhìn thấy riêng nhà cung cấp trọng yếu, rủi ro vượt ngưỡng, sự cố nghiêm trọng, hành động quá hạn và thay đổi chưa đánh giá. Báo cáo tổng hợp không nên che giấu một vấn đề nghiêm trọng trong mức trung bình của toàn danh mục.

## 17. Vai trò và trách nhiệm

Monitoring hiệu quả cần sự phối hợp giữa người sở hữu dịch vụ, quản lý nhà cung cấp, risk owner và các chức năng kiểm soát.

| Vai trò | Trách nhiệm |
|---|---|
| Business / Service owner | Chịu trách nhiệm về mục tiêu dịch vụ, mức chấp nhận gián đoạn và kết quả kinh doanh |
| Vendor / Third-party manager | Quản lý quan hệ, hợp đồng, lịch rà soát, nghĩa vụ và giao tiếp với nhà cung cấp |
| Risk owner | Quản lý kịch bản rủi ro, đánh giá rủi ro còn lại và leo thang |
| Control owner | Theo dõi kiểm soát liên quan và xác nhận bằng chứng vận hành |
| System / Data owner | Xác nhận hệ thống, dữ liệu, quyền truy cập và tác động kỹ thuật |
| Security / GRC | Đặt tiêu chí an toàn thông tin, đánh giá rủi ro và theo dõi phát hiện |
| Legal / Compliance / Privacy | Rà soát nghĩa vụ, hợp đồng, dữ liệu và quyền chia sẻ |
| Procurement | Phối hợp lựa chọn, điều khoản thương mại và gia hạn |
| Action owner | Thực hiện hành động khắc phục và cung cấp bằng chứng |
| Executive sponsor / Risk committee | Quyết định vấn đề vượt thẩm quyền, nguồn lực và mức chấp nhận |
| Nhà cung cấp | Thực hiện nghĩa vụ, báo cáo, thông báo thay đổi và khắc phục theo hợp đồng |

### Phân biệt vendor manager và risk owner

Vendor manager điều phối quan hệ và thực hiện hợp đồng. Risk owner chịu trách nhiệm quản lý một kịch bản rủi ro. Hai vai trò có thể phối hợp nhưng không thay thế nhau. Một nhà cung cấp có thể liên quan nhiều risk owner nếu hỗ trợ nhiều dịch vụ hoặc xử lý nhiều loại dữ liệu.

### RACI minh họa

| Hoạt động | Service owner | Vendor manager | Risk owner | Security / GRC | Nhà cung cấp |
|---|---|---|---|---|---|
| Phân tầng nhà cung cấp | A | R | C | C | I |
| Thiết lập kế hoạch monitoring | A | R | C | R/C | C |
| Gửi báo cáo dịch vụ | I | C | I | I | A/R |
| Xác minh kiểm soát bảo mật | C | C | C | A/R | R/C |
| Đánh giá rủi ro sự cố | C | C | A/R | R/C | R/C |
| Theo dõi hành động khắc phục | C | R | A | C | R |
| Quyết định gia hạn | A | R | C | C | I |

RACI chỉ là ví dụ. Tổ chức cần điều chỉnh theo cơ cấu, quyền hạn và điều khoản hợp đồng; không nên gán trách nhiệm cuối cùng cho nhà cung cấp đối với quyết định rủi ro nội bộ của tổ chức.

## 18. Quy trình monitoring nhà cung cấp

Quy trình sau giúp chuyển yêu cầu và rủi ro thành hoạt động theo dõi có thể vận hành.

### Bước 1: Xác nhận danh mục và phân tầng

Xác định nhà cung cấp, dịch vụ, pháp nhân, hệ thống, dữ liệu và mức trọng yếu. Rà soát căn cứ phân tầng và owner.

### Bước 2: Xác định nghĩa vụ và tiêu chí

Tập hợp hợp đồng, SLA, chính sách, yêu cầu pháp lý và điều kiện phê duyệt. Chuyển thành tiêu chí, chỉ số và bằng chứng cần theo dõi.

### Bước 3: Đánh giá rủi ro và phụ thuộc

Xem xét kịch bản, tác động, quyền truy cập, dữ liệu, nhà thầu phụ, khả năng thay thế và rủi ro tập trung. Xác định ngưỡng cảnh báo.

### Bước 4: Lập kế hoạch monitoring

Chọn hoạt động, nguồn dữ liệu, tần suất, owner, reviewer, approver và tuyến escalation. Đặt lịch định kỳ và trigger theo sự kiện.

### Bước 5: Thu thập thông tin và bằng chứng

Nhận báo cáo, dữ liệu SLA, báo cáo assurance, chứng nhận, log, kết quả kiểm thử và thông báo thay đổi. Kiểm tra nguồn, phạm vi và thời kỳ.

### Bước 6: Đánh giá kết quả

So sánh với tiêu chí, phân tích xu hướng, xác định sai lệch, rủi ro mới và bằng chứng chưa đầy đủ. Liên kết với risk register và issue tracker.

### Bước 7: Trao đổi và xác minh với nhà cung cấp

Yêu cầu giải thích, dữ liệu bổ sung hoặc xác nhận. Ghi nhận ý kiến, bất đồng, cam kết và thời hạn.

### Bước 8: Yêu cầu khắc phục hoặc biện pháp tạm thời

Giao action owner, tiêu chí hoàn thành, hạn và bằng chứng. Nếu rủi ro cao, áp dụng hạn chế hoặc kiểm soát bổ sung theo thẩm quyền.

### Bước 9: Leo thang và quyết định

Chuyển cấp khi vượt ngưỡng, sự cố nghiêm trọng, vi phạm nghĩa vụ hoặc hành động quá hạn. Cấp có thẩm quyền quyết định tiếp tục, hạn chế, chấp nhận rủi ro, thay đổi hoặc chấm dứt.

### Bước 10: Rà soát và cập nhật hồ sơ

Cập nhật phân tầng, risk rating, trạng thái kiểm soát, nhà thầu phụ, hành động, bằng chứng và ngày rà soát tiếp theo. Lưu quyết định và lịch sử.

## 19. Tình huống thực hành: giám sát nhà cung cấp dịch vụ đám mây

Một doanh nghiệp sử dụng nền tảng đám mây để lưu trữ dữ liệu khách hàng và vận hành ứng dụng giao dịch. Nhà cung cấp được phân tầng trọng yếu do xử lý dữ liệu quan trọng, có quyền quản trị hạ tầng và khó thay thế trong ngắn hạn.

### Thiết lập kế hoạch

Tổ chức xác định các tiêu chí: mức sẵn sàng dịch vụ, thời gian thông báo sự cố, quản lý quyền hỗ trợ, xử lý lỗ hổng, mã hóa, kiểm thử khôi phục, nhà thầu phụ và báo cáo assurance. Mỗi tiêu chí có owner, nguồn dữ liệu, tần suất và ngưỡng.

### Theo dõi định kỳ

Hằng tháng, service owner xem báo cáo SLA và sự cố; security/GRC rà soát lỗ hổng nghiêm trọng, quyền hỗ trợ và thông báo thay đổi; vendor manager theo dõi hành động và phụ lục hợp đồng. Theo quý, nhóm rà soát báo cáo assurance, phạm vi chứng nhận, phát hiện mở và kết quả kiểm thử khôi phục.

### Phát hiện và đánh giá

Trong một kỳ, nhà cung cấp báo cáo một lỗ hổng nghiêm trọng ở thành phần quản trị. Bản vá chưa sẵn sàng, nhưng có biện pháp giảm thiểu tạm thời. Tổ chức xác định hệ thống bị ảnh hưởng, quyền khai thác, dữ liệu, thời gian phơi nhiễm và hiệu lực biện pháp. Risk owner đánh giá rủi ro còn lại và yêu cầu bằng chứng kiểm tra.

### Khắc phục và quyết định

Nhà cung cấp cung cấp mốc vá, biện pháp tạm thời và kết quả kiểm thử. Tổ chức tăng giám sát, giới hạn quyền hỗ trợ và theo dõi đến khi bản vá được xác minh. Nếu nhà cung cấp không đáp ứng mốc hoặc biện pháp tạm thời thất bại, vấn đề được leo thang để xem xét hạn chế dịch vụ hoặc phương án chuyển đổi.

### Bài học

Việc có chứng nhận và SLA đạt mục tiêu không loại bỏ nhu cầu theo dõi lỗ hổng cụ thể. Monitoring cần kết hợp báo cáo định kỳ với đánh giá theo sự kiện và quyết định dựa trên rủi ro còn lại.

## 20. Tình huống thực hành: nhà cung cấp xử lý dữ liệu thuê nhà thầu phụ

Một nhà cung cấp dịch vụ chăm sóc khách hàng thuê một đơn vị khác để hỗ trợ phân tích và lưu trữ bản ghi trao đổi. Đơn vị phụ có thể truy cập dữ liệu khách hàng và đặt hạ tầng ở địa điểm khác với nhà cung cấp chính.

### Phát hiện thay đổi

Trong kỳ rà soát, vendor manager nhận thông báo nhà cung cấp muốn bổ sung nhà thầu phụ. Tổ chức xác định dữ liệu được chia sẻ, mục đích, địa điểm, quyền truy cập, thời hạn lưu, khả năng xóa và điều khoản áp dụng.

### Đánh giá tác động

Risk owner xem xét nguy cơ truy cập trái phép, chuyển dữ liệu ngoài phạm vi, khó kiểm tra hoặc chậm thông báo sự cố. Legal/privacy xác minh nghĩa vụ hợp đồng và điều kiện xử lý dữ liệu. Security kiểm tra bằng chứng kiểm soát truy cập, mã hóa, log và khả năng thu hồi quyền.

### Điều kiện chấp thuận và giám sát

Nếu được chấp thuận theo hợp đồng, tổ chức cập nhật danh mục nhà thầu phụ, yêu cầu chuyển tiếp nghĩa vụ, thông báo sự cố, quyền kiểm tra và bằng chứng định kỳ. Kế hoạch monitoring bổ sung kiểm tra quyền truy cập, địa điểm xử lý và kết quả đánh giá của nhà thầu phụ.

### Khi không đáp ứng điều kiện

Nếu nhà cung cấp không cung cấp đủ thông tin hoặc không thể bảo đảm nghĩa vụ được chuyển tiếp, tổ chức cần yêu cầu bổ sung, hạn chế phạm vi dữ liệu hoặc không chấp thuận thay đổi theo quyền hợp đồng. Quyết định cần được ghi lại cùng đánh giá rủi ro và người phê duyệt.

## 21. Gia hạn, chuyển đổi và kết thúc dịch vụ

Monitoring cần hỗ trợ quyết định vòng đời, không chỉ theo dõi trong lúc hợp đồng còn hiệu lực.

### Rà soát trước gia hạn

Trước khi gia hạn, đánh giá SLA, sự cố, phát hiện, hành động, rủi ro còn lại, thay đổi dịch vụ, giá trị kinh doanh, năng lực nhà cung cấp và phương án thay thế. Xác định điều khoản cần sửa, quyền kiểm tra, thông báo và trách nhiệm mới.

### Quyết định tiếp tục

Có thể tiếp tục khi nhà cung cấp đáp ứng yêu cầu, rủi ro còn lại nằm trong giới hạn và kế hoạch monitoring phù hợp. Cần ghi người phê duyệt, căn cứ và điều kiện.

### Quyết định tiếp tục có điều kiện

Nếu còn vấn đề nhưng có thể kiểm soát, tổ chức có thể yêu cầu kế hoạch khắc phục, biện pháp tạm thời, thời hạn và trigger thu hồi. Việc tiếp tục phải được phê duyệt theo thẩm quyền và không làm mất quyền xử lý vi phạm hợp đồng.

### Chuẩn bị chuyển đổi

Kế hoạch chuyển đổi cần bao gồm dữ liệu, định dạng, quyền sử dụng, tích hợp, thời gian chạy song song, nhân sự, hỗ trợ và kiểm thử. Cần đánh giá rủi ro gián đoạn hoặc mất dữ liệu trong giai đoạn chuyển.

### Kết thúc và thu hồi

Xác minh tài khoản, khóa, token, kết nối và quyền hỗ trợ đã bị thu hồi; dữ liệu và bản sao được trả hoặc xóa theo điều kiện; tài sản được bàn giao; hồ sơ cần lưu được bảo toàn; và các nhà thầu phụ liên quan đã được xử lý. Lưu xác nhận và bằng chứng kết thúc.

### Theo dõi sau kết thúc

Một số nghĩa vụ có thể tiếp tục sau khi hợp đồng chấm dứt, chẳng hạn bảo mật, hỗ trợ điều tra, lưu giữ hồ sơ hoặc xóa dữ liệu. Cần xác định owner theo dõi các nghĩa vụ còn hiệu lực và điều kiện kết thúc cuối cùng.

## 22. Những sai lầm thường gặp

**Chỉ theo dõi SLA.** SLA đạt không chứng minh kiểm soát bảo mật hiệu quả. Cần theo dõi rủi ro, dữ liệu, quyền truy cập, sự cố và phụ thuộc.

**Giám sát mọi nhà cung cấp như nhau.** Cách này lãng phí nguồn lực hoặc bỏ sót nhà cung cấp trọng yếu. Cần phân tầng dựa trên tác động và mức phơi nhiễm.

**Dựa hoàn toàn vào tự khai báo.** Báo cáo nhà cung cấp cần được kiểm tra phạm vi, nguồn, thời kỳ và bằng chứng độc lập khi phù hợp.

**Coi chứng nhận là bảo đảm toàn diện.** Chứng nhận có phạm vi, thời kỳ và ngoại lệ. Cần xác định dịch vụ thực tế có được bao phủ không.

**Không theo dõi nhà thầu phụ.** Rủi ro có thể nằm ở tầng sâu của chuỗi cung ứng. Cần danh mục, thông báo thay đổi và điều kiện chuyển tiếp nghĩa vụ.

**Không đặt ngưỡng và hành động cho chỉ số.** Một dashboard không có định nghĩa và escalation không giúp ra quyết định. Mỗi chỉ số cần owner, ngưỡng và cách xử lý.

**Không xác minh hành động khắc phục.** Trạng thái “đã hoàn thành” do nhà cung cấp báo cáo không chứng minh vấn đề đã được xử lý hiệu quả.

**Không đánh giá thay đổi.** Chuyển địa điểm, nền tảng hoặc mô hình hỗ trợ có thể làm thay đổi rủi ro và nghĩa vụ. Cần trigger đánh giá trước hoặc ngay khi thay đổi theo thỏa thuận.

**Bỏ qua rủi ro tập trung.** Nhiều dịch vụ có thể cùng phụ thuộc một nền tảng hoặc nhà thầu phụ. Cần xem xét tác động đồng thời và khả năng thay thế.

**Gia hạn tự động.** Quan hệ lâu năm không bảo đảm rủi ro vẫn phù hợp. Cần rà soát dữ liệu giám sát trước khi gia hạn.

**Không chuẩn bị exit.** Khi nhà cung cấp gặp sự cố hoặc chấm dứt đột ngột, tổ chức có thể không lấy được dữ liệu hoặc không thu hồi quyền. Cần duy trì kế hoạch chuyển đổi và kiểm thử phù hợp.

**Coi thuê ngoài là chuyển giao trách nhiệm.** Tổ chức vẫn cần quản lý rủi ro đối với dịch vụ, dữ liệu và nghĩa vụ của mình. Cần phân định trách nhiệm rõ ràng.

## 23. Câu hỏi tự kiểm tra

1. Monitoring nhà cung cấp là gì và khác thẩm định trước hợp đồng như thế nào?
2. Vì sao theo dõi SLA chưa đủ để đánh giá rủi ro nhà cung cấp?
3. Những tiêu chí nào cần dùng để phân tầng nhà cung cấp?
4. Phân biệt SLA, KPI và KRI bằng ví dụ.
5. Một kế hoạch monitoring cần xác định những trường thông tin nào?
6. Khi đọc báo cáo assurance của nhà cung cấp, cần kiểm tra phạm vi, thời kỳ và loại kết luận ra sao?
7. Vì sao complementary user entity controls cần được tổ chức tự xác minh?
8. Những thay đổi nào của nhà cung cấp cần kích hoạt đánh giá rủi ro lại?
9. Làm thế nào để giám sát nhà thầu phụ và rủi ro tập trung?
10. Khi nhà cung cấp có phát hiện nghiêm trọng chưa khắc phục, tổ chức cần theo dõi và leo thang thế nào?
11. Những điều kiện nào cần được xác minh trước khi gia hạn hợp đồng?
12. Vì sao kế hoạch kết thúc dịch vụ cần bao gồm thu hồi quyền và xử lý dữ liệu?

## Kết luận

Monitoring nhà cung cấp là hoạt động theo dõi có hệ thống để xác minh nghĩa vụ, chất lượng dịch vụ và kiểm soát rủi ro được duy trì trong suốt quan hệ hợp tác. Chương trình cần phân tầng theo mức trọng yếu, xác định tiêu chí từ hợp đồng và rủi ro, kết hợp SLA, KPI, KRI, báo cáo assurance, bằng chứng vận hành và giám sát theo sự kiện. Tổ chức phải theo dõi kiểm soát an toàn thông tin, sự cố, lỗ hổng, thay đổi, nhà thầu phụ và rủi ro tập trung; đồng thời phân công owner, đặt ngưỡng, yêu cầu khắc phục và leo thang đúng thẩm quyền. Kết quả monitoring cần được dùng khi gia hạn, chuyển đổi hoặc kết thúc dịch vụ, bao gồm thu hồi quyền, trả hoặc xóa dữ liệu và duy trì nghĩa vụ còn hiệu lực. Khi được liên kết với risk register và hồ sơ hợp đồng, hoạt động giám sát giúp tổ chức duy trì hiểu biết cập nhật, kiểm soát rủi ro còn lại và giải trình quyết định dựa trên bằng chứng.
