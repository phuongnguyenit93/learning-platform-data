# Đánh giá ngoại lệ

Trong vận hành kiểm soát, tổ chức thường đặt ra các yêu cầu về tần suất rà soát, phân quyền, phê duyệt, ghi nhật ký, sao lưu, cấu hình và bằng chứng. Tuy nhiên, có lúc một kiểm soát không thể thực hiện đúng thiết kế: hệ thống cũ chưa hỗ trợ tính năng bắt buộc, một hoạt động khẩn cấp cần quy trình tạm thời, nhà cung cấp chưa hoàn thành cam kết hoặc một thay đổi kỹ thuật làm phát sinh khoảng trống trong thời gian chuyển tiếp. Khi đó, tổ chức cần đánh giá ngoại lệ một cách có hệ thống để hiểu điều gì đang lệch, rủi ro nào phát sinh, biện pháp nào có thể bù đắp và ai có quyền cho phép tiếp tục.

**Đánh giá ngoại lệ (exception assessment)** là quá trình xác minh một trường hợp không đáp ứng yêu cầu kiểm soát, xác định nguyên nhân và phạm vi, phân tích tác động và rủi ro, xem xét biện pháp bù đắp, rồi đưa ra quyết định xử lý theo thẩm quyền. Quá trình này cũng xác định điều kiện duy trì, thời hạn, cơ chế giám sát và tiêu chí đóng hoặc thu hồi ngoại lệ.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Đánh giá ngoại lệ kết nối các yêu cầu kiểm soát với quyết định quản trị rủi ro trong vận hành hằng ngày. Kết quả tốt giúp tổ chức xử lý sai lệch minh bạch, tránh chấp thuận ngầm, duy trì trách nhiệm và bảo đảm mọi ngoại lệ đều có căn cứ, giới hạn cùng lộ trình kết thúc.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và phạm vi của việc đánh giá ngoại lệ trong vận hành kiểm soát.
- Phân biệt ngoại lệ được yêu cầu trước với sai lệch hoặc thất bại kiểm soát đã xảy ra.
- Xác minh yêu cầu gốc, nguyên nhân, phạm vi, thời gian và bằng chứng của trường hợp ngoại lệ.
- Đánh giá mức độ ảnh hưởng đến mục tiêu kiểm soát, tài sản, quy trình và nghĩa vụ liên quan.
- Phân tích khả năng xảy ra, tác động, kiểm soát hiện có và rủi ro còn lại.
- Đánh giá tính phù hợp và hiệu lực của biện pháp bù đắp.
- Xác định tuyến phê duyệt, điều kiện, thời hạn, người chịu trách nhiệm và cơ chế giám sát.
- Theo dõi ngoại lệ đến khi được khắc phục, đóng, gia hạn hợp lệ hoặc thu hồi.
- Lưu bằng chứng và sử dụng dữ liệu ngoại lệ để cải thiện hoạt động kiểm soát.

## 1. Ngoại lệ trong vận hành kiểm soát là gì?

Một **ngoại lệ kiểm soát (control exception)** là trường hợp một yêu cầu kiểm soát, quy trình, tiêu chuẩn hoặc tiêu chí vận hành không được đáp ứng theo cách đã quy định, hoặc cần được cho phép áp dụng khác đi trong một phạm vi xác định. Ngoại lệ có thể được đề xuất trước khi sai lệch xảy ra hoặc được phát hiện sau khi kiểm soát không thực hiện đúng.

Ví dụ:

- Chính sách yêu cầu rà soát quyền truy cập hằng tháng nhưng một hệ thống chuyên dụng chỉ cho phép trích xuất báo cáo theo quý.
- Một ứng dụng chưa hỗ trợ MFA, trong khi tiêu chuẩn yêu cầu MFA đối với nhóm truy cập từ xa.
- Một thay đổi khẩn cấp được triển khai trước khi hoàn tất bước phê duyệt thông thường.
- Một bản sao lưu theo lịch không hoàn thành do lỗi nhà cung cấp lưu trữ.
- Một tài khoản dịch vụ không thể dùng cơ chế xác thực chuẩn vì giới hạn kỹ thuật của thiết bị.
- Một nhà cung cấp chưa cung cấp bằng chứng kiểm soát đúng thời hạn theo thỏa thuận.

Các ví dụ này không có cùng bản chất. Có trường hợp cần xin phép lệch yêu cầu trong thời gian xác định; có trường hợp là sự cố hoặc phát hiện kiểm soát không hiệu quả cần khắc phục. Đánh giá ngoại lệ phải xác định đúng loại trước khi chọn quy trình xử lý.

### Ngoại lệ không tự động là vi phạm

Một ngoại lệ được đề xuất và phê duyệt hợp lệ có thể là một quyết định quản trị có kiểm soát. Ngược lại, một sai lệch không được báo cáo hoặc không có phê duyệt có thể là vi phạm quy trình. Cần phân biệt trạng thái và bằng chứng, không gộp tất cả vào một nhãn “đã có ngoại lệ”.

### Ngoại lệ không làm mất mục tiêu kiểm soát

Nếu kiểm soát chuẩn không thể áp dụng, tổ chức vẫn cần xem xét mục tiêu mà kiểm soát đó bảo vệ. Ví dụ, nếu chưa thể thực hiện MFA theo cách chuẩn, mục tiêu giảm nguy cơ chiếm quyền tài khoản vẫn phải được giải quyết bằng biện pháp phù hợp. Việc đánh giá cần tập trung vào rủi ro và mục tiêu kiểm soát, không chỉ vào việc có điền biểu mẫu hay không.

## 2. Phân biệt các trường hợp thường bị gọi chung là ngoại lệ

Trong thực tế, các đơn vị có thể dùng từ “ngoại lệ” cho nhiều tình huống khác nhau. Việc phân biệt giúp chọn đúng quy trình và tránh phê duyệt hồi tố cho một sai lệch đã xảy ra.

| Trường hợp | Đặc điểm | Cách xử lý ban đầu |
|---|---|---|
| Yêu cầu ngoại lệ trước | Đơn vị biết trước chưa thể đáp ứng một yêu cầu và xin phép áp dụng khác đi | Đánh giá trước, phê duyệt theo thẩm quyền và đặt điều kiện |
| Sai lệch đã xảy ra | Kiểm soát không được thực hiện đúng như thiết kế | Ghi nhận phát hiện, đánh giá tác động, xử lý sự cố hoặc issue và xem xét nhu cầu ngoại lệ cho giai đoạn tiếp theo |
| Thất bại kiểm soát | Kiểm soát đã thực hiện nhưng không ngăn hoặc phát hiện được sự kiện như kỳ vọng | Đánh giá hiệu lực, nguyên nhân, tác động và hành động khắc phục |
| Thiếu bằng chứng | Không chứng minh được kiểm soát đã thực hiện dù có thể đã được thực hiện | Xác minh nguồn khác, đánh giá khả năng kiểm toán và khắc phục việc lưu bằng chứng |
| Thay đổi kiểm soát được phê duyệt | Thiết kế hoặc tần suất kiểm soát được thay đổi qua quy trình quản lý | Đánh giá thay đổi, phê duyệt thiết kế mới và cập nhật tài liệu kiểm soát |
| Chấp nhận rủi ro | Người có thẩm quyền quyết định giữ lại rủi ro còn lại | Ghi nhận kịch bản, mức rủi ro, phạm vi, thời hạn và người phê duyệt |

### Ngoại lệ được yêu cầu trước và sai lệch đã xảy ra

Nếu một đơn vị biết rằng kiểm soát sẽ không thể thực hiện vào tuần tới, đơn vị có thể gửi yêu cầu ngoại lệ trước khi đến hạn. Nếu kiểm soát đã bị bỏ qua mà không có phê duyệt, tổ chức cần ghi nhận sự kiện và đánh giá ảnh hưởng đã xảy ra. Không nên thay đổi ngày hoặc tạo quyết định có hiệu lực hồi tố để biến sai lệch thành ngoại lệ được phép.

### Thiếu bằng chứng không đồng nghĩa chắc chắn kiểm soát thất bại

Không tìm thấy biên bản không chứng minh chắc chắn kiểm soát chưa được thực hiện. Tuy nhiên, thiếu bằng chứng vẫn là một vấn đề về khả năng chứng minh và giám sát. Người đánh giá cần kiểm tra nhật ký hệ thống, ticket, phê duyệt hoặc nguồn dữ liệu khác, đồng thời ghi rõ kết luận dựa trên bằng chứng nào.

## 3. Vì sao cần đánh giá ngoại lệ?

### Bảo đảm quyết định dựa trên rủi ro

Một yêu cầu ngoại lệ có thể ảnh hưởng đến dữ liệu, hệ thống, khách hàng, dịch vụ hoặc nghĩa vụ. Đánh giá giúp hiểu hậu quả nếu tiếp tục hoạt động và xác định mức rủi ro có nằm trong giới hạn được chấp nhận hay không.

### Duy trì tính nhất quán của kiểm soát

Nếu mỗi đơn vị tự quyết định bỏ qua yêu cầu, cùng một rủi ro có thể được xử lý rất khác nhau. Quy trình đánh giá tạo tiêu chí chung về hồ sơ, bằng chứng, phê duyệt, thời hạn và giám sát.

### Xác định trách nhiệm

Đánh giá ngoại lệ làm rõ người yêu cầu, risk owner, action owner, control owner và người phê duyệt. Nhờ đó, trách nhiệm không bị đẩy hoàn toàn cho nhóm kỹ thuật hoặc nhóm an toàn thông tin.

### Bảo vệ hoạt động trong thời gian chuyển tiếp

Một số hệ thống không thể thay thế ngay mà vẫn cần duy trì dịch vụ. Đánh giá giúp xác định giới hạn hoạt động, kiểm soát bù đắp và điều kiện dừng trong thời gian chuyển tiếp.

### Phát hiện vấn đề mang tính hệ thống

Nhiều ngoại lệ lặp lại có thể chỉ ra tiêu chuẩn không phù hợp với kiến trúc, thiếu năng lực vận hành, hệ thống lỗi thời hoặc nhà cung cấp không đáp ứng. Dữ liệu ngoại lệ giúp lãnh đạo nhận diện nguyên nhân gốc và quyết định đầu tư thay vì liên tục gia hạn từng trường hợp.

## 4. Xác định yêu cầu gốc và mục tiêu kiểm soát

Trước khi đánh giá mức độ nghiêm trọng, cần biết chính xác điều gì đang được yêu cầu và vì sao yêu cầu đó tồn tại.

### Xác định nguồn yêu cầu

Yêu cầu có thể xuất phát từ:

- Chính sách an toàn thông tin hoặc quản trị rủi ro.
- Tiêu chuẩn kỹ thuật, baseline cấu hình hoặc kiến trúc tham chiếu.
- Quy trình nghiệp vụ và thủ tục vận hành.
- Ma trận phân quyền, phân tách nhiệm vụ hoặc quy tắc phê duyệt.
- Yêu cầu hợp đồng hoặc tiêu chí nhà cung cấp.
- Nghĩa vụ pháp lý, giấy phép hoặc yêu cầu của cơ quan có thẩm quyền.
- Cam kết nội bộ, mục tiêu kiểm soát hoặc kế hoạch xử lý đã được phê duyệt.

Ghi rõ mã tài liệu, phiên bản, điều khoản, chủ sở hữu yêu cầu và ngày hiệu lực. Nếu yêu cầu đã được thay đổi hoặc thay thế, phải đánh giá theo phiên bản áp dụng tại thời điểm liên quan.

### Xác định mục tiêu kiểm soát

Không chỉ ghi “không đáp ứng mục 4.2”. Cần giải thích mục tiêu của yêu cầu: ngăn truy cập trái phép, bảo đảm tính toàn vẹn, phát hiện thay đổi, duy trì khả năng khôi phục, tạo dấu vết kiểm toán hay phân tách trách nhiệm.

Ví dụ, yêu cầu rà soát quyền truy cập hằng tháng có thể nhằm phát hiện quyền không còn cần thiết, tài khoản đặc quyền không phù hợp và thay đổi vai trò. Nếu không thể thực hiện đúng tần suất, đánh giá cần xem liệu có cách khác đạt được mục tiêu tương đương trong thời gian ngoại lệ hay không.

### Kiểm tra yêu cầu có bắt buộc hay không

Một số yêu cầu nội bộ có thể được xem xét ngoại lệ theo thẩm quyền. Nghĩa vụ pháp lý, giấy phép hoặc điều khoản hợp đồng có thể không được miễn bằng quyết định nội bộ. Nếu chưa rõ, cần chuyển cho pháp chế hoặc chức năng tuân thủ xác minh trước khi đề xuất phê duyệt.

### Đánh giá khả năng tuân thủ thay thế

Trước khi chấp nhận ngoại lệ, cần xem xét liệu yêu cầu có thể được đáp ứng bằng phương án khác như thay đổi cấu hình, giới hạn phạm vi, thay công nghệ, điều chỉnh quy trình hoặc chọn nhà cung cấp khác. Ngoại lệ không nên là lựa chọn mặc định chỉ vì phương án chuẩn cần thêm công sức.

## 5. Xác định nguyên nhân và phạm vi ngoại lệ

Đánh giá chỉ có ý nghĩa khi biết rõ ngoại lệ xuất hiện ở đâu, do điều kiện nào và kéo dài đến mức nào.

### Phân tích nguyên nhân

Nguyên nhân thường gặp:

- Giới hạn kỹ thuật hoặc không tương thích của hệ thống cũ.
- Thiếu ngân sách, nhân sự hoặc kỹ năng.
- Phụ thuộc vào nhà cung cấp hoặc lịch triển khai bên ngoài.
- Xung đột với yêu cầu vận hành liên tục hoặc thời gian bảo trì.
- Thiết kế kiểm soát không phù hợp với quy trình thực tế.
- Thay đổi khẩn cấp hoặc tình huống bất khả kháng.
- Thiếu kế hoạch chuyển đổi hoặc không xác định owner từ đầu.
- Hiểu sai yêu cầu hoặc thiếu hướng dẫn thực hiện.

Không nên dừng ở lý do chung như “khó triển khai”. Cần nêu bằng chứng cho thấy giới hạn là gì, đã thử phương án nào và vì sao chưa thể đáp ứng.

### Xác định phạm vi

Phạm vi nên ghi:

- Hệ thống, ứng dụng, thiết bị, dữ liệu và môi trường liên quan.
- Đơn vị, địa điểm, quy trình và pháp nhân áp dụng.
- Nhóm người dùng, vai trò, tài khoản hoặc nhà cung cấp được phép.
- Kiểm soát hoặc yêu cầu cụ thể chưa đáp ứng.
- Hoạt động được phép, hoạt động bị giới hạn và hoạt động bị cấm.
- Ngày bắt đầu, thời hạn, ngày rà soát và điều kiện kết thúc sớm.

Phạm vi càng rộng thì càng khó giám sát và đánh giá. Nếu cùng một yêu cầu áp dụng cho nhiều hệ thống nhưng mức rủi ro khác nhau, nên tách hồ sơ hoặc phân nhóm có căn cứ.

### Xác định mức độ ảnh hưởng của phạm vi

Một ngoại lệ cho một tài khoản thử nghiệm không có cùng mức ảnh hưởng với ngoại lệ áp dụng cho toàn bộ tài khoản quản trị sản xuất. Cần xem số lượng tài sản, người dùng, dữ liệu, giao dịch, thời gian phơi nhiễm và mức đặc quyền.

## 6. Đánh giá rủi ro và tác động

Đánh giá ngoại lệ cần phân tích rủi ro phát sinh do khoảng lệch, thay vì chỉ đánh giá mức độ quan trọng của yêu cầu bị bỏ qua.

### Xây dựng risk statement

Một risk statement nên thể hiện nguyên nhân hoặc điều kiện, sự kiện có thể xảy ra và hậu quả. Ví dụ:

> Do ứng dụng chưa hỗ trợ MFA và vẫn cho phép truy cập từ xa, thông tin xác thực bị lộ có thể bị sử dụng để truy cập trái phép dữ liệu khách hàng, dẫn đến tiết lộ thông tin và ảnh hưởng đến nghĩa vụ bảo vệ dữ liệu.

Tuyên bố cần liên kết với tài sản, quy trình, mục tiêu và người chịu trách nhiệm. Tránh dùng mô tả chỉ nêu tình trạng như “chưa có MFA” mà không làm rõ sự kiện và hậu quả.

### Đánh giá khả năng xảy ra

Xem xét mức phơi nhiễm, số lượng người dùng, mức đặc quyền, khả năng khai thác, lịch sử sự cố, độ khó phát hiện, thời gian tồn tại của ngoại lệ và thay đổi môi trường. Nếu thiếu dữ liệu, ghi rõ giả định và mức độ không chắc chắn; không mặc định xác suất thấp chỉ vì chưa ghi nhận sự cố.

### Đánh giá tác động

Đánh giá theo các chiều phù hợp:

- Tính bí mật, toàn vẹn và sẵn sàng của thông tin.
- Tác động đến khách hàng, nhân viên, đối tác và dịch vụ.
- Gián đoạn vận hành, thời gian khôi phục và tổn thất tài chính.
- Quyền riêng tư, nghĩa vụ pháp lý, hợp đồng và khả năng kiểm toán.
- Uy tín, niềm tin và lợi thế cạnh tranh.
- An toàn con người hoặc môi trường vật lý nếu có đường tác động hợp lý.

Không nên gộp tất cả tác động thành một con số nếu các chiều không cùng đơn vị hoặc có ngưỡng bắt buộc riêng.

### Đánh giá kiểm soát hiện có

Ghi nhận kiểm soát nào đang hoạt động, phạm vi bao phủ, tần suất, control owner và bằng chứng gần nhất. Phân biệt kiểm soát được thiết kế trên giấy với kiểm soát thực sự vận hành. Nếu kiểm soát bù đắp mới chỉ được đề xuất, chưa được triển khai hoặc kiểm thử, không được tính như thể nó đã giảm rủi ro.

### Xác định rủi ro vốn có và rủi ro còn lại

Rủi ro vốn có mô tả kịch bản trước khi xét các kiểm soát liên quan. Rủi ro còn lại phản ánh mức rủi ro sau khi tính đến kiểm soát hiện có và biện pháp bù đắp đã triển khai, có bằng chứng phù hợp. Có thể ghi thêm mức rủi ro dự kiến sau khi hoàn tất hành động, nhưng phải tách khỏi trạng thái hiện tại.

### Xem xét thời gian phơi nhiễm

Một ngoại lệ kéo dài sáu tháng có thể tạo mức phơi nhiễm tích lũy lớn hơn ngoại lệ được giới hạn trong vài ngày. Cần đánh giá khả năng rủi ro thay đổi trong thời gian đó, mức độ giám sát và điều kiện phải xem xét lại sớm.

## 7. Đánh giá biện pháp bù đắp

Biện pháp bù đắp (compensating control) là kiểm soát thay thế hoặc bổ sung nhằm giảm khả năng xảy ra hoặc tác động của kịch bản khi yêu cầu chuẩn chưa thể đáp ứng. Một biện pháp chỉ có giá trị nếu phù hợp với mục tiêu kiểm soát, được triển khai trong đúng phạm vi và có thể xác minh.

### Tiêu chí đánh giá

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Liên quan | Biện pháp có xử lý đúng nguyên nhân hoặc đường tác động của kịch bản không? |
| Bao phủ | Có áp dụng cho tất cả tài sản, người dùng và môi trường thuộc phạm vi không? |
| Hiệu lực | Có bằng chứng cho thấy biện pháp làm giảm khả năng hoặc tác động không? |
| Độc lập | Biện pháp có phụ thuộc vào cùng thành phần có thể thất bại không? |
| Khả thi | Có thể vận hành ổn định trong toàn bộ thời hạn ngoại lệ không? |
| Có thể giám sát | Có owner, tần suất, chỉ số và cơ chế cảnh báo không? |
| Có thể kiểm chứng | Có bằng chứng và tiêu chí để người khác xác minh không? |
| Tác động phụ | Biện pháp có làm phát sinh rủi ro mới hoặc cản trở hoạt động thiết yếu không? |
| Kết thúc | Có thể thu hồi hoặc chuyển đổi khi ngoại lệ hết hạn không? |

### Ví dụ biện pháp bù đắp

| Yêu cầu chưa đáp ứng | Biện pháp bù đắp có thể xem xét | Bằng chứng |
|---|---|---|
| Chưa hỗ trợ MFA | Chỉ truy cập qua gateway có MFA, giới hạn nguồn và thiết bị, giám sát phiên | Cấu hình gateway, danh sách truy cập, nhật ký phiên |
| Chưa vá được hệ thống cũ | Cô lập mạng, tắt dịch vụ không cần, giới hạn luồng và giám sát bất thường | Sơ đồ phân vùng, cấu hình, kết quả quét và cảnh báo |
| Chưa rà soát quyền đúng tần suất | Rà soát nhóm quyền trọng yếu thường xuyên hơn và kiểm tra theo sự kiện | Danh sách quyền, phê duyệt và biên bản rà soát |
| Chưa tự động thu hồi tài khoản | Tác vụ thủ công có thời hạn, đối chiếu độc lập và kiểm tra sau thu hồi | Phiếu yêu cầu, danh sách đối chiếu, nhật ký thu hồi |
| Nhà cung cấp chưa hoàn thành giám sát | Giảm quyền hỗ trợ, phê duyệt từng phiên, yêu cầu báo cáo và kiểm tra độc lập | Hợp đồng, nhật ký truy cập, báo cáo và biên bản rà soát |
| Chưa thể dùng dữ liệu giả lập | Giảm tập dữ liệu, che định danh, giới hạn người dùng và xóa dữ liệu sau thử nghiệm | Phê duyệt, kết quả che dữ liệu, danh sách truy cập, xác nhận xóa |

Ví dụ chỉ là gợi ý để phân tích. Cần xác minh tính phù hợp theo kiến trúc, dữ liệu, mục tiêu kiểm soát và môi trường thực tế.

### Phân biệt bù đắp với khắc phục

Biện pháp bù đắp giảm rủi ro trong thời gian ngoại lệ. Hành động khắc phục đưa kiểm soát hoặc hoạt động trở lại đáp ứng yêu cầu chuẩn. Hai phần cần có owner, thời hạn và trạng thái riêng. Nếu chỉ duy trì biện pháp bù đắp mà không có kế hoạch kết thúc, ngoại lệ dễ trở thành tình trạng lâu dài.

### Khi biện pháp bù đắp không đủ

Nếu không có biện pháp khả thi, không thể giám sát hoặc rủi ro còn lại vượt khẩu vị, cần từ chối ngoại lệ, thu hẹp phạm vi, tạm dừng hoạt động hoặc chuyển quyết định lên cấp cao hơn. Không nên hạ mức rủi ro chỉ để làm cho hồ sơ đủ điều kiện phê duyệt.

## 8. Xác định tuyến phê duyệt

Quyết định ngoại lệ phải được đưa đến đúng cấp có thẩm quyền. Cấp phê duyệt phụ thuộc vào mức rủi ro, loại yêu cầu, phạm vi, dữ liệu, mức trọng yếu và quyền được ủy quyền.

### Vai trò liên quan

| Vai trò | Trách nhiệm trong đánh giá ngoại lệ |
|---|---|
| Requester | Nêu yêu cầu, lý do, phạm vi, thời gian và thông tin hỗ trợ |
| Control owner | Giải thích mục tiêu, thiết kế, tần suất và cách vận hành kiểm soát |
| Risk owner | Chịu trách nhiệm quản lý kịch bản, đánh giá rủi ro và đề xuất phương án |
| Asset / Data owner | Xác nhận giá trị, phân loại, mục đích và tác động đến tài sản |
| System / Process owner | Xác nhận điều kiện kỹ thuật, quy trình, phụ thuộc và phương án thay thế |
| Action owner | Thực hiện biện pháp bù đắp và kế hoạch khắc phục |
| Information security / GRC | Hướng dẫn phương pháp, rà soát hồ sơ và theo dõi danh mục ngoại lệ |
| Legal / Privacy / Compliance | Xác minh nghĩa vụ, hợp đồng, quyền riêng tư và yêu cầu bắt buộc |
| Approver | Chấp thuận, từ chối hoặc đặt điều kiện trong phạm vi thẩm quyền |
| Assurance / Internal audit | Đánh giá độc lập theo kế hoạch, không thay thế trách nhiệm quản lý |

### Nguyên tắc phê duyệt

- Người yêu cầu không tự phê duyệt yêu cầu của chính mình nếu quy định đòi hỏi độc lập.
- Risk owner cần được xác định và xác nhận trách nhiệm trước khi trình quyết định.
- Người phê duyệt phải có quyền đối với loại yêu cầu và mức rủi ro liên quan.
- Rủi ro vượt khẩu vị, ảnh hưởng nhiều đơn vị hoặc liên quan dịch vụ trọng yếu cần được chuyển cấp.
- Yêu cầu thuộc nghĩa vụ pháp lý hoặc hợp đồng phải được chức năng có trách nhiệm xác minh.
- Biện pháp bù đắp quan trọng cần được triển khai và xác minh trước khi ngoại lệ có hiệu lực nếu đó là điều kiện phê duyệt.

### Không dùng một ma trận phê duyệt chung cho mọi tổ chức

Một số tổ chức phân cấp theo mức thấp, trung bình, cao và rất cao; tổ chức khác phân theo loại dữ liệu, hệ thống trọng yếu hoặc điều khoản chính sách. Cần sử dụng ma trận ủy quyền đã được phê duyệt của chính tổ chức. Ví dụ minh họa không thay thế quyền quyết định thực tế.

## 9. Quy trình đánh giá ngoại lệ

Quy trình dưới đây giúp các đơn vị xử lý nhất quán từ lúc tiếp nhận đến khi kết thúc.

### Bước 1: Tiếp nhận và phân loại

Ghi nhận yêu cầu hoặc phát hiện, xác định đây là yêu cầu ngoại lệ trước, sai lệch đã xảy ra, thất bại kiểm soát hay thiếu bằng chứng. Gán mã theo dõi và đầu mối tiếp nhận.

### Bước 2: Kiểm tra tính đầy đủ

Xác minh yêu cầu gốc, lý do, phạm vi, thời gian, tài sản, owner và bằng chứng ban đầu. Nếu thông tin thiếu, trả lại để bổ sung; không trình phê duyệt khi chưa biết điều gì được xin phép lệch.

### Bước 3: Xác minh khả năng ngoại lệ

Kiểm tra yêu cầu có thể được miễn hoặc thay thế theo chính sách hay không. Nếu liên quan nghĩa vụ bắt buộc hoặc có nguy cơ nghiêm trọng chưa được đánh giá, chuyển pháp chế, tuân thủ hoặc chuyên gia phù hợp.

### Bước 4: Đánh giá nguyên nhân và phạm vi

Xác định nguyên nhân gốc, thành phần bị ảnh hưởng, số lượng người dùng, dữ liệu, môi trường, thời gian và các phụ thuộc. Kiểm tra các ngoại lệ liên quan trên cùng tài sản hoặc kiểm soát.

### Bước 5: Đánh giá rủi ro và tác động

Xây dựng risk statement, đánh giá khả năng, tác động, kiểm soát hiện có, rủi ro vốn có và rủi ro còn lại. Ghi giả định, nguồn dữ liệu và bất định.

### Bước 6: Xem xét phương án thay thế

Đánh giá khả năng tuân thủ hoàn toàn, thay đổi thiết kế, thu hẹp phạm vi, thay hệ thống, chọn nhà cung cấp khác hoặc dừng hoạt động. Nêu lý do nếu vẫn cần ngoại lệ.

### Bước 7: Thiết kế biện pháp bù đắp và kế hoạch khắc phục

Chỉ định control owner, action owner, tần suất, tiêu chí, bằng chứng, thời hạn và trigger. Tách kiểm soát tạm thời với hành động đưa hoạt động về trạng thái chuẩn.

### Bước 8: Tham vấn và rà soát độc lập

Lấy ý kiến các owner, an toàn thông tin, pháp chế, quyền riêng tư, tuân thủ, vận hành và nhà cung cấp theo phạm vi. Xác minh rủi ro, tính khả thi và thẩm quyền.

### Bước 9: Phê duyệt hoặc từ chối

Người có thẩm quyền ghi quyết định, phạm vi, điều kiện, thời hạn, người chịu trách nhiệm và lý do. Nếu từ chối, xác định hành động cần thực hiện để tuân thủ hoặc dừng hoạt động.

### Bước 10: Triển khai và xác minh

Action owner thực hiện biện pháp bù đắp. Người được phân công xác minh phạm vi và bằng chứng trước khi chuyển trạng thái sang có hiệu lực.

### Bước 11: Giám sát và rà soát lại

Theo dõi hiệu lực kiểm soát, thay đổi môi trường, sự cố, tiến độ khắc phục và ngày hết hạn. Rà soát sớm nếu có trigger hoặc rủi ro tăng.

### Bước 12: Đóng, gia hạn hoặc thu hồi

Đóng khi yêu cầu chuẩn đã được đáp ứng và xác minh, hoạt động đã dừng hoặc ngoại lệ được thay thế hợp lệ. Gia hạn cần đánh giá và phê duyệt mới. Thu hồi khi điều kiện không còn được đáp ứng hoặc rủi ro vượt giới hạn.

## 10. Đặt thời hạn và điều kiện duy trì

Ngoại lệ cần giới hạn về thời gian hoặc điều kiện. Không nên phê duyệt một ngoại lệ vô thời hạn chỉ vì chưa có kế hoạch thay thế.

### Chọn thời hạn tối thiểu cần thiết

Thời hạn cần dựa trên lộ trình khắc phục, lịch phát hành, mua sắm, chuyển đổi và kiểm thử. Thời gian càng dài thì phơi nhiễm càng lớn, do đó cần đánh giá tần suất giám sát và điều kiện dừng phù hợp.

### Ghi rõ điều kiện duy trì

Điều kiện có thể gồm:

- Chỉ cho phép nhóm tài khoản hoặc môi trường được liệt kê.
- Không mở rộng dữ liệu hoặc chức năng trong phạm vi ngoại lệ.
- Duy trì biện pháp bù đắp cụ thể và kiểm tra theo tần suất.
- Báo cáo sự cố hoặc dấu hiệu bất thường ngay theo quy trình.
- Hoàn thành mốc khắc phục trước ngày đã thống nhất.
- Dừng hoạt động nếu kiểm soát bù đắp thất bại hoặc xuất hiện điều kiện kích hoạt.

### Trigger rà soát sớm

Ngoại lệ cần được xem xét lại trước hạn khi có lỗ hổng mới, sự cố, thay đổi phạm vi, thay đổi nhà cung cấp, biện pháp bù đắp thất bại, nghĩa vụ mới hoặc mức rủi ro vượt ngưỡng. Không nên chờ đến ngày hết hạn nếu điều kiện phê duyệt đã thay đổi.

### Gia hạn là một quyết định mới

Yêu cầu gia hạn cần nêu nguyên nhân chưa khắc phục, tiến độ thực tế, đánh giá rủi ro cập nhật, bằng chứng biện pháp bù đắp, thời hạn mới và phương án bổ sung. Gia hạn nhiều lần cần được xem xét ở cấp cao hơn hoặc kích hoạt phân tích nguyên nhân gốc.

## 11. Giám sát ngoại lệ trong vận hành

Sau phê duyệt, ngoại lệ phải được đưa vào hoạt động giám sát. Risk owner theo dõi rủi ro tổng thể; control owner duy trì biện pháp bù đắp; action owner thực hiện kế hoạch khắc phục.

### Theo dõi biện pháp bù đắp

Mỗi biện pháp cần có owner, tần suất, phạm vi và bằng chứng. Ví dụ, nếu truy cập hệ thống chỉ được phép qua gateway có MFA, cần kiểm tra đường truy cập trực tiếp đã bị chặn, danh sách tài khoản được phép còn chính xác và nhật ký phiên được xem xét đúng hạn.

### Theo dõi thay đổi phạm vi

Người dùng, tài sản, dữ liệu và kết nối có thể tăng lên trong thời gian ngoại lệ. Cần đối chiếu phạm vi thực tế với danh sách đã phê duyệt. Mọi mở rộng phải được đánh giá và phê duyệt lại.

### Theo dõi hành động khắc phục

Action owner cập nhật tiến độ, phụ thuộc, trở ngại và dự báo hoàn thành. Risk owner đánh giá ảnh hưởng của chậm trễ và quyết định bổ sung kiểm soát, nguồn lực hoặc leo thang.

### Theo dõi sự cố và near miss

Sự cố hoặc tình huống suýt gây sự cố có thể làm thay đổi đánh giá rủi ro. Cần liên kết incident ID với exception ID và risk ID, xem xét điều kiện phê duyệt còn phù hợp không và có cần thu hồi ngoại lệ không.

### Xử lý ngoại lệ hết hạn

Khi ngoại lệ hết hạn mà chưa có quyết định gia hạn hợp lệ, tổ chức cần thực hiện theo chính sách: dừng hoạt động, khôi phục tuân thủ hoặc chuyển cấp quyết định khẩn cấp. Im lặng, không phản hồi hoặc chưa hoàn thành ticket không đồng nghĩa với tự động gia hạn.

## 12. Bằng chứng và hồ sơ đánh giá

Hồ sơ cần cho phép người khác hiểu yêu cầu nào bị lệch, rủi ro được đánh giá thế nào, ai đã quyết định và biện pháp bù đắp có thực sự hoạt động không.

### Bằng chứng đầu vào

- Điều khoản chính sách, tiêu chuẩn hoặc yêu cầu kiểm soát gốc.
- Mô tả hệ thống, tài sản, dữ liệu và phạm vi.
- Bằng chứng về giới hạn kỹ thuật hoặc nguyên nhân chưa tuân thủ.
- Risk statement, đánh giá tác động và giả định.
- Lịch sử sự cố, phát hiện, thay đổi hoặc yêu cầu nhà cung cấp.
- Phân tích phương án tuân thủ hoặc thay thế đã xem xét.

### Bằng chứng quyết định

- Ý kiến của risk owner, control owner và các chức năng liên quan.
- Quyết định phê duyệt hoặc từ chối, người phê duyệt và căn cứ thẩm quyền.
- Phạm vi, ngày hiệu lực, ngày hết hạn và điều kiện.
- Biện pháp bù đắp, action owner, control owner và kế hoạch khắc phục.
- Điều kiện dừng, trigger rà soát và lịch giám sát.

### Bằng chứng vận hành và kết thúc

- Cấu hình, nhật ký, danh sách đối chiếu và kết quả kiểm tra.
- Biên bản rà soát định kỳ và cập nhật rủi ro.
- Báo cáo tiến độ hành động và quyết định gia hạn.
- Bằng chứng đáp ứng lại yêu cầu chuẩn hoặc dừng hoạt động.
- Xác nhận đóng, thu hồi hoặc thay thế ngoại lệ.

### Tiêu chí chất lượng bằng chứng

Bằng chứng nên có nguồn gốc, thời điểm, phạm vi, người thực hiện và kết quả. Một ảnh chụp cấu hình không có tên hệ thống hoặc thời gian có thể không đủ để xác minh. Một email “đồng ý” chung chung không chứng minh người gửi có thẩm quyền hoặc đã hiểu điều kiện rủi ro.

Không nên ghi đè lịch sử ngoại lệ khi thay đổi phạm vi hoặc gia hạn. Cần lưu phiên bản và dấu vết quyết định để có thể truy xuất diễn biến.

## 13. Exception register và trạng thái vận hành

Tổ chức nên duy trì danh mục tập trung để theo dõi ngoại lệ từ lúc yêu cầu đến khi đóng. Có thể dùng hệ thống GRC, ticketing hoặc nền tảng quản lý kiểm soát, miễn là có mã định danh và lịch sử đầy đủ.

### Trường thông tin cần có

| Trường | Nội dung |
|---|---|
| Exception ID | Mã định danh duy nhất |
| Control / Requirement ID | Kiểm soát hoặc yêu cầu đang bị lệch |
| Mô tả ngoại lệ | Điều gì không đáp ứng và vì sao |
| Phạm vi | Hệ thống, tài sản, dữ liệu, môi trường, đơn vị và người dùng |
| Requester | Người hoặc đơn vị gửi yêu cầu |
| Risk owner | Người chịu trách nhiệm quản lý rủi ro |
| Control owner | Người chịu trách nhiệm thiết kế hoặc duy trì kiểm soát |
| Action owner | Người thực hiện biện pháp bù đắp và khắc phục |
| Risk assessment | Kịch bản, khả năng, tác động và rủi ro còn lại |
| Compensating controls | Biện pháp bù đắp, tần suất và bằng chứng |
| Approver | Người/cấp phê duyệt và căn cứ thẩm quyền |
| Start / Expiry date | Ngày hiệu lực và ngày hết hạn |
| Review date | Ngày rà soát tiếp theo |
| Remediation plan | Kế hoạch đưa hoạt động về trạng thái chuẩn |
| Status | Trạng thái ngoại lệ |
| Evidence / History | Bằng chứng và lịch sử quyết định |

### Trạng thái gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang chuẩn bị, chưa gửi |
| Submitted | Đã gửi, chờ kiểm tra tính đầy đủ |
| Under review | Đang xác minh và đánh giá |
| Pending approval | Đã hoàn tất đánh giá, chờ quyết định |
| Approved | Đã được phê duyệt theo điều kiện ghi nhận |
| Active | Biện pháp tiên quyết đã được xác minh và ngoại lệ đang có hiệu lực |
| Rejected | Bị từ chối, cần tuân thủ hoặc dừng hoạt động |
| Expiring | Sắp hết hạn, cần xử lý trước ngày kết thúc |
| Expired | Đã hết hạn, không còn căn cứ dựa vào phê duyệt cũ |
| Revoked | Bị thu hồi trước hạn |
| Closed | Đã đáp ứng điều kiện đóng và có bằng chứng |

Tên trạng thái có thể khác giữa các công cụ. Cần định nghĩa rõ sự khác nhau giữa đã phê duyệt và đang có hiệu lực. Nếu biện pháp bù đắp là điều kiện tiên quyết nhưng chưa được triển khai, ngoại lệ chưa nên được xem là có hiệu lực.

### Báo cáo danh mục

Danh mục cần lọc theo hệ thống, đơn vị, control owner, risk owner, mức rủi ro, yêu cầu gốc, ngày hết hạn và số lần gia hạn. Lãnh đạo cần nhận biết ngoại lệ rủi ro cao, ngoại lệ quá hạn, ngoại lệ lặp lại và ngoại lệ tập trung ở cùng một nền tảng hoặc nhà cung cấp.

## 14. Đóng, gia hạn và thu hồi ngoại lệ

### Điều kiện đóng

Ngoại lệ có thể đóng khi:

- Kiểm soát chuẩn đã được triển khai và xác minh đạt yêu cầu.
- Hoạt động hoặc chức năng tạo ra rủi ro đã được dừng và phạm vi được xác minh.
- Phương án thay thế đã được phê duyệt, triển khai và tiếp nhận vận hành.
- Một hồ sơ mới thay thế hợp lệ và lịch sử cũ được liên kết.

Việc đóng cần ghi người xác minh, ngày, bằng chứng và rủi ro còn lại. Nếu kiểm soát chuẩn đã được khôi phục nhưng vẫn còn phát hiện khác, cần quản lý chúng theo hồ sơ riêng.

### Gia hạn

Gia hạn chỉ phù hợp khi có lý do, đánh giá rủi ro cập nhật, bằng chứng biện pháp bù đắp còn hiệu lực, kế hoạch khắc phục thực tế và phê duyệt mới. Không gia hạn tự động chỉ vì ticket chưa hoàn tất.

### Thu hồi

Ngoại lệ có thể bị thu hồi nếu phạm vi bị sử dụng sai, kiểm soát bù đắp thất bại, có sự cố nghiêm trọng, mức rủi ro vượt ngưỡng hoặc xuất hiện yêu cầu bắt buộc mới. Kế hoạch thu hồi cần xác định giới hạn truy cập, dừng hoạt động hoặc phương án bảo vệ khẩn cấp theo thẩm quyền.

### Xử lý ngoại lệ quá hạn

Ngoại lệ quá hạn cần được báo cáo và xử lý ngay theo chính sách. Cần xác định liệu hoạt động đã dừng, yêu cầu chuẩn đã được đáp ứng hay cần quyết định khẩn cấp. Không sửa lùi ngày hoặc thay ngày hết hạn mà không có hồ sơ phê duyệt.

## 15. Đánh giá rủi ro tích lũy từ nhiều ngoại lệ

Một ngoại lệ riêng lẻ có thể nằm trong giới hạn, nhưng nhiều ngoại lệ cùng tồn tại có thể làm suy yếu một hệ thống hoặc một mục tiêu kiểm soát.

### Nhiều ngoại lệ trên cùng tài sản

Một ứng dụng có thể đồng thời được miễn MFA, trì hoãn vá lỗi và giảm tần suất rà soát quyền. Các khoảng lệch có thể kết hợp làm tăng khả năng chiếm quyền và khó phát hiện. Cần xem xét hồ sơ tổng thể, không đánh giá từng ngoại lệ như thể độc lập.

### Nhiều ngoại lệ trên cùng kiểm soát

Nếu nhiều hệ thống cùng xin miễn một kiểm soát, có thể tiêu chuẩn không phù hợp với kiến trúc hoặc thiếu năng lực triển khai. Cần xem xét giải pháp chung, lộ trình đầu tư hoặc điều chỉnh thiết kế kiểm soát theo quy trình quản trị thay đổi.

### Ngoại lệ lặp lại và kéo dài

Gia hạn nhiều lần có thể phản ánh thiếu nguồn lực, hệ thống lỗi thời, kế hoạch không thực tế hoặc owner chưa ưu tiên. Cần phân tích nguyên nhân gốc và xem xét cấp quản lý cao hơn.

### Tập trung theo nhà cung cấp hoặc nền tảng

Nhiều ngoại lệ liên quan cùng một nhà cung cấp có thể tạo rủi ro tập trung. Nếu nhà cung cấp gặp sự cố, nhiều kiểm soát cùng suy giảm. Cần tổng hợp theo nhà cung cấp, dịch vụ dùng chung và phụ thuộc.

### Tránh đếm trùng

Một ngoại lệ có thể liên quan nhiều hệ thống hoặc nhiều risk record. Cần dùng Exception ID duy nhất, liên kết hệ thống bị ảnh hưởng và phân biệt số ngoại lệ duy nhất với số quan hệ liên quan. Không cộng cùng một khoản tổn thất nhiều lần trong báo cáo tổng hợp.

## 16. Chỉ số đánh giá chất lượng quản lý ngoại lệ

Chỉ số cần phản ánh chất lượng đánh giá và khả năng kết thúc ngoại lệ, không chỉ số lượng biểu mẫu được xử lý.

| Khía cạnh | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Chất lượng hồ sơ | Tỷ lệ yêu cầu có đủ yêu cầu gốc, phạm vi, risk statement và owner | Đánh giá mức đầy đủ đầu vào |
| Thời gian xử lý | Thời gian từ gửi yêu cầu đến quyết định | Theo dõi hiệu quả quy trình |
| Phê duyệt đúng thẩm quyền | Tỷ lệ hồ sơ có approver và căn cứ ủy quyền hợp lệ | Kiểm soát trách nhiệm quyết định |
| Biện pháp bù đắp | Tỷ lệ biện pháp bù đắp được triển khai và xác minh đúng hạn | Đánh giá bảo vệ trong thời gian ngoại lệ |
| Ngoại lệ quá hạn | Số và tỷ lệ ngoại lệ hết hạn chưa đóng hoặc gia hạn hợp lệ | Phát hiện khoảng lệch không còn căn cứ |
| Gia hạn lặp lại | Số lần gia hạn và tỷ lệ ngoại lệ được gia hạn nhiều lần | Nhận diện nguyên nhân gốc chưa được xử lý |
| Khắc phục đúng hạn | Tỷ lệ hành động đưa hoạt động về trạng thái chuẩn đúng hạn | Theo dõi khả năng kết thúc ngoại lệ |
| Hiệu lực kiểm soát | Tỷ lệ kiểm tra biện pháp bù đắp đạt tiêu chí | Đánh giá hiệu quả thực tế |
| Rủi ro tích lũy | Số tài sản hoặc kiểm soát có nhiều ngoại lệ liên quan | Nhận diện điểm tập trung |
| Chất lượng đóng | Tỷ lệ ngoại lệ đóng có bằng chứng và xác minh đầy đủ | Đánh giá độ tin cậy của trạng thái đóng |

Mỗi chỉ số cần có định nghĩa, mẫu số, nguồn dữ liệu, tần suất, owner và ngưỡng cảnh báo. Thời gian phê duyệt ngắn không tự động chứng minh quy trình tốt nếu hồ sơ bị đánh giá sơ sài. Tỷ lệ đóng cao cũng không chứng minh rủi ro giảm nếu ngoại lệ được đóng khi chưa có bằng chứng.

## 17. Tình huống thực hành: ngoại lệ rà soát quyền truy cập

Một hệ thống quản lý hồ sơ nội bộ được chính sách yêu cầu rà soát quyền truy cập hằng tháng. Hệ thống cũ chỉ tạo được báo cáo đầy đủ theo quý và việc nâng cấp cần khoảng bốn tháng. Đơn vị vận hành đề nghị tạm thời chuyển sang rà soát theo quý.

### Xác minh yêu cầu và phạm vi

Người đánh giá xác định điều khoản chính sách, mục tiêu kiểm soát và danh sách nhóm quyền. Phạm vi gồm tài khoản người dùng, tài khoản đặc quyền, tài khoản dịch vụ và quyền của nhà cung cấp. Cần xác minh báo cáo quý có đầy đủ, chính xác và có thể truy xuất hay không.

### Đánh giá rủi ro

Risk statement minh họa:

> Do quyền truy cập chỉ được rà soát theo quý thay vì hằng tháng, quyền không còn cần thiết hoặc quyền đặc quyền không phù hợp có thể tồn tại lâu hơn, dẫn đến truy cập trái phép hoặc sửa đổi dữ liệu mà không được phát hiện kịp thời.

Người đánh giá xem xét mức nhạy cảm của dữ liệu, số tài khoản, quyền đặc quyền, lịch sử thay đổi nhân sự, sự cố và khả năng phát hiện qua nhật ký. Nếu có nhiều tài khoản đặc quyền hoặc dữ liệu nhạy cảm, tác động có thể cao hơn so với nhóm tài khoản thông thường.

### Đánh giá biện pháp bù đắp

Đơn vị đề xuất:

- Rà soát tài khoản đặc quyền hằng tháng bằng báo cáo riêng.
- Thu hồi quyền theo sự kiện khi nhân viên nghỉ việc hoặc đổi vai trò.
- Cảnh báo thay đổi quyền nhạy cảm và rà soát ngoại lệ phát sinh.
- Đối chiếu danh sách tài khoản với nguồn nhân sự độc lập.
- Hoàn thành nâng cấp trong bốn tháng và kiểm thử báo cáo hằng tháng.

Người đánh giá xác minh từng biện pháp có owner, tần suất, phạm vi và bằng chứng. Nếu báo cáo riêng không bao phủ tài khoản dịch vụ hoặc nhà cung cấp, cần bổ sung kiểm soát hoặc thu hẹp phạm vi ngoại lệ.

### Quyết định và giám sát

Risk owner trình cấp có thẩm quyền cùng đánh giá rủi ro còn lại, kế hoạch nâng cấp và điều kiện. Nếu được phê duyệt, ngoại lệ có thời hạn bốn tháng, giới hạn ở hệ thống được nêu, có rà soát đặc quyền hằng tháng và trigger thu hồi khi phát hiện truy cập bất thường.

Action owner theo dõi nâng cấp; control owner duy trì rà soát bù đắp; risk owner theo dõi rủi ro và báo cáo nếu tiến độ trễ. Khi báo cáo hằng tháng được kiểm thử và xác minh, ngoại lệ được đóng bằng bằng chứng.

## 18. Tình huống thực hành: kiểm soát sao lưu không thực hiện đúng lịch

Một hệ thống trọng yếu có yêu cầu sao lưu hằng ngày. Trong ba ngày liên tiếp, tác vụ sao lưu thất bại do thay đổi cấu hình lưu trữ. Đây là sai lệch đã xảy ra, không phải yêu cầu ngoại lệ được phê duyệt trước.

### Ghi nhận và đánh giá ban đầu

Đơn vị vận hành ghi nhận phát hiện, thời điểm, hệ thống và các bản sao gần nhất có thể sử dụng. Risk owner đánh giá khoảng thời gian dữ liệu có nguy cơ mất, mức độ quan trọng, khả năng khôi phục và ảnh hưởng đến dịch vụ. Cần kiểm tra liệu sự kiện có thuộc quy trình ứng phó sự cố hoặc quy trình quản lý vấn đề.

### Xử lý khoảng trống

Đơn vị khôi phục tác vụ sao lưu, kiểm tra tính toàn vẹn và thực hiện bản sao bổ sung theo quy trình được phê duyệt. Nếu cần tiếp tục vận hành trong khi chưa khôi phục đầy đủ khả năng sao lưu, một yêu cầu ngoại lệ tạm thời có thể được xem xét riêng, với điều kiện giới hạn hoạt động, biện pháp thay thế và phê duyệt đúng thẩm quyền.

### Bằng chứng và đóng

Bằng chứng gồm nhật ký tác vụ thất bại, thay đổi cấu hình, kết quả sao lưu lại, kết quả kiểm thử khôi phục, nguyên nhân gốc và hành động phòng ngừa tái diễn. Không đóng phát hiện chỉ vì tác vụ chạy thành công một lần; cần xác minh kiểm soát ổn định trong khoảng thời gian phù hợp.

Tình huống này cho thấy đánh giá ngoại lệ không thay thế quy trình xử lý sự cố hoặc khắc phục phát hiện. Nó giúp xác định liệu có cần cho phép một khoảng lệch có điều kiện trong thời gian khắc phục hay không.

## 19. Những sai lầm thường gặp

**Coi mọi sai lệch là ngoại lệ được phê duyệt.** Một kiểm soát đã thất bại cần được ghi nhận và xử lý như phát hiện hoặc sự cố. Không được hợp thức hóa hồi tố bằng một hồ sơ ngoại lệ.

**Chỉ kiểm tra lý do mà không đánh giá rủi ro.** Lý do kỹ thuật không đủ để chứng minh việc tiếp tục là an toàn. Cần phân tích kịch bản, tác động và rủi ro còn lại.

**Không xác định mục tiêu kiểm soát.** Nếu chỉ ghi điều khoản bị lệch, người đánh giá khó xác định biện pháp thay thế. Cần hiểu kiểm soát nhằm ngăn hoặc phát hiện điều gì.

**Phạm vi quá rộng hoặc mơ hồ.** Ngoại lệ có thể bị áp dụng cho tài sản và người dùng ngoài dự kiến. Cần liệt kê hệ thống, dữ liệu, môi trường và giới hạn rõ ràng.

**Coi kiểm soát bù đắp được đề xuất là đã hoạt động.** Chỉ biện pháp được triển khai và xác minh mới có thể được tính vào đánh giá rủi ro còn lại.

**Không tách biện pháp bù đắp với kế hoạch khắc phục.** Kiểm soát tạm thời không thay thế lộ trình đưa hoạt động về đáp ứng yêu cầu chuẩn.

**Phê duyệt sai thẩm quyền.** Người quản lý hệ thống có thể không có quyền chấp nhận rủi ro vượt khẩu vị hoặc miễn yêu cầu bắt buộc. Cần đối chiếu ma trận ủy quyền.

**Không có thời hạn hoặc trigger.** Ngoại lệ vô thời hạn dễ trở thành lỗ hổng thường trực. Cần ngày hết hạn, ngày rà soát và điều kiện thu hồi.

**Gia hạn tự động.** Việc chưa hoàn thành kế hoạch không tự động tạo căn cứ gia hạn. Cần đánh giá lại rủi ro và phê duyệt mới.

**Chỉ theo dõi trạng thái mà không theo dõi hiệu lực.** Ngoại lệ có thể còn trạng thái Active dù kiểm soát bù đắp đã thất bại. Cần theo dõi bằng chứng vận hành và trigger.

**Đóng hồ sơ khi action owner báo hoàn thành.** Cần xác minh kết quả và đánh giá lại rủi ro còn lại trước khi đóng.

**Không phân tích ngoại lệ tích lũy.** Nhiều ngoại lệ trên cùng tài sản hoặc kiểm soát có thể kết hợp thành rủi ro lớn hơn. Cần tổng hợp theo hệ thống và nguyên nhân chung.

## 20. Câu hỏi tự kiểm tra

1. Đánh giá ngoại lệ trong vận hành kiểm soát nhằm trả lời những câu hỏi nào?
2. Phân biệt yêu cầu ngoại lệ trước với sai lệch kiểm soát đã xảy ra.
3. Vì sao cần xác định mục tiêu kiểm soát trước khi đánh giá biện pháp bù đắp?
4. Một hồ sơ ngoại lệ cần mô tả phạm vi nào để tránh áp dụng vượt giới hạn?
5. Phân biệt rủi ro vốn có, rủi ro còn lại hiện tại và rủi ro dự kiến sau hành động.
6. Nêu các tiêu chí để đánh giá một biện pháp bù đắp có hiệu lực.
7. Vì sao cần tách biện pháp bù đắp với kế hoạch khắc phục?
8. Khi nào cần từ chối hoặc chuyển cấp một yêu cầu ngoại lệ?
9. Nếu một kiểm soát sao lưu đã thất bại trong ba ngày, vì sao không thể chỉ tạo ngoại lệ để bỏ qua phát hiện?
10. Những điều kiện nào cần có trước khi một ngoại lệ được đánh dấu Active?
11. Vì sao gia hạn ngoại lệ cần đánh giá và phê duyệt mới?
12. Làm thế nào để nhận diện rủi ro tích lũy từ nhiều ngoại lệ cùng một hệ thống?

## Kết luận

Đánh giá ngoại lệ là quá trình xác minh một khoảng lệch khỏi yêu cầu kiểm soát, làm rõ nguyên nhân và phạm vi, phân tích tác động và rủi ro, xem xét biện pháp bù đắp, rồi trình quyết định đúng thẩm quyền. Quá trình cần phân biệt yêu cầu ngoại lệ trước với sai lệch hoặc thất bại kiểm soát đã xảy ra; xác định mục tiêu kiểm soát; ghi rõ risk owner, control owner, action owner, thời hạn và bằng chứng. Ngoại lệ chỉ nên có hiệu lực khi các điều kiện tiên quyết được đáp ứng và phải được giám sát trong suốt thời gian áp dụng. Khi yêu cầu chuẩn được khôi phục, hoạt động được dừng hoặc phương án thay thế được xác minh, hồ sơ mới được đóng. Việc tổng hợp ngoại lệ theo hệ thống, kiểm soát và nguyên nhân chung giúp tổ chức phát hiện rủi ro tích lũy, cải thiện thiết kế kiểm soát và duy trì trách nhiệm giải trình.
