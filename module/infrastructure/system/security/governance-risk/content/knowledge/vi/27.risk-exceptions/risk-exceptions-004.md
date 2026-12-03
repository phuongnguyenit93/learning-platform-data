# Thời hạn ngoại lệ

## Mở đầu: ngoại lệ cần có điểm kết thúc rõ ràng

Một đơn vị nghiệp vụ cần duy trì một máy chủ cũ thêm vài tuần vì ứng dụng chưa thể nâng cấp trước kỳ chốt sổ. Máy chủ này không đáp ứng đầy đủ tiêu chuẩn cấu hình an toàn hiện hành. Đơn vị đề nghị được tạm thời miễn một số yêu cầu, đồng thời cam kết cô lập mạng, giới hạn tài khoản quản trị và giám sát nhật ký. Nếu đề nghị chỉ ghi “chấp thuận đến khi nâng cấp xong”, ngoại lệ có thể tồn tại nhiều tháng mà không ai biết khi nào phải xem xét lại. Dự án nâng cấp có thể trễ, người phụ trách có thể thay đổi và biện pháp bù đắp có thể suy yếu. Khi không có ngày hết hạn, một giải pháp tạm thời rất dễ trở thành trạng thái mặc định.

**Thời hạn ngoại lệ (exception validity period)** là khoảng thời gian một ngoại lệ được phê duyệt có hiệu lực, bắt đầu từ ngày hiệu lực và kết thúc tại ngày hết hạn đã xác định. Thời hạn giúp giới hạn khoảng thời gian tổ chức chấp nhận sai lệch so với chính sách, tiêu chuẩn hoặc yêu cầu kiểm soát. Nó tạo mốc để rà soát, hoàn tất biện pháp khắc phục, gia hạn có kiểm soát hoặc chấm dứt ngoại lệ.

Trong module **SECURITY_GOVERNANCE_RISK**, ngoại lệ rủi ro là cơ chế quản trị có điều kiện để xử lý trường hợp chưa thể đáp ứng một yêu cầu kiểm soát hoặc chính sách trong một phạm vi xác định. Ngoại lệ phải liên kết với rủi ro, chủ sở hữu, lý do, biện pháp bù đắp, người phê duyệt và kế hoạch đưa hoạt động trở lại trạng thái phù hợp. Thời hạn ngoại lệ là một phần quan trọng của quyết định này, giúp tổ chức tránh chấp nhận sai lệch vô thời hạn.

Một ngoại lệ được phê duyệt không có nghĩa rủi ro đã biến mất hoặc yêu cầu kiểm soát không còn cần thiết. Nó chỉ cho phép sai lệch trong phạm vi và khoảng thời gian được người có thẩm quyền chấp thuận, với điều kiện theo dõi và rà soát đã quy định.

## 1. Ngoại lệ rủi ro và thời hạn ngoại lệ là gì?

### 1.1. Ngoại lệ rủi ro (risk exception)

Ngoại lệ rủi ro là sự chấp thuận có kiểm soát cho phép một tài sản, hệ thống, quy trình, đơn vị hoặc hoạt động tạm thời không đáp ứng một yêu cầu đã ban hành. Yêu cầu có thể đến từ chính sách an toàn thông tin, tiêu chuẩn kỹ thuật, quy trình nội bộ, hợp đồng hoặc nghĩa vụ quản trị.

Ví dụ:

- Một hệ thống cũ chưa hỗ trợ MFA theo tiêu chuẩn chung.
- Một máy chủ chưa thể cài bản vá trong cửa sổ bảo trì do phụ thuộc ứng dụng.
- Một nhà cung cấp cần quyền truy cập tạm thời để xử lý sự cố.
- Một ứng dụng thử nghiệm cần dùng dữ liệu thật trong phạm vi giới hạn khi chưa có dữ liệu giả lập phù hợp.
- Một quy trình cần tạm thời dùng phương án thủ công trong khi hệ thống kiểm soát tự động được sửa chữa.

Ngoại lệ cần xác định chính xác yêu cầu nào được miễn hoặc điều chỉnh, phạm vi áp dụng, lý do, rủi ro phát sinh, biện pháp bù đắp và điều kiện kết thúc. Không nên dùng một ngoại lệ chung cho nhiều yêu cầu hoặc nhiều hệ thống khác nhau nếu mức phơi nhiễm, chủ sở hữu và điều kiện kiểm soát không giống nhau.

### 1.2. Thời hạn ngoại lệ

Thời hạn ngoại lệ là khoảng thời gian quyết định cho phép sai lệch còn hiệu lực. Hồ sơ nên có tối thiểu:

- **Ngày bắt đầu hiệu lực (effective date):** ngày ngoại lệ bắt đầu được phép áp dụng.
- **Ngày hết hạn (expiry date):** ngày cuối cùng ngoại lệ còn hiệu lực theo quyết định.
- **Thời lượng (duration):** khoảng thời gian giữa ngày bắt đầu và ngày hết hạn, tính theo quy tắc của tổ chức.
- **Ngày rà soát (review date):** các mốc kiểm tra trước khi hết hạn hoặc theo chu kỳ trong thời gian ngoại lệ.
- **Mốc hành động (milestone/due date):** thời hạn hoàn thành từng biện pháp bù đắp hoặc khắc phục.

Ngày hết hạn phải là một mốc cụ thể. Các cách ghi như “đến khi có ngân sách”, “đến khi nâng cấp xong” hoặc “cho đến khi có giải pháp” không đủ rõ nếu không kèm ngày giới hạn, chủ sở hữu và cơ chế cập nhật.

### 1.3. Ngoại lệ khác với chấp nhận rủi ro

Ngoại lệ và chấp nhận rủi ro có liên hệ nhưng không hoàn toàn giống nhau:

| Nội dung | Ngoại lệ rủi ro | Chấp nhận rủi ro |
| --- | --- | --- |
| Mục đích | Cho phép sai lệch có giới hạn so với một yêu cầu hoặc kiểm soát | Quyết định chấp nhận phần rủi ro còn lại |
| Trọng tâm | Yêu cầu nào chưa được đáp ứng, ở đâu và trong bao lâu | Rủi ro nào được chấp nhận, bởi ai và trong điều kiện nào |
| Điều kiện | Phạm vi, biện pháp bù đắp, thời hạn và kế hoạch khắc phục | Mức rủi ro, khẩu vị, thẩm quyền, thời hạn hoặc điều kiện rà soát |
| Kết thúc | Yêu cầu được đáp ứng, ngoại lệ hết hạn hoặc bị thu hồi | Rủi ro được xử lý, quyết định hết hiệu lực hoặc được xem xét lại |

Một ngoại lệ thường làm phát sinh hoặc duy trì rủi ro còn lại và có thể cần quyết định chấp nhận rủi ro theo thẩm quyền. Việc phê duyệt ngoại lệ không tự động thay thế hồ sơ chấp nhận rủi ro nếu quy trình yêu cầu riêng.

### 1.4. Ngoại lệ khác với miễn trừ vĩnh viễn

Ngoại lệ thường được thiết kế cho tình huống tạm thời. Nếu một yêu cầu không còn phù hợp lâu dài, tổ chức cần xem xét sửa đổi chính sách, tiêu chuẩn, kiến trúc hoặc thiết kế kiểm soát theo quy trình quản trị thay đổi. Không nên liên tục gia hạn một ngoại lệ để né tránh việc xem xét lại yêu cầu nền.

## 2. Vì sao ngoại lệ phải có thời hạn?

**Giới hạn thời gian phơi nhiễm.** Mỗi ngày một yêu cầu kiểm soát chưa được đáp ứng có thể duy trì một điểm yếu hoặc điều kiện rủi ro. Ngày hết hạn tạo giới hạn rõ ràng cho trạng thái sai lệch.

**Buộc kế hoạch khắc phục có mốc cụ thể.** Thời hạn giúp chuyển cam kết chung thành hành động có người phụ trách, nguồn lực và ngày hoàn thành.

**Tạo điểm kiểm tra trước khi hết hạn.** Người phê duyệt và chủ sở hữu có cơ hội xem lại rủi ro, hiệu lực kiểm soát bù đắp và tiến độ khắc phục.

**Ngăn ngoại lệ trở thành trạng thái mặc định.** Ngoại lệ không có ngày kết thúc dễ bị quên, đặc biệt khi hệ thống hoặc người phụ trách thay đổi.

**Hỗ trợ ưu tiên nguồn lực.** Các ngoại lệ sắp hết hạn hoặc kéo dài nhiều lần cho thấy nhu cầu đầu tư, thay thế hệ thống hoặc thay đổi quy trình.

**Bảo đảm trách nhiệm giải trình.** Ngày bắt đầu, ngày hết hạn, lịch rà soát và lịch sử gia hạn cho phép truy xuất ai đã chấp thuận sai lệch và trong điều kiện nào.

**Hỗ trợ kiểm toán.** Người đánh giá có thể kiểm tra ngoại lệ còn hiệu lực hay không, hành động đã hoàn tất chưa và tổ chức có xử lý khi hết hạn hay không.

Không phải mọi ngoại lệ đều có thể kết thúc ngay vào ngày dự kiến. Tuy nhiên, nếu không thể đáp ứng yêu cầu trước ngày hết hạn, tổ chức phải đánh giá lại và xin quyết định mới theo thẩm quyền. Ngoại lệ không tự động tiếp tục chỉ vì dự án bị trễ.

## 3. Nguyên tắc thiết lập thời hạn

Thời hạn cần phù hợp với mức rủi ro, tính chất sai lệch, khả năng khắc phục và giới hạn do chính sách hoặc nghĩa vụ áp dụng quy định.

### 3.1. Có ngày bắt đầu và ngày hết hạn rõ ràng

Quyết định cần nêu ngày hiệu lực và ngày hết hạn. Nếu ngày hiệu lực phụ thuộc một điều kiện, chẳng hạn hoàn thành kiểm tra cấu hình hoặc phê duyệt của chủ sở hữu dữ liệu, điều kiện đó phải được xác minh trước khi ngoại lệ bắt đầu có hiệu lực.

Không nên phê duyệt một ngoại lệ có hiệu lực hồi tố một cách tùy tiện. Nếu trường hợp khẩn cấp buộc phải hành động trước khi hoàn tất thủ tục, cần ghi rõ thời điểm phát sinh, người ra quyết định khẩn cấp, căn cứ và thời hạn hoàn thiện phê duyệt chính thức.

### 3.2. Chỉ cấp thời hạn cần thiết

Thời hạn nên dựa trên thời gian thực tế cần để khắc phục hoặc thay đổi hoạt động, có tính đến các phụ thuộc và mốc kiểm chứng. Không nên chọn thời hạn dài chỉ để giảm số lần xin gia hạn.

Ví dụ, nếu một bản vá cần kiểm thử trong hai tuần và có cửa sổ triển khai đã xác nhận trong tuần thứ ba, ngoại lệ có thể được giới hạn đến ngày hoàn tất triển khai và xác minh, cộng một khoảng dự phòng hợp lý theo chính sách. Nếu dự án thay thế hệ thống cần sáu tháng, tổ chức cần cân nhắc liệu có thể giảm phạm vi phơi nhiễm hoặc chia thành các giai đoạn để rút ngắn ngoại lệ.

### 3.3. Tuân thủ thời hạn tối đa

Chính sách hoặc quy trình nội bộ có thể quy định thời hạn tối đa theo loại ngoại lệ hoặc mức rủi ro. Người đề xuất không được tự đặt thời hạn vượt giới hạn đó. Nếu cần thời gian dài hơn, phải dùng cơ chế phê duyệt cấp cao hơn hoặc xử lý theo quy trình sửa đổi chính sách nếu phù hợp.

Các mốc thời gian trong bài học chỉ là ví dụ thiết kế. Tổ chức phải xác định thời hạn tối đa theo khẩu vị rủi ro, nghĩa vụ, mức độ trọng yếu và năng lực kiểm soát của mình.

### 3.4. Thời hạn phải tương xứng với rủi ro

Các yếu tố cần xem xét:

- Mức residual risk hiện tại và mức độ vượt khẩu vị.
- Độ nhạy cảm của dữ liệu và mức trọng yếu của dịch vụ.
- Khả năng khai thác điểm yếu và mức độ hoạt động của mối đe dọa.
- Phạm vi tài sản, người dùng, địa điểm và nhà cung cấp.
- Hiệu lực và độ tin cậy của kiểm soát bù đắp.
- Khả năng phát hiện, cô lập và phục hồi.
- Thời gian cần để khắc phục và các phụ thuộc.
- Nghĩa vụ pháp lý, hợp đồng hoặc tiêu chuẩn bắt buộc.

Ngoại lệ liên quan đến dữ liệu nhạy cảm hoặc dịch vụ trọng yếu thường cần thời hạn ngắn hơn, rà soát thường xuyên hơn và biện pháp bù đắp mạnh hơn. Nếu rủi ro vượt ngưỡng không được phép chấp nhận, không thể dùng thời hạn dài để hợp thức hóa sai lệch.

### 3.5. Có mốc rà soát trong thời hạn

Không nên đợi đến ngày hết hạn mới xem xét ngoại lệ. Với thời hạn dài hoặc rủi ro đáng kể, cần có các mốc rà soát trung gian để xác nhận:

- Ngoại lệ vẫn cần thiết.
- Phạm vi chưa mở rộng ngoài phê duyệt.
- Kiểm soát bù đắp vẫn hoạt động.
- Kế hoạch khắc phục vẫn khả thi.
- Rủi ro còn lại chưa vượt ngưỡng mới.
- Không có sự kiện khiến ngoại lệ phải bị thu hồi sớm.

## 4. Phân biệt các mốc ngày trong hồ sơ ngoại lệ

Một hồ sơ ngoại lệ cần phân biệt thời điểm đề xuất, phê duyệt, hiệu lực, rà soát và hết hạn. Dùng một trường “ngày ngoại lệ” duy nhất dễ làm sai lịch sử.

| Trường | Ý nghĩa |
| --- | --- |
| Request date | Ngày đơn vị gửi yêu cầu |
| Identified date | Ngày sai lệch hoặc rủi ro được nhận diện |
| Approval date | Ngày người có thẩm quyền phê duyệt |
| Effective date | Ngày ngoại lệ bắt đầu có hiệu lực |
| Expiry date | Ngày ngoại lệ hết hiệu lực |
| Review date(s) | Các mốc rà soát trong thời hạn |
| Action due date(s) | Hạn hoàn thành từng biện pháp bù đắp hoặc khắc phục |
| Renewal request date | Ngày gửi yêu cầu gia hạn |
| Renewal decision date | Ngày quyết định gia hạn hoặc từ chối |
| Closure date | Ngày ngoại lệ được đóng sau khi xác minh điều kiện kết thúc |

### 4.1. Ví dụ dòng thời gian

Một đơn vị đề nghị tạm thời sử dụng máy chủ chưa đáp ứng tiêu chuẩn vá lỗi:

| Mốc | Ngày minh họa | Ý nghĩa |
| --- | --- | --- |
| Request date | 01/04/2026 | Đơn vị gửi đề nghị |
| Approval date | 03/04/2026 | Người có thẩm quyền chấp thuận |
| Effective date | 05/04/2026 | Bắt đầu áp dụng ngoại lệ sau khi cô lập mạng |
| First review | 19/04/2026 | Kiểm tra kiểm soát bù đắp |
| Action due date | 30/04/2026 | Hạn hoàn tất kiểm thử bản vá |
| Expiry date | 05/05/2026 | Ngoại lệ hết hiệu lực |
| Closure date | 04/05/2026 | Xác minh bản vá, đóng ngoại lệ trước hạn |

Các ngày chỉ minh họa. Ngày phê duyệt có thể khác ngày hiệu lực; ngoại lệ không nên được sử dụng trước khi đáp ứng điều kiện hiệu lực đã nêu.

### 4.2. Ngày hết hạn không phải hạn hành động duy nhất

Một ngoại lệ có thể có nhiều hành động: triển khai kiểm soát tạm thời, kiểm thử, mua sắm, chuyển đổi và xác minh. Mỗi hành động cần có owner và due date riêng. Ngày hết hạn là giới hạn của quyết định ngoại lệ, không thay thế lịch hành động.

Nếu hành động quan trọng có hạn muộn hơn ngày hết hạn, kế hoạch đang mâu thuẫn và cần được sửa trước khi phê duyệt.

## 5. Cách xác định thời hạn ngoại lệ

Một phương pháp thực hành có thể gồm các bước:

1. Xác định yêu cầu đang bị sai lệch và lý do chưa thể đáp ứng.
2. Xác định tài sản, dịch vụ, dữ liệu và phạm vi áp dụng.
3. Đánh giá inherent risk và residual risk hiện tại.
4. Xác định kiểm soát bù đắp có thể triển khai ngay.
5. Lập kế hoạch khắc phục với các mốc kiểm chứng.
6. Ước lượng thời gian cần thiết cho từng phụ thuộc.
7. Kiểm tra thời hạn tối đa và yêu cầu bắt buộc.
8. Chọn ngày hết hạn sớm nhất có thể đáp ứng kế hoạch và giới hạn rủi ro.
9. Đặt các mốc rà soát trung gian và điều kiện thu hồi sớm.
10. Trình đúng cấp có thẩm quyền và ghi nhận quyết định.

### 5.1. Dựa trên kế hoạch khắc phục

Thời hạn nên gắn với kế hoạch có thể kiểm chứng. Ví dụ, “cần ba tháng để nâng cấp” cần được phân rã thành:

- Hoàn tất thiết kế và đánh giá phụ thuộc.
- Phê duyệt ngân sách và đặt hàng.
- Kiểm thử trong môi trường phù hợp.
- Triển khai theo cửa sổ thay đổi.
- Xác minh kiểm soát và dữ liệu.
- Thu hồi ngoại lệ và cập nhật hồ sơ.

Nếu kế hoạch không có mốc, nguồn lực hoặc người chịu trách nhiệm, ngày hết hạn chỉ là dự đoán. Người phê duyệt cần yêu cầu làm rõ trước khi chấp thuận.

### 5.2. Dùng mốc kiểm soát tạm thời

Nếu chưa thể khắc phục ngay, tổ chức cần xem xét biện pháp bù đắp có thể giảm rủi ro trong thời gian ngoại lệ. Ví dụ:

- Cô lập hệ thống khỏi mạng công cộng.
- Chỉ cho phép truy cập qua jump host có MFA.
- Giới hạn địa chỉ nguồn và thời gian truy cập.
- Giảm quyền và yêu cầu phê duyệt hai người.
- Tăng cường giám sát và rà soát nhật ký.
- Sao lưu độc lập và kiểm thử khôi phục.
- Hạn chế dữ liệu hoặc ngừng xử lý loại dữ liệu nhạy cảm.

Các biện pháp này phải được triển khai và xác minh trước hoặc tại thời điểm ngoại lệ có hiệu lực, tùy điều kiện phê duyệt. Không nên tính một biện pháp mới chỉ đang nằm trong kế hoạch là kiểm soát đang hoạt động.

### 5.3. Chọn ngày hết hạn theo giới hạn nghiêm ngặt nhất

Ngày hết hạn cần đáp ứng đồng thời:

- Thời hạn tối đa theo chính sách.
- Thời hạn theo nghĩa vụ pháp lý hoặc hợp đồng nếu có.
- Thời gian kế hoạch khắc phục có thể hoàn tất.
- Mức rủi ro còn lại và giới hạn khẩu vị.
- Khả năng duy trì kiểm soát bù đắp.

Nếu các yêu cầu dẫn đến các ngày khác nhau, tổ chức cần tuân theo giới hạn chặt chẽ hơn hoặc chuyển cấp để quyết định phương án hợp lệ. Không được chọn ngày dài nhất chỉ vì thuận tiện.

## 6. Ví dụ chu kỳ và thời hạn theo mức độ

Tổ chức có thể xây dựng khung thời hạn tham khảo theo mức rủi ro và loại sai lệch. Bảng sau chỉ minh họa cách thiết kế chính sách:

| Mức residual risk | Thời hạn ban đầu tham khảo | Rà soát trong kỳ | Điều kiện |
| --- | --- | --- | --- |
| Rất cao/Critical | Không cấp ngoại lệ thông thường; chỉ xem xét cơ chế khẩn cấp nếu được phép | Liên tục hoặc theo mốc rất ngắn | Phải có kiểm soát mạnh, phạm vi tối thiểu và phê duyệt cấp cao |
| Cao | Thời hạn ngắn, ví dụ tối đa 30 ngày | Ít nhất hằng tuần hoặc theo trigger | Có kế hoạch khắc phục ưu tiên và kiểm soát bù đắp được xác minh |
| Trung bình | Ví dụ tối đa 90 ngày | Hằng tháng | Có owner, mốc hành động và đánh giá lại trước hạn |
| Thấp | Ví dụ tối đa 180 ngày nếu chính sách cho phép | Theo chu kỳ phù hợp | Có lý do, kế hoạch và không vi phạm yêu cầu bắt buộc |

Không sử dụng bảng ví dụ này như một giới hạn chung cho mọi tổ chức. Chính sách nội bộ phải định nghĩa thời hạn tối đa, ngoại lệ khẩn cấp, cấp phê duyệt và chu kỳ rà soát phù hợp với bối cảnh.

### 6.1. Rủi ro cao không thể được xử lý bằng cách đặt thời hạn dài

Nếu residual risk vượt khẩu vị hoặc vượt giới hạn không được phép chấp nhận, tổ chức cần giảm phơi nhiễm, dừng hoạt động hoặc xử lý theo cơ chế khẩn cấp có thẩm quyền. Một ngoại lệ 30 ngày không tự động hợp lệ chỉ vì thời gian ngắn; phải có căn cứ rằng hoạt động được phép tiếp tục trong điều kiện kiểm soát đã xác định.

### 6.2. Ngoại lệ dài hạn cần xem xét lại yêu cầu nền

Nếu cùng một yêu cầu được miễn liên tục trong nhiều kỳ, tổ chức cần hỏi:

- Hệ thống có nên được thay thế hoặc nâng cấp?
- Tiêu chuẩn có không phù hợp với công nghệ hoặc mô hình hoạt động?
- Có kiểm soát thay thế bền vững nào đáp ứng mục tiêu bảo vệ?
- Có cần sửa chính sách qua quy trình phê duyệt chính thức?
- Có cần ngừng hoạt động hoặc giảm phạm vi?

Gia hạn lặp lại không nên trở thành cách sửa chính sách không chính thức.

## 7. Kiểm soát bù đắp trong thời hạn ngoại lệ

Kiểm soát bù đắp là biện pháp thay thế hoặc bổ sung nhằm giảm rủi ro trong khi yêu cầu chính chưa được đáp ứng. Kiểm soát bù đắp cần có mục tiêu, phạm vi, owner, bằng chứng và thời hạn.

### 7.1. Tiêu chí đánh giá kiểm soát bù đắp

- Có xử lý đúng nguyên nhân hoặc đường diễn biến của kịch bản không?
- Có giới hạn phạm vi tài sản, người dùng, dữ liệu hoặc kết nối không?
- Có thể triển khai ngay và duy trì trong suốt thời hạn không?
- Có bằng chứng về cấu hình và hiệu lực vận hành không?
- Có phụ thuộc hoặc điểm lỗi chung với kiểm soát khác không?
- Có cảnh báo khi kiểm soát mất hiệu lực không?
- Có người chịu trách nhiệm theo dõi và phản ứng không?

### 7.2. Ví dụ kiểm soát bù đắp cho hệ thống cũ

Một máy chủ chưa thể áp dụng bản vá do ứng dụng phụ thuộc phiên bản cũ. Các biện pháp tạm thời có thể gồm:

| Biện pháp | Mục tiêu | Bằng chứng |
| --- | --- | --- |
| Cô lập khỏi Internet | Giảm bề mặt tấn công | Luật firewall, kết quả kiểm tra kết nối |
| Chỉ truy cập qua jump host | Kiểm soát điểm truy cập | Cấu hình, nhật ký phiên và danh sách người được phép |
| MFA cho quản trị | Giảm nguy cơ chiếm tài khoản | Báo cáo bao phủ MFA và kiểm tra đăng nhập |
| Giới hạn quyền | Giảm khả năng thay đổi hoặc đọc dữ liệu | Danh sách quyền, xác nhận chủ sở hữu |
| Giám sát tăng cường | Phát hiện hành vi bất thường | Cảnh báo, truy vấn và hồ sơ xử lý |
| Sao lưu độc lập | Giảm hậu quả khi hệ thống bị phá hoại | Nhật ký và kết quả kiểm thử khôi phục |

Kiểm soát bù đắp không nhất thiết tương đương hoàn toàn với yêu cầu gốc. Người phê duyệt cần hiểu phần rủi ro còn lại và lý do biện pháp được xem là đủ trong khoảng thời gian xác định.

### 7.3. Kiểm tra kiểm soát bù đắp trong suốt kỳ

Một kiểm soát bù đắp được xác minh lúc bắt đầu vẫn có thể bị thay đổi hoặc mất hiệu lực. Cần đặt tần suất kiểm tra, cảnh báo và người tiếp nhận. Nếu firewall bị thay đổi, jump host mất MFA hoặc nhật ký không còn được thu thập, ngoại lệ có thể phải bị thu hồi trước ngày hết hạn.

## 8. Phê duyệt thời hạn và thẩm quyền

Thời hạn ngoại lệ là một phần của quyết định phê duyệt. Người đề xuất không được tự xác định thời hạn rồi xem đó là quyết định cuối cùng.

### 8.1. Nội dung trình phê duyệt

Hồ sơ đề nghị cần có:

- Yêu cầu hoặc kiểm soát đang xin ngoại lệ.
- Lý do và bằng chứng chưa thể đáp ứng.
- Tài sản, dịch vụ, dữ liệu và phạm vi áp dụng.
- Mô tả kịch bản rủi ro và mức residual risk.
- Kiểm soát hiện có và kiểm soát bù đắp.
- Ngày bắt đầu, ngày hết hạn và thời lượng đề nghị.
- Kế hoạch khắc phục, owner và các mốc hành động.
- Lịch review trong thời hạn.
- Điều kiện thu hồi sớm và phương án nếu hết hạn chưa khắc phục.
- Chủ sở hữu rủi ro và chủ sở hữu kiểm soát.
- Cấp phê duyệt cần thiết theo ma trận thẩm quyền.

### 8.2. Phân cấp phê duyệt

Tổ chức có thể phân cấp theo residual risk, mức trọng yếu, loại dữ liệu, phạm vi và thời hạn. Ví dụ:

| Trường hợp | Cấp xem xét có thể áp dụng |
| --- | --- |
| Ngoại lệ rủi ro thấp, phạm vi hẹp, thời hạn ngắn | Quản lý đơn vị và chủ sở hữu kiểm soát theo phân quyền |
| Ngoại lệ mức trung bình hoặc ảnh hưởng nhiều đơn vị | CISO/GRC và lãnh đạo đơn vị liên quan |
| Ngoại lệ mức cao, dữ liệu nhạy cảm hoặc dịch vụ trọng yếu | Ủy ban rủi ro/an toàn thông tin hoặc lãnh đạo được ủy quyền |
| Ngoại lệ vượt khẩu vị, liên quan nghĩa vụ hoặc mức nghiêm trọng | Cấp quản trị có thẩm quyền; có thể không được phép chấp nhận |

Đây là ví dụ về cách phân tầng. Ma trận phê duyệt thực tế phải dựa trên điều lệ, phân quyền và yêu cầu áp dụng của tổ chức.

### 8.3. Người phê duyệt phải hiểu điều gì?

Người phê duyệt cần hiểu:

- Sai lệch nào đang được cho phép?
- Rủi ro nào được tạo ra hoặc duy trì?
- Vì sao chưa thể đáp ứng yêu cầu?
- Kiểm soát bù đắp có hiệu lực đến đâu?
- Thời hạn có đủ ngắn và khả thi không?
- Điều gì xảy ra nếu kế hoạch trễ?
- Ai chịu trách nhiệm và khi nào phải báo cáo lại?

Việc ký duyệt mà không xem xét phạm vi, residual risk và ngày hết hạn sẽ làm suy yếu trách nhiệm quản trị.

## 9. Theo dõi trong thời hạn ngoại lệ

Sau khi phê duyệt, ngoại lệ cần được đưa vào danh sách theo dõi tập trung. Chủ sở hữu rủi ro và đầu mối GRC cần bảo đảm các mốc và điều kiện được thực hiện.

### 9.1. Các hoạt động theo dõi

- Xác nhận điều kiện trước khi ngoại lệ có hiệu lực.
- Theo dõi các biện pháp bù đắp và kết quả kiểm tra.
- Theo dõi tiến độ từng hành động khắc phục.
- Rà soát sự kiện mới có thể làm tăng residual risk.
- Nhắc chủ sở hữu trước các mốc review và expiry.
- Kiểm tra phạm vi ngoại lệ có bị mở rộng ngoài phê duyệt không.
- Chuẩn bị hồ sơ đóng hoặc gia hạn trước ngày hết hạn.
- Chuyển cấp khi có vi phạm điều kiện hoặc hành động quá hạn trọng yếu.

### 9.2. Lịch nhắc việc

Một lịch nhắc minh họa:

| Thời điểm | Hành động |
| --- | --- |
| Khi phê duyệt | Gửi quyết định, owner, điều kiện và lịch |
| Trước hạn 30 ngày | Kiểm tra tiến độ khắc phục và khả năng hoàn tất |
| Trước hạn 14 ngày | Yêu cầu bằng chứng đóng hoặc hồ sơ gia hạn |
| Trước hạn 7 ngày | Chuyển cấp nếu chưa có phương án được phê duyệt |
| Ngày hết hạn | Tự động chuyển trạng thái hết hạn và kích hoạt quy trình xử lý |
| Sau hạn | Xác minh hoạt động đã dừng, yêu cầu đã đáp ứng hoặc quyết định mới đã được phê duyệt |

Các mốc nhắc là ví dụ, cần điều chỉnh theo thời hạn và mức độ rủi ro. Với ngoại lệ ngắn hoặc rủi ro cao, cần nhắc sớm hơn và theo dõi thường xuyên hơn.

### 9.3. Theo dõi trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| Draft | Đang chuẩn bị yêu cầu |
| Submitted | Đã gửi để xem xét |
| Under review | Đang đánh giá rủi ro và thẩm quyền |
| Approved - pending conditions | Đã chấp thuận nhưng điều kiện hiệu lực chưa hoàn tất |
| Active | Đang có hiệu lực |
| Review due | Đến hạn rà soát |
| Renewal requested | Đã gửi đề nghị gia hạn |
| Expired | Đã hết hạn |
| Revoked | Bị thu hồi trước hạn |
| Closed | Đã xác minh điều kiện kết thúc và đóng hồ sơ |
| Rejected | Không được chấp thuận |

Trạng thái cần phản ánh sự kiện thực tế. Ngoại lệ đã hết hạn không được giữ trạng thái Active chỉ vì hệ thống chưa cập nhật.

## 10. Gia hạn ngoại lệ

Gia hạn là một quyết định mới về việc tiếp tục cho phép sai lệch sau ngày hết hạn ban đầu. Không nên xem gia hạn là thao tác hành chính tự động.

### 10.1. Khi nào có thể xem xét gia hạn?

Gia hạn có thể được xem xét khi:

- Kế hoạch khắc phục vẫn đang tiến triển và có lý do khách quan cho việc chậm.
- Phạm vi và mục đích ngoại lệ vẫn cần thiết.
- Residual risk đã được đánh giá lại và vẫn có thể quản lý theo thẩm quyền.
- Kiểm soát bù đắp vẫn hoạt động và có bằng chứng.
- Có kế hoạch cập nhật với nguồn lực, owner và mốc khả thi.
- Không có nghĩa vụ hoặc giới hạn cấm tiếp tục ngoại lệ.

Gia hạn không phù hợp nếu kiểm soát bù đắp đã thất bại, rủi ro vượt ngưỡng không được chấp nhận, đơn vị không có kế hoạch khắc phục đáng tin hoặc sai lệch không còn cần thiết.

### 10.2. Hồ sơ gia hạn

Đề nghị gia hạn cần nêu:

- Mã ngoại lệ và ngày hết hạn hiện tại.
- Lý do chưa hoàn tất khắc phục.
- Tiến độ và bằng chứng đã thực hiện.
- Rủi ro và residual risk cập nhật.
- Hiệu lực kiểm soát bù đắp trong kỳ vừa qua.
- Sự cố, trigger hoặc thay đổi mới.
- Thời hạn gia hạn đề nghị và căn cứ.
- Kế hoạch hành động sửa đổi.
- Người chịu trách nhiệm và cấp phê duyệt.
- Điều kiện bổ sung hoặc giới hạn mới.

Không nên chỉ ghi “dự án chậm” làm lý do. Cần mô tả nguyên nhân, tác động, phương án giảm rủi ro trong thời gian bổ sung và ngày kết thúc có thể kiểm chứng.

### 10.3. Giới hạn gia hạn lặp lại

Chính sách có thể giới hạn số lần hoặc tổng thời gian gia hạn. Nếu ngoại lệ được gia hạn nhiều lần, cần chuyển cấp để xem xét nguyên nhân gốc và quyết định dài hạn:

- Thiếu ngân sách hoặc ưu tiên?
- Phụ thuộc nhà cung cấp?
- Kế hoạch kỹ thuật không khả thi?
- Yêu cầu gốc không còn phù hợp?
- Chủ sở hữu không thực hiện trách nhiệm?
- Mức residual risk có thể không còn được chấp nhận?

Gia hạn lặp lại không nên tự động làm tăng thời hạn tối đa. Mỗi lần gia hạn phải có đánh giá, phê duyệt và lịch sử riêng.

### 10.4. Không hồi tố gia hạn để che khoảng trống

Nếu ngoại lệ đã hết hạn mà chưa có quyết định gia hạn hợp lệ, không được âm thầm sửa ngày hết hạn cũ. Cần ghi nhận khoảng thời gian không có phê duyệt, đánh giá hoạt động trong giai đoạn đó và chuyển cấp theo quy trình. Quyết định mới chỉ có hiệu lực theo ngày được phê duyệt hoặc ngày hiệu lực được phép, không xóa lịch sử hết hạn.

## 11. Xử lý khi ngoại lệ hết hạn

Ngày hết hạn là điểm quyết định. Tổ chức cần xác định trước điều gì sẽ xảy ra nếu yêu cầu chưa được đáp ứng.

### 11.1. Các kết quả có thể xảy ra

1. **Đóng ngoại lệ:** yêu cầu gốc đã được đáp ứng và bằng chứng được xác minh.
2. **Chuyển sang trạng thái tuân thủ thay thế:** kiểm soát khác được phê duyệt chính thức đáp ứng mục tiêu bảo vệ và hồ sơ yêu cầu được cập nhật theo quy trình.
3. **Gia hạn hợp lệ:** có quyết định mới trước khi ngoại lệ hết hạn hoặc theo cơ chế được phép.
4. **Thu hồi và dừng hoạt động:** ngoại lệ hết hạn hoặc điều kiện không còn đáp ứng, hoạt động phải dừng hoặc bị hạn chế.
5. **Chuyển cấp khẩn cấp:** nếu hoạt động không thể dừng ngay, cần áp dụng quy trình khẩn cấp được phê duyệt, giới hạn phạm vi và ghi nhận trách nhiệm.

Không nên để hệ thống hoặc đơn vị nghiệp vụ tự tiếp tục hoạt động sau ngày hết hạn mà không có quyết định hợp lệ.

### 11.2. Điều kiện đóng

Ngoại lệ chỉ nên được đóng khi:

- Yêu cầu gốc đã được đáp ứng hoặc có giải pháp thay thế được phê duyệt chính thức.
- Phạm vi tài sản đã được kiểm tra.
- Kiểm soát mới đã triển khai và có bằng chứng hiệu lực.
- Các hành động còn mở đã được hoàn thành hoặc chuyển thành kế hoạch khác có thẩm quyền.
- Residual risk được đánh giá lại.
- Người có trách nhiệm xác nhận việc đóng.
- Hồ sơ và lịch sử được lưu đầy đủ.

Việc đóng ticket triển khai không tự động đồng nghĩa ngoại lệ đã được đóng. Cần xác minh mục tiêu kiểm soát đã đạt.

### 11.3. Khi điều kiện bị vi phạm trước ngày hết hạn

Ngoại lệ có thể bị thu hồi sớm nếu:

- Kiểm soát bù đắp mất hiệu lực.
- Phạm vi sử dụng vượt quá phê duyệt.
- Có sự cố hoặc dấu hiệu khai thác liên quan.
- Mức rủi ro vượt ngưỡng.
- Thông tin ban đầu không chính xác hoặc có gian dối.
- Chủ sở hữu không thực hiện nghĩa vụ theo dõi.
- Nghĩa vụ hoặc chính sách thay đổi khiến ngoại lệ không còn được phép.

Quyết định cần nêu rõ người có quyền thu hồi, cách thông báo, hành động dừng hoặc hạn chế và cách cập nhật risk register.

## 12. Quy trình quản lý thời hạn ngoại lệ

Một quy trình đầu cuối có thể được mô tả như sau:

\`\`\`mermaid
flowchart TD
    A[Đơn vị nhận diện sai lệch] --> B[Đề nghị ngoại lệ và mô tả phạm vi]
    B --> C[Đánh giá rủi ro và kiểm soát bù đắp]
    C --> D[Xác định thời hạn, review và kế hoạch khắc phục]
    D --> E{Đúng thẩm quyền và được chấp thuận?}
    E -->|Không| F[Từ chối hoặc yêu cầu điều chỉnh]
    E -->|Có| G[Hoàn tất điều kiện hiệu lực]
    G --> H[Theo dõi trong thời hạn]
    H --> I{Có trigger hoặc vi phạm?}
    I -->|Có| J[Rà soát sớm, thu hồi hoặc chuyển cấp]
    I -->|Không| K{Sắp hết hạn?}
    K -->|Chưa| H
    K -->|Rồi| L{Yêu cầu đã đáp ứng?}
    L -->|Có| M[Xác minh và đóng ngoại lệ]
    L -->|Chưa| N[Đánh giá gia hạn hoặc dừng hoạt động]
    N --> O{Gia hạn được phê duyệt?}
    O -->|Có| P[Cập nhật quyết định và thời hạn mới]
    P --> H
    O -->|Không| Q[Hết hạn, thu hồi và xử lý sai lệch]
\`\`\`

Quy trình cần liên kết với quản lý rủi ro, quản lý thay đổi, quản lý lỗ hổng, quản lý nhà cung cấp, quản lý chính sách và ứng phó sự cố.

## 13. Thiết kế hồ sơ và trường dữ liệu ngoại lệ

Một sổ theo dõi ngoại lệ nên có đủ thông tin để xác định phạm vi, thời hạn, trạng thái và trách nhiệm.

| Trường | Nội dung |
| --- | --- |
| Exception ID | Mã định danh duy nhất |
| Yêu cầu bị ngoại lệ | Chính sách, tiêu chuẩn, điều khoản hoặc kiểm soát |
| Lý do | Nguyên nhân chưa thể đáp ứng |
| Phạm vi | Hệ thống, tài sản, dữ liệu, đơn vị, người dùng và địa điểm |
| Risk ID | Mã rủi ro liên quan |
| Inherent/residual risk | Mức rủi ro và căn cứ |
| Compensating controls | Biện pháp bù đắp, owner và bằng chứng |
| Request date | Ngày gửi yêu cầu |
| Approval date | Ngày phê duyệt |
| Effective date | Ngày bắt đầu hiệu lực |
| Expiry date | Ngày hết hạn |
| Duration | Thời lượng theo quy tắc |
| Review schedule | Các mốc rà soát |
| Action plan | Hành động, owner và due date |
| Risk owner | Người chịu trách nhiệm rủi ro |
| Control owner | Người chịu trách nhiệm kiểm soát |
| Approver | Người/cơ quan phê duyệt |
| Status | Trạng thái ngoại lệ |
| Renewal history | Các lần đề nghị và quyết định gia hạn |
| Closure/revocation | Ngày, lý do và bằng chứng đóng/thu hồi |
| Evidence references | Liên kết đến tài liệu và hồ sơ liên quan |

### 13.1. Quy tắc kiểm tra dữ liệu

Hệ thống có thể kiểm tra:

- Expiry date phải có với ngoại lệ đã được phê duyệt.
- Expiry date phải sau effective date.
- Duration phải phù hợp với hai mốc ngày và quy tắc tính.
- Review date không được sau expiry date nếu chính sách yêu cầu review trước khi hết hạn.
- Action due date phải phù hợp với kế hoạch và không vượt expiry date nếu hành động là điều kiện kết thúc.
- Ngoại lệ Active phải có owner, approver và kiểm soát bù đắp.
- Gia hạn phải có quyết định, người phê duyệt và ngày hết hạn mới.
- Ngoại lệ hết hạn phải chuyển trạng thái và kích hoạt hành động.
- Mọi thay đổi ngày phải lưu audit trail.

Các quy tắc có thể có ngoại lệ theo chính sách, nhưng cần được định nghĩa và phê duyệt. Không nên cho phép người dùng tự kéo dài expiry date mà không tạo quyết định mới.

### 13.2. Cách tính thời lượng

Thời lượng có thể được tính theo ngày lịch hoặc ngày làm việc. Tổ chức cần quy định:

- Ngày hiệu lực có được tính là ngày đầu tiên không?
- Ngày hết hạn có còn hiệu lực đến hết ngày hay hết hiệu lực từ đầu ngày?
- Sử dụng múi giờ nào?
- Khi hết hạn vào ngày nghỉ, có được chuyển sang ngày làm việc tiếp theo không?
- Có cho phép thời hạn theo giờ đối với ngoại lệ khẩn cấp không?

Đối với kiểm soát an toàn thông tin, không nên mặc định chuyển ngày hết hạn sang ngày làm việc tiếp theo nếu điều đó làm kéo dài phơi nhiễm ngoài quyết định. Quy tắc phải được phê duyệt và hệ thống cần hiển thị thời điểm chính xác.

## 14. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Người đề xuất | Nêu sai lệch, lý do, phạm vi, thời hạn và kế hoạch khắc phục |
| Chủ sở hữu rủi ro | Chịu trách nhiệm về kịch bản, residual risk, theo dõi và đề xuất kết thúc/gia hạn |
| Chủ sở hữu kiểm soát | Xác định kiểm soát bù đắp, duy trì và cung cấp bằng chứng |
| Chủ sở hữu tài sản/dịch vụ | Xác nhận phạm vi, phụ thuộc và tác động hoạt động |
| Chức năng GRC | Quản lý quy trình, lịch, nhắc việc, báo cáo và kiểm tra hồ sơ |
| CISO/an toàn thông tin | Tư vấn mức rủi ro, kiểm soát và điều kiện bảo vệ |
| Pháp chế/tuân thủ | Xác nhận nghĩa vụ và giới hạn không được miễn trừ |
| Người/cơ quan phê duyệt | Quyết định phạm vi, thời hạn, điều kiện và gia hạn theo thẩm quyền |
| Quản lý đơn vị | Bảo đảm nguồn lực và xử lý khi hành động trễ |
| Kiểm toán nội bộ | Đánh giá độc lập tính tuân thủ, hiệu lực và khả năng truy xuất |

Người đề xuất không nên tự phê duyệt ngoại lệ của chính mình nếu quy định yêu cầu phân tách nhiệm vụ. Chủ sở hữu rủi ro chịu trách nhiệm theo dõi, nhưng người phê duyệt phải là cấp có thẩm quyền theo ma trận phân quyền.

## 15. Chỉ số theo dõi thời hạn ngoại lệ

Một số chỉ số có thể giúp lãnh đạo hiểu mức độ phụ thuộc vào ngoại lệ:

| Chỉ số | Ý nghĩa | Câu hỏi quản trị |
| --- | --- | --- |
| Active exceptions | Số ngoại lệ đang có hiệu lực | Tổ chức đang cho phép bao nhiêu sai lệch? |
| Exceptions by risk level | Số ngoại lệ theo mức residual risk | Mức phơi nhiễm tập trung ở đâu? |
| Expiring soon | Số ngoại lệ sắp hết hạn | Cần chuẩn bị đóng hoặc gia hạn trường hợp nào? |
| Expired but active | Số ngoại lệ đã hết hạn nhưng hoạt động chưa được xử lý | Có sai lệch không được phê duyệt đang tồn tại không? |
| Average/median duration | Thời lượng ngoại lệ trung bình/trung vị | Ngoại lệ thường kéo dài bao lâu? |
| Renewal rate | Tỷ lệ ngoại lệ được gia hạn | Kế hoạch khắc phục có thực tế không? |
| Repeated renewals | Số ngoại lệ gia hạn nhiều lần | Có vấn đề cấu trúc hoặc thiếu đầu tư không? |
| On-time closure rate | Tỷ lệ đóng trước hoặc đúng ngày hết hạn | Tổ chức có hoàn thành kế hoạch không? |
| Compensating control failure | Số lần kiểm soát bù đắp thất bại | Ngoại lệ có đang mất điều kiện an toàn không? |
| Exception age | Thời gian từ ngày mở đến ngày tham chiếu | Ngoại lệ nào tồn tại lâu và cần chuyển cấp? |

Chỉ số cần có định nghĩa, mẫu số, kỳ báo cáo và nguồn dữ liệu. Không nên dùng tỷ lệ gia hạn thấp làm mục tiêu duy nhất; một số gia hạn có thể hợp lý nếu có căn cứ, trong khi một ngoại lệ không được gia hạn nhưng vẫn hoạt động sau khi hết hạn là dấu hiệu quản trị nghiêm trọng.

### 15.1. Phân tích ngoại lệ kéo dài

Khi ngoại lệ được gia hạn nhiều lần, cần phân tích theo:

- Loại yêu cầu bị ngoại lệ.
- Hệ thống, dịch vụ và chủ sở hữu.
- Nguyên nhân chậm khắc phục.
- Mức residual risk và thời gian phơi nhiễm.
- Chi phí duy trì biện pháp bù đắp.
- Phương án thay thế hoặc thay đổi kiến trúc.
- Quyết định đầu tư và người chịu trách nhiệm.

Kết quả có thể giúp tổ chức xác định nơi cần đầu tư để loại bỏ nguyên nhân lặp lại thay vì tiếp tục xử lý từng ngoại lệ riêng lẻ.

## 16. Tình huống thực tế: gia hạn ngoại lệ cho hệ thống chưa hỗ trợ MFA

Một hệ thống quản lý kho cũ dùng tài khoản quản trị cục bộ và chưa hỗ trợ MFA. Nhà cung cấp xác nhận phiên bản hiện tại chỉ có thể nâng cấp sau khi hoàn tất kiểm thử tương thích với thiết bị kho. Hệ thống đang xử lý dữ liệu vận hành quan trọng và được truy cập từ mạng nội bộ.

**Bước 1 — Gửi yêu cầu.** Chủ sở hữu hệ thống đề nghị ngoại lệ trong 60 ngày, nêu rõ yêu cầu MFA chưa đáp ứng, lý do kỹ thuật, tài sản, tài khoản và phạm vi truy cập.

**Bước 2 — Đánh giá rủi ro.** Nhóm GRC và an toàn thông tin xác định kịch bản tài khoản quản trị bị chiếm đoạt, đánh giá residual risk và so sánh với khẩu vị. Các tài khoản quản trị có quyền rộng làm mức rủi ro đáng kể.

**Bước 3 — Thiết kế kiểm soát bù đắp.** Tổ chức yêu cầu cô lập máy chủ khỏi Internet, chỉ truy cập qua jump host có MFA, giới hạn nguồn truy cập, dùng tài khoản định danh riêng, ghi nhật ký phiên và rà soát hằng tuần.

**Bước 4 — Xác định thời hạn.** Kế hoạch có mốc kiểm thử tương thích sau 20 ngày, triển khai sau 40 ngày và xác minh sau 50 ngày. Ngày hết hạn được đặt ở ngày 60 theo giới hạn chính sách và chỉ có hiệu lực khi các kiểm soát bù đắp đã được xác minh.

**Bước 5 — Phê duyệt.** Người có thẩm quyền chấp thuận ngoại lệ với phạm vi, điều kiện, ngày hết hạn, owner, lịch review và điều kiện thu hồi sớm. Quyết định ghi rõ không được mở rộng thêm tài khoản hoặc kết nối ngoài phạm vi.

**Bước 6 — Theo dõi.** Sau 20 ngày, kiểm thử phát hiện một thiết bị kho chưa tương thích. Chủ sở hữu cập nhật kế hoạch, đánh giá tác động và báo cáo tiến độ. Kiểm soát bù đắp tiếp tục được kiểm tra hằng tuần.

**Bước 7 — Xem xét gia hạn.** Trước ngày hết hạn, nhà cung cấp thông báo cần thêm 30 ngày để hoàn tất kiểm thử. Chủ sở hữu nộp yêu cầu gia hạn kèm bằng chứng, residual risk cập nhật và lý do chậm. Người phê duyệt đánh giá lại thời hạn tối đa, hiệu lực kiểm soát và phương án thay thế. Việc gia hạn chỉ có hiệu lực sau quyết định mới.

**Bước 8 — Đóng ngoại lệ.** Sau khi nâng cấp, nhóm kiểm tra MFA trên toàn bộ tài khoản quản trị, xác minh nhật ký và thử nghiệm quyền truy cập. Khi bằng chứng đạt và residual risk được đánh giá lại, ngoại lệ được đóng; lịch sử gia hạn vẫn được lưu.

Tình huống cho thấy thời hạn phải gắn với mốc kỹ thuật có thể kiểm chứng. Nếu kế hoạch trễ, tổ chức phải trình quyết định mới trước khi ngoại lệ hết hạn; không được để hệ thống tiếp tục sử dụng chỉ vì nhà cung cấp chưa hoàn tất.

## 17. Những sai lầm thường gặp

- **Không đặt ngày hết hạn cụ thể.** Ngoại lệ tồn tại vô thời hạn và khó xác định trách nhiệm.
- **Dùng câu “đến khi khắc phục xong”.** Không có giới hạn cuối hoặc cơ chế chuyển cấp.
- **Đặt thời hạn theo sự thuận tiện.** Không xét residual risk, khẩu vị, nghĩa vụ và khả năng kiểm soát.
- **Cấp thời hạn tối đa ngay từ đầu.** Không chia giai đoạn hoặc đặt mốc kiểm chứng trung gian.
- **Nhầm ngày hết hạn với hạn hành động.** Kế hoạch có thể còn hành động sau khi ngoại lệ đã hết hiệu lực.
- **Tính kiểm soát dự kiến như kiểm soát hiện có.** Rủi ro còn lại bị đánh giá thấp.
- **Không theo dõi kiểm soát bù đắp.** Biện pháp có thể mất hiệu lực trước ngày hết hạn.
- **Tự động gia hạn.** Sai lệch tiếp tục mà không có đánh giá và phê duyệt mới.
- **Gia hạn lặp lại không phân tích nguyên nhân.** Ngoại lệ trở thành giải pháp vận hành lâu dài.
- **Sửa ngày cũ để che khoảng trống.** Lịch sử phê duyệt và thời gian không có hiệu lực bị mất.
- **Đóng ngoại lệ khi ticket hoàn tất.** Chưa xác minh yêu cầu gốc và kiểm soát mới.
- **Không quy định hậu quả khi hết hạn.** Đơn vị không biết phải dừng, hạn chế hay chuyển cấp.
- **Không kiểm tra nghĩa vụ bắt buộc.** Ngoại lệ nội bộ không thể miễn trừ nghĩa vụ pháp lý hoặc hợp đồng.
- **Chỉ đo số lượng ngoại lệ.** Không thấy thời lượng, gia hạn, mức rủi ro và chất lượng kiểm soát.

## 18. Tự kiểm tra quản lý thời hạn ngoại lệ

Khi rà soát một hồ sơ ngoại lệ, hãy tự hỏi:

1. Yêu cầu bị ngoại lệ và phạm vi áp dụng có được xác định chính xác không?
2. Lý do chưa thể đáp ứng có bằng chứng và có giới hạn thời gian không?
3. Residual risk đã được đánh giá và so sánh với khẩu vị chưa?
4. Ngày hiệu lực và ngày hết hạn có cụ thể, hợp lệ và được phê duyệt không?
5. Thời hạn có nằm trong giới hạn chính sách và nghĩa vụ áp dụng không?
6. Có kế hoạch khắc phục với owner, nguồn lực và mốc kiểm chứng không?
7. Kiểm soát bù đắp đã được triển khai và xác minh trước khi có hiệu lực chưa?
8. Có lịch review trung gian và trigger thu hồi sớm không?
9. Ngày hành động, ngày review và ngày hết hạn có được quản lý riêng không?
10. Gia hạn có yêu cầu đánh giá và phê duyệt mới không?
11. Hệ thống có xử lý ngoại lệ hết hạn và ngăn trạng thái Active kéo dài trái phép không?
12. Điều kiện đóng có yêu cầu xác minh kiểm soát và đánh giá lại residual risk không?
13. Lịch sử thay đổi và quyết định có thể truy xuất không?
14. Dashboard có thể phát hiện ngoại lệ sắp hết hạn, đã hết hạn và gia hạn lặp lại không?

Nếu chưa trả lời rõ, cần bổ sung điều kiện, trách nhiệm hoặc bằng chứng trước khi chấp thuận hoặc tiếp tục ngoại lệ.

## Kết luận

Thời hạn ngoại lệ xác định khoảng thời gian một sai lệch so với yêu cầu kiểm soát được phép tồn tại theo quyết định có thẩm quyền. Hồ sơ cần phân biệt ngày yêu cầu, ngày phê duyệt, ngày hiệu lực, ngày hết hạn, các mốc rà soát và hạn hành động. Thời hạn phải tương xứng với residual risk, khẩu vị, nghĩa vụ và kế hoạch khắc phục; đồng thời có kiểm soát bù đắp được xác minh.

Ngoại lệ cần được theo dõi trong suốt thời hạn, rà soát sớm khi có trigger và gia hạn bằng quyết định mới nếu chưa thể khắc phục đúng hạn. Khi hết hạn, tổ chức phải đóng sau khi xác minh, áp dụng giải pháp thay thế được phê duyệt hoặc dừng/giới hạn hoạt động theo quy định. Quản lý ngày hiệu lực và ngày hết hạn cùng lịch sử quyết định giúp ngăn ngoại lệ vô thời hạn, duy trì trách nhiệm giải trình và bảo đảm rủi ro còn lại được giám sát.
