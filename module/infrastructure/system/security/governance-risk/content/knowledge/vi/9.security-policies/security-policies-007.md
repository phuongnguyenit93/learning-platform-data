# Incident response policy

Trong chương **Chính sách bảo mật**, *incident response policy* là chính sách quy định cách tổ chức chuẩn bị, phát hiện, báo cáo, đánh giá, xử lý và rút kinh nghiệm từ các sự cố an toàn thông tin. Chính sách xác lập mục tiêu, phạm vi, nguyên tắc, vai trò, quyền hạn và yêu cầu tối thiểu để mọi đơn vị phối hợp nhất quán khi một sự kiện có thể ảnh hưởng đến tài sản, dữ liệu, dịch vụ hoặc hoạt động kinh doanh.

Trong module **SECURITY_GOVERNANCE_RISK**, chính sách ứng phó sự cố là một phần của quản trị rủi ro. Chính sách liên kết việc nhận diện tài sản, đánh giá tác động, lựa chọn biện pháp ứng phó và theo dõi rủi ro còn lại với quyết định của người có thẩm quyền. Nó cũng yêu cầu phân định trách nhiệm và lưu bằng chứng đủ tin cậy để hỗ trợ quản trị, tuân thủ và kiểm toán.

## 1. Incident response policy là gì?

Incident response policy, hay **chính sách ứng phó sự cố**, là văn bản cấp quản trị nêu cam kết và yêu cầu bắt buộc của tổ chức khi xử lý sự cố an toàn thông tin. Chính sách trả lời các câu hỏi:

- Chính sách áp dụng cho những tài sản, đơn vị, nhân sự và nhà cung cấp nào?
- Sự kiện nào cần được báo cáo và khi nào được phân loại thành sự cố?
- Ai có trách nhiệm tiếp nhận, đánh giá, chỉ huy và phê duyệt hành động?
- Ai có quyền cô lập hệ thống, tạm dừng dịch vụ, thu hồi thông tin xác thực hoặc kích hoạt kế hoạch liên tục?
- Khi nào phải thông báo cho lãnh đạo, khách hàng, đối tác hoặc cơ quan có thẩm quyền?
- Bằng chứng nào cần được bảo toàn và ai chịu trách nhiệm quản lý?
- Khi nào sự cố được xem là đã xử lý, và ai theo dõi hành động khắc phục sau sự cố?

Chính sách thiết lập các yêu cầu chung và quyền hạn. Kế hoạch ứng phó (*incident response plan*) mô tả cách tổ chức kích hoạt và điều phối năng lực ứng phó. Quy trình hoặc sổ tay xử lý (*playbook/runbook*) hướng dẫn các bước cụ thể cho từng loại sự cố, chẳng hạn mã độc tống tiền, lộ dữ liệu, chiếm quyền tài khoản hoặc tấn công từ chối dịch vụ.

Ba lớp tài liệu cần nhất quán: quy trình kỹ thuật không được vượt quyền đã quy định trong chính sách; kế hoạch ứng phó phải có cách huy động vai trò và nguồn lực; chính sách phải đủ rõ để người thực hiện biết trách nhiệm và tuyến báo cáo.

## 2. Mục tiêu và nguyên tắc của chính sách

Mục tiêu của chính sách là giảm tác động của sự cố, duy trì hoạt động trọng yếu, bảo vệ con người và dữ liệu, đáp ứng nghĩa vụ áp dụng và tạo điều kiện khôi phục an toàn. Chính sách cũng giúp tổ chức học từ sự cố để giảm khả năng tái diễn.

Các nguyên tắc nền tảng gồm:

1. **Báo cáo kịp thời:** nhân viên và nhà cung cấp phải biết cách báo cáo dấu hiệu bất thường mà không cần tự xác minh đầy đủ trước khi báo.
2. **Ưu tiên an toàn và giảm tác động:** bảo vệ con người, ngăn thiệt hại lan rộng và duy trì dịch vụ thiết yếu theo thứ tự ưu tiên đã xác định.
3. **Quyền chỉ huy rõ ràng:** chỉ định người có thẩm quyền điều phối, phân công nhiệm vụ và nâng cấp quyết định.
4. **Phản ứng tương xứng:** lựa chọn biện pháp dựa trên mức độ nghiêm trọng, phạm vi ảnh hưởng, độ nhạy cảm của tài sản và rủi ro phát sinh từ chính hành động ứng phó.
5. **Bảo toàn bằng chứng:** ghi nhận nguồn, thời điểm, người xử lý và các thay đổi đối với bằng chứng.
6. **Phối hợp có kiểm soát:** kết nối nhóm kỹ thuật, nghiệp vụ, pháp chế, truyền thông, nhân sự, nhà cung cấp và lãnh đạo theo vai trò đã định.
7. **Thông tin chính xác:** phân biệt dữ kiện đã xác minh, giả thuyết và phần chưa biết; chỉ người được ủy quyền mới phát ngôn chính thức.
8. **Khôi phục an toàn:** xác nhận nguyên nhân đã được xử lý và kiểm soát cần thiết có hiệu lực trước khi đưa hệ thống trở lại hoạt động đầy đủ.
9. **Cải tiến liên tục:** xem xét nguyên nhân gốc, điểm yếu trong quy trình và hiệu quả ứng phó sau mỗi sự cố hoặc diễn tập.

Tổ chức nên khuyến khích báo cáo thiện chí. Người phát hiện sự cố cần được hướng dẫn cách báo cáo và bảo vệ thông tin cần thiết. Văn hóa đổ lỗi hoặc trừng phạt người báo cáo có thể khiến sự cố bị che giấu và làm tăng thiệt hại.

## 3. Phạm vi áp dụng

Chính sách cần nêu rõ phạm vi để tránh khoảng trống khi sự cố xảy ra tại đơn vị, hệ thống hoặc nhà cung cấp khác nhau. Phạm vi thường bao gồm:

- Nhân viên, quản lý, cộng tác viên và người được cấp quyền truy cập tài sản của tổ chức.
- Hệ thống thông tin, ứng dụng, thiết bị đầu cuối, mạng, môi trường đám mây và phương tiện lưu trữ.
- Dữ liệu do tổ chức sở hữu, xử lý hoặc được giao bảo vệ, bao gồm dữ liệu khách hàng, nhân viên và đối tác.
- Quy trình nghiệp vụ và dịch vụ trọng yếu, kể cả quy trình phụ thuộc vào bên thứ ba.
- Nhà cung cấp, đơn vị gia công và đối tác có nghĩa vụ báo cáo hoặc phối hợp theo hợp đồng.
- Môi trường làm việc tại văn phòng, từ xa, thiết bị di động và các địa điểm vận hành khác.

Cần xác định cách xử lý khi sự cố nằm ngoài hạ tầng do tổ chức trực tiếp quản lý nhưng có thể ảnh hưởng đến dữ liệu hoặc dịch vụ của tổ chức. Hợp đồng với nhà cung cấp nên quy định đầu mối, cách thông báo, thời hạn phối hợp, quyền yêu cầu bằng chứng và trách nhiệm hỗ trợ điều tra trong phạm vi pháp luật cho phép.

## 4. Phân biệt sự kiện, cảnh báo và sự cố

Không phải mọi cảnh báo đều là sự cố, nhưng mọi dấu hiệu đáng ngờ cần được đánh giá theo tiêu chí đã thống nhất.

- **Sự kiện an toàn thông tin (security event):** một quan sát hoặc hoạt động có liên quan đến an toàn thông tin, chẳng hạn đăng nhập, thay đổi cấu hình hoặc truyền dữ liệu.
- **Cảnh báo (alert):** tín hiệu do con người hoặc hệ thống tạo ra khi phát hiện một điều kiện đáng chú ý. Cảnh báo có thể là dương tính thật hoặc cảnh báo sai.
- **Sự cố an toàn thông tin (security incident):** một hoặc nhiều sự kiện đã xác nhận hoặc có cơ sở hợp lý cho thấy tính bí mật, toàn vẹn, sẵn sàng hoặc yêu cầu bảo mật khác bị xâm phạm, hoặc có nguy cơ đáng kể gây ảnh hưởng đến tổ chức.
- **Vi phạm dữ liệu (data breach):** một dạng sự cố liên quan đến việc dữ liệu bị truy cập, tiết lộ, thay đổi, mất hoặc xử lý trái phép theo định nghĩa và nghĩa vụ áp dụng.

Tổ chức cần định nghĩa tiêu chí phân loại phù hợp với hoạt động và yêu cầu pháp lý, hợp đồng. Không nên chờ có bằng chứng tuyệt đối mới mở hồ sơ sự cố; thông tin ban đầu có thể chưa đầy đủ và cần được cập nhật trong quá trình điều tra.

Ví dụ: một lần đăng nhập thất bại có thể chỉ là sự kiện. Nhiều lần đăng nhập bất thường từ vị trí lạ có thể tạo cảnh báo. Khi có bằng chứng tài khoản bị chiếm quyền và được dùng để truy cập dữ liệu trái phép, sự kiện cần được quản lý như một sự cố.

## 5. Phân loại mức độ nghiêm trọng và ưu tiên

Phân loại giúp tổ chức huy động đúng nguồn lực và quyết định mức độ nâng cấp. Có thể đánh giá theo các yếu tố:

- Mức độ nhạy cảm và số lượng dữ liệu bị ảnh hưởng.
- Tầm quan trọng của hệ thống hoặc quy trình bị tác động.
- Phạm vi người dùng, khách hàng, đối tác hoặc địa điểm liên quan.
- Mức độ gián đoạn dịch vụ và thời gian dự kiến khôi phục.
- Khả năng lan rộng, duy trì quyền truy cập trái phép hoặc tái diễn.
- Tác động tài chính, pháp lý, hợp đồng, an toàn con người và uy tín.
- Khả năng đáp ứng nghĩa vụ thông báo hoặc thời hạn bắt buộc.
- Mức độ chắc chắn của thông tin hiện có và nguy cơ nếu trì hoãn hành động.

Ví dụ về mô hình bốn mức:

| Mức | Đặc điểm tham khảo | Hướng xử lý quản trị |
|---|---|---|
| Nghiêm trọng | Ảnh hưởng lớn đến dịch vụ trọng yếu, dữ liệu nhạy cảm trên diện rộng, nhiều đơn vị hoặc có nguy cơ gây thiệt hại nghiêm trọng | Kích hoạt chỉ huy ứng phó cấp cao, thông báo lãnh đạo theo ngưỡng, huy động nguồn lực ưu tiên và xem xét nghĩa vụ thông báo |
| Cao | Có dấu hiệu xâm nhập hoặc gián đoạn đáng kể, ảnh hưởng đến hệ thống quan trọng hoặc dữ liệu được bảo vệ | Ưu tiên điều tra và cô lập phù hợp, nâng cấp đến chủ sở hữu rủi ro và lãnh đạo chức năng |
| Trung bình | Phạm vi giới hạn, có kiểm soát bù đắp và chưa thấy tác động lớn đến hoạt động trọng yếu | Giao nhóm xử lý, theo dõi thời hạn và cập nhật hồ sơ |
| Thấp | Dấu hiệu có tác động nhỏ hoặc cảnh báo cần xác minh, chưa có bằng chứng về xâm phạm đáng kể | Ghi nhận, phân tích theo quy trình và đóng khi đủ căn cứ |

Các mức trên chỉ là ví dụ. Tổ chức cần xác định ngưỡng đo lường, thời gian phản hồi, người phê duyệt và điều kiện nâng cấp. Một sự cố có thể được nâng mức khi xuất hiện bằng chứng mới. Không nên chỉ dùng một điểm số tổng hợp nếu điểm số che khuất tác động nghiêm trọng ở một chiều, chẳng hạn dữ liệu nhạy cảm hoặc nghĩa vụ pháp lý.

## 6. Vai trò và trách nhiệm trong ứng phó sự cố

Chính sách cần phân định ai chỉ huy, ai thực hiện, ai tư vấn và ai có quyền phê duyệt. Tên chức danh thay đổi theo tổ chức, nhưng các chức năng sau thường cần được xác định.

| Vai trò | Trách nhiệm trong ứng phó |
|---|---|
| Hội đồng hoặc ủy ban được giao | Giám sát sự cố trọng yếu ở cấp quản trị, xem xét quyết định vượt thẩm quyền và yêu cầu giải trình |
| Ban điều hành | Bảo đảm nguồn lực, quyết định ưu tiên kinh doanh, phê duyệt hành động thuộc thẩm quyền và điều phối các đơn vị |
| Incident commander / người chỉ huy sự cố | Điều phối phản ứng, thiết lập mục tiêu, phân công nhóm, quản lý tình hình và nâng cấp quyết định |
| Nhóm an ninh thông tin / CSIRT | Phân tích kỹ thuật, điều tra, phát hiện phạm vi, đề xuất và triển khai biện pháp ứng phó được phê duyệt |
| Chủ sở hữu hệ thống hoặc dịch vụ | Đánh giá tác động nghiệp vụ, cung cấp thông tin hệ thống và phối hợp cô lập, khôi phục |
| Chủ sở hữu dữ liệu | Xác định loại dữ liệu, mức nhạy cảm, tác động và yêu cầu bảo vệ |
| Chủ sở hữu rủi ro | Đánh giá rủi ro còn lại, đề xuất phương án và đưa quyết định trong hạn mức được ủy quyền |
| Pháp chế và tuân thủ | Tư vấn nghĩa vụ pháp lý, hợp đồng, lưu giữ hồ sơ và yêu cầu thông báo |
| Quyền riêng tư / bảo vệ dữ liệu | Đánh giá tác động đến dữ liệu cá nhân và phối hợp nghĩa vụ liên quan |
| Truyền thông và quan hệ khách hàng | Chuẩn bị thông điệp được phê duyệt, quản lý kênh và phản hồi bên liên quan |
| Nhân sự | Hỗ trợ vấn đề liên quan đến nhân viên, tài khoản, hành vi và truyền thông nội bộ |
| Nhà cung cấp | Báo cáo, bảo toàn thông tin và phối hợp xử lý theo hợp đồng |
| Kiểm toán nội bộ | Đánh giá độc lập sau sự cố theo phạm vi và điều lệ kiểm toán |

Người chỉ huy sự cố cần có quyền điều phối rõ ràng. Tuy nhiên, quyền chỉ huy không tự động bao gồm quyền chấp nhận rủi ro nghiệp vụ, công bố thông tin ra bên ngoài hoặc đưa ra cam kết pháp lý. Các quyết định đó cần thuộc đúng vai trò được ủy quyền.

Tổ chức cần có người thay thế khi người giữ vai trò chính không sẵn sàng. Danh sách liên hệ, kênh kích hoạt và quyền truy cập khẩn cấp cần được kiểm tra định kỳ để tránh phụ thuộc vào một cá nhân.

## 7. Các giai đoạn của quy trình ứng phó

Chính sách thường yêu cầu tổ chức duy trì một vòng đời ứng phó thống nhất. Các giai đoạn có thể diễn ra lặp lại hoặc song song tùy tình huống.

### 7.1. Chuẩn bị

Chuẩn bị trước sự cố bao gồm:

- Chỉ định nhóm ứng phó, người chỉ huy và người thay thế.
- Xây dựng kế hoạch, quy trình và playbook cho các tình huống ưu tiên.
- Duy trì danh mục hệ thống, tài sản, chủ sở hữu và mức độ quan trọng.
- Thiết lập kênh báo cáo, kênh liên lạc khẩn cấp và phương án dự phòng khi hệ thống liên lạc chính bị ảnh hưởng.
- Chuẩn bị công cụ điều tra, lưu trữ bằng chứng, sao lưu và khôi phục.
- Thống nhất đầu mối với nhà cung cấp, đối tác và đơn vị hỗ trợ bên ngoài.
- Đào tạo, diễn tập và kiểm tra khả năng huy động nguồn lực.
- Xác định yêu cầu pháp lý, hợp đồng và quy tắc lưu giữ hồ sơ có liên quan.

### 7.2. Phát hiện và báo cáo

Sự cố có thể được phát hiện qua hệ thống giám sát, cảnh báo của nhà cung cấp, báo cáo của nhân viên, khách hàng, đối tác hoặc cơ quan bên ngoài.

Người phát hiện cần báo cáo tối thiểu:

- Thời điểm phát hiện và người báo cáo.
- Hệ thống, tài khoản, dữ liệu hoặc địa điểm liên quan.
- Dấu hiệu quan sát được và nguồn phát hiện.
- Tác động đã biết hoặc nghi ngờ.
- Hành động ban đầu đã thực hiện.
- Cách liên hệ lại với người báo cáo.

Chính sách cần nêu kênh báo cáo thông thường và khẩn cấp, bao gồm phương án thay thế nếu email hoặc nền tảng cộng tác bị gián đoạn. Người báo cáo không cần tự điều tra hoặc tự xóa dấu vết trước khi thông báo.

### 7.3. Tiếp nhận, xác minh và phân loại

Nhóm tiếp nhận tạo hồ sơ sự cố, kiểm tra thông tin ban đầu và quyết định có cần kích hoạt quy trình ứng phó hay không. Việc phân loại cần ghi rõ căn cứ, mức độ nghiêm trọng, phạm vi sơ bộ, mức độ tin cậy và người phê duyệt.

Khi thông tin chưa đủ, hồ sơ nên ghi trạng thái chưa xác định và kế hoạch thu thập thêm dữ liệu. Mức độ nghiêm trọng cần được đánh giá lại khi phạm vi hoặc tác động thay đổi.

### 7.4. Cô lập và ngăn chặn

Mục tiêu là hạn chế sự cố lan rộng và giảm thiệt hại. Biện pháp có thể gồm cô lập thiết bị hoặc phân đoạn mạng, thu hồi phiên đăng nhập, vô hiệu hóa thông tin xác thực bị lộ, chặn chỉ dấu tấn công hoặc tạm dừng một chức năng.

Việc ngăn chặn phải cân nhắc tác động đến hoạt động và bằng chứng. Hành động khẩn cấp cần tuân theo quyền đã được phê duyệt, được ghi nhận và được phối hợp với chủ sở hữu hệ thống. Không nên tự ý tắt nguồn hoặc xóa dữ liệu nếu hành động đó có thể phá hủy bằng chứng hoặc làm mất khả năng điều tra, trừ khi cần thiết để bảo vệ con người hoặc ngăn thiệt hại nghiêm trọng và đã được quyết định theo cơ chế khẩn cấp.

### 7.5. Loại bỏ nguyên nhân và điểm xâm nhập

Sau khi kiểm soát phạm vi, nhóm kỹ thuật xác định và xử lý nguyên nhân, chẳng hạn mã độc, tài khoản bị chiếm, cấu hình sai, lỗ hổng hoặc quyền truy cập không phù hợp. Cần kiểm tra các hệ thống liên quan để xác định liệu tác nhân hoặc điểm yếu còn tồn tại ở nơi khác.

Chỉ đóng một cảnh báo hoặc xóa một tệp đáng ngờ không đủ để kết luận sự cố đã được loại bỏ. Cần có căn cứ cho thấy đường xâm nhập, quyền truy cập trái phép và điều kiện gây sự cố đã được xử lý phù hợp.

### 7.6. Khôi phục và xác nhận an toàn

Khôi phục cần theo thứ tự ưu tiên nghiệp vụ và kế hoạch liên tục. Trước khi đưa hệ thống trở lại hoạt động đầy đủ, cần xác nhận:

- Nguyên nhân và phạm vi sự cố đã được xử lý ở mức phù hợp.
- Hệ thống được khôi phục từ nguồn đáng tin cậy.
- Tài khoản, khóa, cấu hình và quyền truy cập đã được kiểm tra.
- Biện pháp giám sát tăng cường được thiết lập khi cần.
- Chủ sở hữu dịch vụ xác nhận tiêu chí vận hành và chất lượng dữ liệu.
- Rủi ro còn lại được đánh giá và chấp nhận bởi đúng cấp có thẩm quyền.

Khôi phục dịch vụ không đồng nghĩa mọi rủi ro đã biến mất. Nếu còn điểm yếu hoặc biện pháp tạm thời, cần ghi rõ chủ sở hữu, thời hạn và điều kiện khắc phục.

### 7.7. Kết thúc và rút kinh nghiệm

Khi hoạt động ứng phó khẩn cấp kết thúc, hồ sơ cần được hoàn thiện và chuyển sang theo dõi hành động sau sự cố. Buổi rà soát nên xem xét:

- Điều gì đã xảy ra và trình tự thời gian.
- Tài sản, dữ liệu, hệ thống và bên liên quan bị ảnh hưởng.
- Nguyên nhân trực tiếp và nguyên nhân gốc.
- Kiểm soát nào đã hoạt động, thất bại hoặc không tồn tại.
- Quyết định nào hiệu quả, quyết định nào bị chậm hoặc thiếu thông tin.
- Việc thông báo và phối hợp có đáp ứng yêu cầu không.
- Những cải tiến cần thực hiện, người chịu trách nhiệm và thời hạn.
- Rủi ro còn lại và quyết định chấp nhận hoặc xử lý tiếp theo.

Rút kinh nghiệm cần hướng đến cải thiện hệ thống và quy trình. Nếu chỉ tìm cá nhân để quy lỗi, tổ chức có thể bỏ qua nguyên nhân về thiết kế, nguồn lực, đào tạo hoặc cơ chế quản trị.

Luồng ứng phó tổng quát:

~~~mermaid
flowchart TD
    A["Chuẩn bị"] --> B["Phát hiện và báo cáo"]
    B --> C["Tiếp nhận, xác minh và phân loại"]
    C --> D["Cô lập và ngăn chặn"]
    D --> E["Loại bỏ nguyên nhân"]
    E --> F["Khôi phục và xác nhận an toàn"]
    F --> G["Kết thúc và rút kinh nghiệm"]
    G --> H["Cập nhật rủi ro, chính sách và kiểm soát"]
    H --> A
    C -->|Thông tin mới hoặc mức độ tăng| D
    F -->|Chưa đạt tiêu chí an toàn| D
~~~

## 8. Thông báo và phối hợp trong sự cố

Chính sách cần phân biệt các luồng thông báo:

- **Thông báo nội bộ:** đến người chỉ huy, ban điều hành, chủ sở hữu rủi ro, hệ thống, dữ liệu và các đơn vị bị ảnh hưởng.
- **Thông báo cho khách hàng và đối tác:** do vai trò được ủy quyền thực hiện theo hợp đồng và kế hoạch truyền thông.
- **Thông báo cho cơ quan có thẩm quyền:** do pháp chế, tuân thủ hoặc chức năng được chỉ định đánh giá và thực hiện theo yêu cầu áp dụng.
- **Thông báo công khai:** chỉ người phát ngôn hoặc cấp được ủy quyền mới được công bố thông tin chính thức.

Thời hạn thông báo phải được xác định theo pháp luật, quy định ngành, hợp đồng và loại dữ liệu liên quan. Không nên dùng một thời hạn nội bộ chung để thay thế việc đánh giá từng nghĩa vụ. Pháp chế và chức năng bảo vệ dữ liệu cần tham gia sớm khi có khả năng phát sinh nghĩa vụ thông báo.

Thông điệp cần chính xác, nhất quán và cập nhật theo bằng chứng. Khi chưa xác định đầy đủ nguyên nhân hoặc phạm vi, tổ chức nên nêu rõ điều đã biết, điều đang điều tra và thời điểm dự kiến cập nhật tiếp theo. Tránh suy đoán, đổ lỗi hoặc công bố chi tiết kỹ thuật có thể làm tăng rủi ro.

## 9. Bảo toàn bằng chứng và quản lý hồ sơ sự cố

Bằng chứng có thể bao gồm nhật ký hệ thống, bản sao dữ liệu, ảnh chụp trạng thái, cảnh báo, email, thông tin xác thực liên quan, hồ sơ thay đổi, ghi nhận phỏng vấn và kết quả phân tích.

Chính sách cần yêu cầu:

- Ghi nhận nguồn bằng chứng, người thu thập, thời điểm và phương pháp thu thập.
- Duy trì bản gốc hoặc bản sao có kiểm soát, hạn chế thao tác làm thay đổi dữ liệu.
- Ghi lại việc chuyển giao, truy cập, phân tích và lưu trữ bằng chứng.
- Bảo vệ tính toàn vẹn, tính bí mật và khả năng truy xuất.
- Đồng bộ thời gian hệ thống hoặc ghi rõ sai lệch thời gian có thể ảnh hưởng điều tra.
- Giới hạn truy cập hồ sơ theo vai trò và nhu cầu công việc.
- Lưu giữ theo chính sách và nghĩa vụ pháp lý, hợp đồng hoặc yêu cầu điều tra.
- Áp dụng biện pháp bảo toàn đặc biệt khi có yêu cầu pháp lý hoặc tranh chấp.

Với bằng chứng số, tổ chức có thể sử dụng mã băm, bản sao chỉ đọc và nhật ký chuỗi bàn giao (*chain of custody*) để hỗ trợ chứng minh tính toàn vẹn. Cách thu thập cần phù hợp với loại thiết bị, hệ thống và yêu cầu điều tra. Nếu sự cố có thể dẫn đến tố tụng hoặc điều tra chính thức, cần phối hợp với chuyên gia và pháp chế trước khi thực hiện thao tác có thể làm thay đổi bằng chứng.

Một hồ sơ sự cố nên có mã định danh, thời gian phát hiện, người báo cáo, phân loại, tài sản liên quan, dòng thời gian, quyết định, hành động, bằng chứng, thông báo, tác động, trạng thái khôi phục và hành động sau sự cố.

## 10. Ngoại lệ, quyền khẩn cấp và quyết định chấp nhận rủi ro

Sự cố có thể đòi hỏi hành động ngoài quy trình thông thường. Chính sách cần quy định:

- Ai có quyền kích hoạt quyền khẩn cấp và trong điều kiện nào.
- Ai được phép cô lập hệ thống, thu hồi quyền hoặc tạm dừng dịch vụ.
- Cách ghi nhận lý do, phạm vi, thời điểm và người phê duyệt.
- Khi nào cần thông báo hoặc xin phê duyệt bổ sung.
- Thời hạn hiệu lực và cách rà soát biện pháp khẩn cấp.
- Cách đánh giá rủi ro phát sinh do biện pháp ứng phó.

Quyết định chấp nhận rủi ro còn lại phải tuân theo khẩu vị và ma trận ủy quyền. Người chỉ huy sự cố có thể quyết định hành động kỹ thuật trong phạm vi được giao, nhưng không mặc nhiên có quyền chấp nhận tác động kinh doanh dài hạn hoặc miễn trừ nghĩa vụ pháp lý.

Nếu cần ngoại lệ, hồ sơ phải nêu lý do, rủi ro, biện pháp bù đắp, người phê duyệt, thời hạn và điều kiện chấm dứt. Ngoại lệ khẩn cấp cần được hậu kiểm trong thời hạn tổ chức quy định.

## 11. Chính sách cần quy định những nội dung nào?

Một chính sách ứng phó sự cố có thể được cấu trúc thành các phần sau:

| Thành phần | Nội dung cần quy định |
|---|---|
| Mục đích và cam kết | Mục tiêu giảm tác động, bảo vệ tài sản và duy trì hoạt động |
| Phạm vi | Đối tượng, hệ thống, dữ liệu, địa điểm và nhà cung cấp |
| Thuật ngữ và phân loại | Định nghĩa sự kiện, cảnh báo, sự cố, vi phạm dữ liệu và mức độ nghiêm trọng |
| Nguyên tắc | Báo cáo kịp thời, phản ứng tương xứng, bảo toàn bằng chứng và khôi phục an toàn |
| Vai trò và quyền hạn | Người báo cáo, người chỉ huy, nhóm ứng phó, chủ sở hữu và cấp phê duyệt |
| Quy trình cấp cao | Chuẩn bị, phát hiện, đánh giá, ngăn chặn, loại bỏ, khôi phục và rút kinh nghiệm |
| Thông báo và phối hợp | Tuyến báo cáo, đầu mối bên ngoài, người phát ngôn và yêu cầu thời hạn |
| Bằng chứng và hồ sơ | Thu thập, bảo quản, truy cập, lưu giữ và bàn giao |
| Ngoại lệ và quyền khẩn cấp | Điều kiện kích hoạt, giới hạn, hậu kiểm và chấp nhận rủi ro |
| Đào tạo và diễn tập | Yêu cầu năng lực, tần suất và đánh giá kết quả |
| Giám sát và báo cáo | Chỉ số, ngưỡng, tần suất và người nhận báo cáo |
| Rà soát chính sách | Chủ sở hữu, cấp phê duyệt, chu kỳ và sự kiện kích hoạt cập nhật |

Chính sách cần ngắn gọn đủ để cấp quản trị phê duyệt và người dùng hiểu nghĩa vụ. Hướng dẫn kỹ thuật chi tiết nên nằm trong kế hoạch và playbook để có thể cập nhật khi công nghệ hoặc mối đe dọa thay đổi mà không phải sửa chính sách cấp cao cho mọi thao tác.

## 12. Quản trị, phê duyệt và rà soát chính sách

Chính sách cần có chủ sở hữu, người soạn thảo, bên tham vấn và cấp phê duyệt rõ ràng. Cơ chế điển hình gồm:

1. Bộ phận an ninh thông tin hoặc quản trị rủi ro soạn thảo dựa trên mục tiêu và yêu cầu áp dụng.
2. Chủ sở hữu nghiệp vụ, hệ thống và dữ liệu xác nhận phạm vi và tác động vận hành.
3. Pháp chế, tuân thủ và chức năng bảo vệ dữ liệu xem xét nghĩa vụ liên quan.
4. Ban điều hành hoặc ủy ban xem xét, kiến nghị theo cơ chế quản trị.
5. Cấp có thẩm quyền phê duyệt và xác định ngày hiệu lực.
6. Chủ sở hữu chính sách truyền thông, đào tạo và theo dõi việc thực hiện.
7. Định kỳ đánh giá hiệu lực và trình phê duyệt khi có thay đổi trọng yếu.

Chính sách cần được rà soát theo chu kỳ đã quy định và khi xảy ra sự cố nghiêm trọng, thay đổi pháp lý, thay đổi dịch vụ trọng yếu, thay đổi nhà cung cấp hoặc phát hiện kiểm toán cho thấy yêu cầu hiện tại không còn phù hợp.

Mỗi phiên bản cần có mã hoặc số phiên bản, ngày hiệu lực, người phê duyệt, lịch sử thay đổi, chủ sở hữu và ngày rà soát tiếp theo. Phiên bản hết hiệu lực cần được nhận diện để tránh sử dụng nhầm.

## 13. Đào tạo và diễn tập

Chính sách chỉ hữu ích khi người liên quan biết cách thực hiện nghĩa vụ. Tổ chức cần đào tạo theo vai trò:

- Nhân viên biết dấu hiệu cần báo cáo, kênh báo cáo và thông tin cần cung cấp.
- Nhóm hỗ trợ biết cách ghi nhận, phân loại ban đầu và chuyển cấp.
- Nhóm kỹ thuật biết quy trình bảo toàn bằng chứng, cô lập và khôi phục.
- Người chỉ huy biết cách điều phối, đặt ưu tiên và nâng cấp quyết định.
- Lãnh đạo biết trách nhiệm phê duyệt, thông báo và giám sát.
- Pháp chế, truyền thông và quyền riêng tư biết cách phối hợp khi có nghĩa vụ bên ngoài.

Diễn tập có thể gồm thảo luận tình huống (*tabletop exercise*), kiểm tra quy trình liên lạc, mô phỏng sự cố kỹ thuật hoặc diễn tập khôi phục. Sau mỗi lần diễn tập, cần ghi nhận mục tiêu, người tham gia, thời gian, quyết định, điểm nghẽn và hành động cải tiến.

Không nên chỉ đếm số buổi đào tạo. Cần đánh giá liệu người tham gia có nhận diện đúng tình huống, báo cáo đúng kênh, hiểu quyền hạn và thực hiện được vai trò hay không.

## 14. Đo lường hiệu quả ứng phó sự cố

Các chỉ số cần phản ánh tốc độ, chất lượng, tác động và khả năng học hỏi. Ví dụ:

| Nhóm | Chỉ số tham khảo | Cách diễn giải |
|---|---|---|
| Phát hiện | Thời gian trung bình từ khi sự cố bắt đầu đến khi được phát hiện (MTTD) | Đánh giá khả năng giám sát và nhận biết |
| Phản hồi | Thời gian từ khi tiếp nhận đến khi có người chịu trách nhiệm hoặc bắt đầu hành động (MTTA) | Đánh giá khả năng huy động và phân công |
| Ngăn chặn | Thời gian từ xác nhận sự cố đến khi phạm vi lan rộng được kiểm soát | Đánh giá hiệu quả containment |
| Khôi phục | Thời gian đưa dịch vụ về mức hoạt động đã xác định | Đánh giá khả năng phục hồi |
| Tác động | Số dịch vụ, hồ sơ dữ liệu hoặc khách hàng bị ảnh hưởng | Theo dõi hậu quả thực tế |
| Chất lượng hồ sơ | Tỷ lệ hồ sơ có đủ dòng thời gian, quyết định và bằng chứng | Đánh giá khả năng truy xuất và kiểm toán |
| Học hỏi | Tỷ lệ hành động sau sự cố hoàn thành đúng hạn; số sự cố lặp lại cùng nguyên nhân | Đánh giá cải tiến và khắc phục nguyên nhân gốc |
| Diễn tập | Tỷ lệ mục tiêu diễn tập đạt; số điểm nghẽn chưa được khắc phục | Đánh giá mức sẵn sàng |

MTTD, MTTA và thời gian khôi phục cần có định nghĩa thống nhất về thời điểm bắt đầu, kết thúc và cách xử lý sự cố kéo dài hoặc phát hiện muộn. Chỉ số trung bình có thể che khuất một số sự cố nghiêm trọng, vì vậy nên xem thêm phân vị, mức độ nghiêm trọng và xu hướng.

Không nên đặt mục tiêu thời gian khiến nhóm ứng phó bỏ qua xác minh, bảo toàn bằng chứng hoặc đánh giá tác động. Chỉ số cần được đọc cùng chất lượng xử lý và mức rủi ro còn lại.

## 15. Ví dụ: ứng phó sự cố mã độc tống tiền và nghi ngờ lộ dữ liệu

Một doanh nghiệp nhận cảnh báo nhiều máy chủ tệp bị mã hóa bất thường. Một số người dùng không truy cập được dữ liệu và nhóm giám sát phát hiện lưu lượng truyền dữ liệu ra ngoài trước thời điểm mã hóa. Hệ thống có thể chứa thông tin khách hàng và hồ sơ nghiệp vụ.

Theo chính sách, nhóm tiếp nhận mở hồ sơ sự cố và báo người chỉ huy. Người chỉ huy đánh giá mức độ ban đầu là nghiêm trọng vì có khả năng ảnh hưởng đến dữ liệu nhạy cảm và hoạt động trọng yếu. Ban điều hành, chủ sở hữu hệ thống, chủ sở hữu dữ liệu, pháp chế, quyền riêng tư và truyền thông được huy động theo tuyến đã quy định.

Các công việc chính gồm:

1. **Xác minh và xác định phạm vi:** nhóm ứng phó kiểm tra cảnh báo, máy chủ, tài khoản và dấu hiệu truyền dữ liệu; ghi rõ điều đã xác minh và giả thuyết.
2. **Ngăn chặn:** cô lập hệ thống bị ảnh hưởng theo quyền đã phê duyệt, bảo vệ hệ thống sao lưu và xem xét thu hồi thông tin xác thực có nguy cơ bị lộ.
3. **Bảo toàn bằng chứng:** lưu nhật ký, bản sao phục vụ điều tra, dòng thời gian, nguồn cảnh báo và hồ sơ các hành động đã thực hiện.
4. **Đánh giá tác động:** chủ sở hữu dữ liệu xác định loại dữ liệu; chủ sở hữu dịch vụ đánh giá gián đoạn; pháp chế và quyền riêng tư xem xét nghĩa vụ thông báo.
5. **Loại bỏ nguyên nhân:** nhóm kỹ thuật xác định đường xâm nhập, xử lý mã độc, lỗ hổng hoặc tài khoản bị chiếm và kiểm tra hệ thống liên quan.
6. **Khôi phục:** phục hồi từ bản sao lưu đáng tin cậy sau khi kiểm tra môi trường, quyền truy cập và biện pháp giám sát.
7. **Truyền thông:** người phát ngôn được ủy quyền cung cấp thông tin đã xác minh cho bên liên quan theo yêu cầu và thời hạn áp dụng.
8. **Rút kinh nghiệm:** phân tích nguyên nhân, điểm yếu trong sao lưu, phân đoạn mạng, quản lý danh tính, giám sát và quy trình nâng cấp.

Nếu có rủi ro còn lại vượt khẩu vị, chủ sở hữu rủi ro phải trình cấp có thẩm quyền quyết định. Việc khôi phục máy chủ thành công chưa đủ để đóng sự cố nếu phạm vi dữ liệu bị truy cập trái phép vẫn chưa được xác định hoặc nghĩa vụ thông báo chưa được xử lý.

Hồ sơ cuối cùng cần cho thấy dòng thời gian, quyết định, người phê duyệt, bằng chứng, tác động, trạng thái khôi phục và các hành động khắc phục. Các hành động phải có chủ sở hữu và thời hạn để được theo dõi đến khi hoàn tất.

## 16. Những lỗi thường gặp khi xây dựng chính sách

- **Chỉ mô tả công cụ kỹ thuật:** chính sách không quy định ai có quyền quyết định, ai báo cáo và ai chịu trách nhiệm.
- **Không có định nghĩa và tiêu chí phân loại:** các nhóm đánh giá cùng một sự kiện theo cách khác nhau.
- **Chờ xác minh đầy đủ mới cho phép báo cáo:** làm chậm phát hiện và tăng tác động.
- **Không chỉ định người chỉ huy và người thay thế:** phản ứng bị đình trệ khi người phụ trách không sẵn sàng.
- **Không có quyền khẩn cấp rõ ràng:** nhóm ứng phó không biết có thể cô lập hoặc tạm dừng hoạt động đến mức nào.
- **Bỏ qua nhà cung cấp:** sự cố tại bên thứ ba không được thông báo hoặc phối hợp đúng lúc.
- **Không xem xét nghĩa vụ thông báo:** có thể bỏ lỡ yêu cầu pháp lý hoặc hợp đồng.
- **Không bảo toàn bằng chứng:** thao tác vội vàng làm mất dữ liệu cần cho điều tra hoặc kiểm toán.
- **Khôi phục quá sớm:** hệ thống trở lại hoạt động khi nguyên nhân hoặc quyền truy cập trái phép chưa được xử lý.
- **Không theo dõi hành động sau sự cố:** bài học được ghi nhận nhưng không chuyển thành cải tiến có chủ sở hữu.
- **Đánh giá hiệu quả chỉ bằng thời gian:** bỏ qua chất lượng điều tra, tác động và mức rủi ro còn lại.
- **Chính sách không được rà soát:** nội dung không còn phù hợp với hệ thống, nhà cung cấp hoặc yêu cầu hiện hành.

## 17. Tự kiểm tra chính sách ứng phó sự cố

Khi xây dựng hoặc rà soát chính sách, hãy kiểm tra:

1. Mục đích, phạm vi, đối tượng và tài sản áp dụng đã rõ chưa?
2. Sự kiện, cảnh báo, sự cố và vi phạm dữ liệu có định nghĩa và tiêu chí phân loại không?
3. Có kênh báo cáo thông thường và khẩn cấp, kể cả khi hệ thống liên lạc chính bị gián đoạn không?
4. Người chỉ huy, nhóm ứng phó, người thay thế và cấp phê duyệt đã được chỉ định chưa?
5. Quyền cô lập, tạm dừng dịch vụ, thu hồi quyền và kích hoạt kế hoạch liên tục có giới hạn rõ không?
6. Quy trình có bao gồm phát hiện, đánh giá, ngăn chặn, loại bỏ, khôi phục và rút kinh nghiệm không?
7. Nghĩa vụ thông báo cho khách hàng, đối tác và cơ quan có thẩm quyền có được đánh giá đúng hạn không?
8. Bằng chứng có nguồn gốc, dòng thời gian, người quản lý và kiểm soát truy cập không?
9. Rủi ro còn lại và ngoại lệ có người phê duyệt, thời hạn và điều kiện rà soát không?
10. Có kế hoạch đào tạo, diễn tập, đo lường và cập nhật chính sách không?

Chính sách ứng phó sự cố hiệu quả giúp tổ chức hành động có phối hợp khi thông tin chưa đầy đủ và áp lực thời gian cao. Khi phạm vi, quyền hạn, quy trình, thông báo và bằng chứng được xác định trước, tổ chức có thể giảm tác động, khôi phục an toàn và chuyển bài học từ sự cố thành cải tiến quản trị rủi ro.
