# Impact đối với integrity

## Tính toàn vẹn và hậu quả khi thông tin bị thay đổi

**Integrity (tính toàn vẹn)** là thuộc tính bảo đảm thông tin, dữ liệu, cấu hình và hoạt động xử lý được duy trì chính xác, đầy đủ, nhất quán và chỉ thay đổi theo cách được cho phép. Trong đánh giá rủi ro an toàn thông tin, **impact đối với integrity** là mức độ hậu quả khi dữ liệu hoặc trạng thái hệ thống bị sửa đổi, xóa, chèn thêm, làm sai lệch hoặc xử lý không đúng, khiến tổ chức không còn có thể tin cậy vào thông tin hay kết quả do hệ thống tạo ra.

Trong module `SECURITY_GOVERNANCE_RISK`, impact đối với integrity giúp tổ chức đánh giá điều gì có thể xảy ra với hoạt động, khách hàng, nghĩa vụ và quyết định nếu thông tin không còn đáng tin cậy. Ví dụ, nếu dữ liệu giao dịch bị thay đổi, hậu quả không chỉ là một bản ghi sai. Tổ chức có thể thanh toán nhầm, ghi nhận doanh thu sai, đưa ra quyết định dựa trên số liệu không chính xác, mất khả năng đối soát và phải thông báo hoặc khắc phục cho khách hàng.

Impact cần được đánh giá theo một kịch bản cụ thể và điều kiện tổ chức đang hoạt động. Không thể chỉ nhìn vào số lượng bản ghi bị sửa đổi; cần xem dữ liệu đó quan trọng đến đâu, ai sử dụng, sai lệch có lan sang hệ thống khác không, có phát hiện được không, có thể khôi phục đến trạng thái đúng không và hậu quả tồn tại trong bao lâu.

## 1. Integrity là gì?

Integrity thường được nhắc đến như một thành phần của bộ ba CIA (Confidentiality, Integrity, Availability). Với góc nhìn quản trị, tính toàn vẹn không chỉ có nghĩa “dữ liệu chưa bị hacker sửa”. Nó còn bao gồm việc dữ liệu và kết quả xử lý phản ánh đúng sự thật, tuân theo quy tắc nghiệp vụ, có nguồn gốc đáng tin và được thay đổi bởi người hoặc hệ thống có thẩm quyền.

Các khía cạnh thường được xem xét:

- **Accuracy (độ chính xác):** giá trị phản ánh đúng đối tượng hoặc sự kiện thực tế.
- **Completeness (tính đầy đủ):** không thiếu dữ liệu hoặc bước xử lý quan trọng.
- **Consistency (tính nhất quán):** dữ liệu không mâu thuẫn giữa các hệ thống, bản sao hoặc thời điểm cần đối chiếu.
- **Validity (tính hợp lệ):** dữ liệu tuân theo định dạng, miền giá trị và quy tắc nghiệp vụ đã xác định.
- **Authenticity (tính xác thực):** có thể xác định nguồn tạo hoặc người thực hiện thay đổi là đúng.
- **Traceability (khả năng truy vết):** có lịch sử và bằng chứng để biết dữ liệu được tạo, sửa, phê duyệt hoặc chuyển đổi như thế nào.

Các thuộc tính trên có quan hệ với nhau nhưng không hoàn toàn đồng nhất. Một dữ liệu có thể đúng về định dạng nhưng sai về nội dung; một giao dịch có thể có giá trị hợp lệ nhưng được tạo bởi tài khoản không có thẩm quyền; một bản ghi có thể chính xác tại một thời điểm nhưng không còn nhất quán sau khi đồng bộ thất bại.

### Ví dụ về mất tính toàn vẹn

| Tài sản | Sự kiện làm mất integrity | Hậu quả có thể phát sinh |
|---|---|---|
| Dữ liệu khách hàng | Thay đổi trái phép địa chỉ hoặc thông tin liên hệ | Gửi thông tin nhầm người, ảnh hưởng dịch vụ và quyền riêng tư |
| Giao dịch thanh toán | Sửa số tiền hoặc tài khoản nhận | Thất thoát tài chính, tranh chấp và sai lệch sổ sách |
| Hồ sơ nhân sự | Thay đổi mức lương hoặc thông tin phê duyệt | Trả lương sai, khiếu nại và vi phạm quy trình |
| Cấu hình hệ thống | Thay đổi rule firewall hoặc quyền truy cập | Mở rộng bề mặt tấn công hoặc làm gián đoạn dịch vụ |
| Mã nguồn và artifact | Chèn mã độc hoặc thay đổi gói phát hành | Phần mềm cung cấp hành vi ngoài dự kiến, ảnh hưởng nhiều khách hàng |
| Log kiểm toán | Xóa hoặc sửa dấu vết hoạt động | Không thể điều tra, xác minh hoặc chứng minh tuân thủ |
| Dữ liệu báo cáo | Sửa số liệu nguồn hoặc công thức tổng hợp | Lãnh đạo đưa ra quyết định sai |

## 2. Phân biệt impact đối với integrity với confidentiality và availability

Một sự kiện có thể ảnh hưởng đồng thời nhiều thuộc tính CIA. Tuy nhiên, cần đánh giá từng chiều để hiểu đúng hậu quả và tránh bỏ sót tác động đặc thù.

| Thuộc tính | Câu hỏi chính | Ví dụ hậu quả |
|---|---|---|
| **Confidentiality** | Ai có thể xem thông tin mà không được phép? | Dữ liệu khách hàng bị tiết lộ |
| **Integrity** | Thông tin hoặc trạng thái hệ thống có còn chính xác, đầy đủ và đáng tin không? | Số tiền giao dịch bị sửa, log bị xóa, cấu hình bị thay đổi |
| **Availability** | Người hoặc hệ thống được phép có thể sử dụng tài sản khi cần không? | Dịch vụ thanh toán ngừng hoạt động |

Ví dụ, ransomware có thể mã hóa dữ liệu khiến dữ liệu không dùng được (availability), đồng thời thay đổi hoặc phá hủy dữ liệu (integrity). Nếu dữ liệu bị lấy ra trước khi mã hóa, confidentiality cũng bị ảnh hưởng. Báo cáo chỉ ghi “ransomware gây downtime” sẽ bỏ qua khả năng bản ghi đã bị sửa hoặc dữ liệu khôi phục không còn đáng tin.

Integrity cũng cần được phân biệt với likelihood. Likelihood trả lời sự kiện có khả năng xảy ra đến đâu; impact trả lời hậu quả nếu kịch bản xảy ra. Không nên nâng mức impact chỉ vì một cuộc tấn công được cho là dễ xảy ra. Cũng không nên hạ impact chỉ vì sự kiện hiếm khi xảy ra.

## 3. Xác định kịch bản mất integrity

Impact chỉ có ý nghĩa khi gắn với một kịch bản mô tả rõ tài sản, sự kiện và hậu quả. Câu “dữ liệu có thể bị sửa” chưa đủ để đánh giá. Cần nêu dữ liệu nào, ai hoặc điều gì có thể sửa, phạm vi thay đổi, hệ thống sử dụng dữ liệu và mục tiêu nghiệp vụ bị ảnh hưởng.

Một kịch bản có thể được mô tả theo cấu trúc:

1. **Tài sản:** dữ liệu, ứng dụng, cấu hình, mã nguồn, hồ sơ hoặc quy trình bị ảnh hưởng.
2. **Nguồn gây ra:** tác nhân bên ngoài, người nội bộ, nhà cung cấp, lỗi phần mềm, quy trình hoặc sự cố môi trường.
3. **Điều kiện:** quyền quá rộng, xác thực yếu, kiểm soát thay đổi thiếu, lỗi đồng bộ hoặc xác minh đầu vào không đầy đủ.
4. **Sự kiện:** sửa, xóa, chèn, tráo đổi, phát lại hoặc xử lý sai dữ liệu/trạng thái.
5. **Phạm vi:** số bản ghi, tài khoản, khách hàng, hệ thống, đơn vị hoặc giao dịch liên quan.
6. **Hậu quả:** quyết định sai, giao dịch sai, gián đoạn, thiệt hại, tranh chấp hoặc vi phạm nghĩa vụ.
7. **Thời gian và khả năng khôi phục:** thời gian sai lệch tồn tại, thời điểm phát hiện và điều kiện phục hồi.

Ví dụ kịch bản cụ thể: “Nếu tài khoản quản trị cơ sở dữ liệu bị chiếm quyền, tác nhân có thể thay đổi số dư và trạng thái một nhóm giao dịch trước khi đối soát. Sai lệch có thể được đồng bộ sang hệ thống báo cáo, dẫn đến thanh toán sai, tranh chấp với khách hàng và phải điều tra nhiều hệ thống.”

Kịch bản cần đủ cụ thể để xác định tác động nhưng không nên gộp quá nhiều sự kiện khác nhau vào một câu. Việc sửa dữ liệu do gian lận, lỗi nhập liệu và lỗi đồng bộ có thể có hậu quả tương tự nhưng cần biện pháp phòng ngừa và bằng chứng khác nhau.

## 4. Những dạng tổn hại đến integrity

Mất tính toàn vẹn có thể xảy ra theo nhiều cách. Nhận diện đúng dạng sai lệch giúp xác định phạm vi và hậu quả.

| Dạng sai lệch | Mô tả | Ví dụ |
|---|---|---|
| Sửa đổi trái phép | Thay đổi giá trị hoặc trạng thái không có thẩm quyền | Đổi số tiền hoặc quyền sở hữu giao dịch |
| Xóa hoặc làm mất | Xóa bản ghi, tệp, cấu hình hoặc lịch sử cần thiết | Xóa log phê duyệt hoặc hồ sơ hợp đồng |
| Chèn dữ liệu giả | Tạo bản ghi, giao dịch hoặc danh tính không có thật | Tạo yêu cầu thanh toán giả |
| Tráo đổi hoặc liên kết sai | Gắn dữ liệu đúng với đối tượng sai | Gán khoản thanh toán cho nhầm khách hàng |
| Phát lại (replay) | Gửi lại một yêu cầu hợp lệ trước đó để tạo tác động lặp | Phát lại lệnh thanh toán hoặc yêu cầu cấp quyền |
| Làm sai lệch theo lô | Thay đổi nhiều bản ghi hoặc dữ liệu hàng loạt | Script cập nhật nhầm giá trị trên toàn bộ hồ sơ |
| Sai lệch đồng bộ | Các hệ thống giữ các phiên bản không thống nhất | CRM và hệ thống hóa đơn có số dư khác nhau |
| Lỗi biến đổi hoặc tính toán | Dữ liệu bị biến đổi sai qua pipeline hoặc công thức | Báo cáo tổng hợp tính sai tỷ lệ thuế |
| Làm hỏng dữ liệu | Nội dung không còn đọc hoặc diễn giải đúng | Tệp bị hỏng, encoding sai hoặc schema migration lỗi |
| Giả mạo nguồn gốc | Dữ liệu được gán cho người hoặc hệ thống không thực hiện | Log ghi nhận sai actor hoặc chữ ký không hợp lệ |

Không phải mọi sai lệch đều do tấn công. Lỗi con người, lỗi phần mềm, thay đổi schema, đồng bộ trễ, cấu hình sai và quy trình thiếu kiểm tra cũng có thể gây mất integrity. Đánh giá impact cần bao gồm cả sự kiện vô ý nếu chúng có thể dẫn đến hậu quả đáng kể.

## 5. Các chiều tác động khi integrity bị ảnh hưởng

Một sai lệch dữ liệu có thể gây hậu quả ở nhiều khía cạnh. Nên xem xét từng chiều liên quan thay vì chỉ gán một mức “nghiêm trọng” chung.

### 5.1. Tác động tài chính

Sai lệch có thể dẫn đến thanh toán nhầm, ghi nhận doanh thu hoặc chi phí sai, mất tài sản, hoàn tiền, bồi thường, điều tra và khắc phục. Cần phân biệt thiệt hại trực tiếp với chi phí gián tiếp như nhân công đối soát, tư vấn pháp lý, hỗ trợ khách hàng và phục hồi dữ liệu.

### 5.2. Tác động vận hành

Khi dữ liệu không đáng tin, tổ chức có thể phải dừng xử lý, tạm khóa giao dịch, chuyển sang quy trình thủ công, kiểm tra lại hồ sơ hoặc chạy lại pipeline. Thời gian xác định bản ghi đúng và phạm vi bị ảnh hưởng có thể lớn hơn thời gian sửa lỗi kỹ thuật ban đầu.

### 5.3. Tác động đến khách hàng và đối tác

Thông tin sai có thể dẫn đến cung cấp sai dịch vụ, từ chối quyền lợi, giao hàng sai, tính phí sai hoặc đưa ra quyết định bất lợi cho khách hàng. Nếu dữ liệu được chia sẻ với đối tác, sai lệch có thể lan qua ranh giới tổ chức và tạo tranh chấp trách nhiệm.

### 5.4. Tác động pháp lý và tuân thủ

Hồ sơ, giao dịch, log hoặc báo cáo sai có thể khiến tổ chức không đáp ứng yêu cầu lưu trữ, báo cáo, kiểm toán hoặc chứng minh quyết định. Hậu quả tùy thuộc loại dữ liệu, ngành, hợp đồng và quy định áp dụng; cần có đánh giá từ bộ phận pháp chế/compliance khi cần.

### 5.5. Tác động đến an toàn và quyết định trọng yếu

Nếu hệ thống hỗ trợ quyết định liên quan đến an toàn con người, y tế, hạ tầng hoặc vận hành quan trọng, dữ liệu sai có thể dẫn đến hành động không phù hợp. Cần đánh giá hậu quả đối với con người và dịch vụ thiết yếu, không chỉ quy đổi thành chi phí.

### 5.6. Tác động uy tín và niềm tin

Khách hàng và đối tác có thể mất niềm tin nếu tổ chức không chứng minh được dữ liệu chính xác hoặc không giải thích được sai lệch. Mức ảnh hưởng phụ thuộc phạm vi, thời gian, khả năng khắc phục, tính minh bạch và mức độ nhạy cảm của thông tin.

### 5.7. Tác động chiến lược

Sai lệch dữ liệu có thể làm sai kết quả phân tích, dự báo, phân bổ nguồn lực hoặc quyết định đầu tư. Nếu dữ liệu huấn luyện hoặc mô hình bị thao túng, tổ chức có thể đưa ra quyết định sai lặp lại trên quy mô lớn.

## 6. Đánh giá phạm vi, mức độ và thời gian sai lệch

Mức impact không chỉ phụ thuộc vào số lượng bản ghi bị ảnh hưởng. Cần xem xét ít nhất các yếu tố sau:

- **Phạm vi đối tượng:** số khách hàng, tài khoản, giao dịch, hệ thống, đơn vị hoặc quy trình bị ảnh hưởng.
- **Mức quan trọng của dữ liệu:** dữ liệu có ảnh hưởng đến tiền, quyền, nghĩa vụ, an toàn hoặc quyết định trọng yếu không?
- **Mức sai lệch:** thay đổi nhỏ, thay đổi có thể đảo ngược hay làm thay đổi ý nghĩa và kết quả xử lý?
- **Khả năng lan truyền:** dữ liệu có được sao chép sang kho dữ liệu, báo cáo, hệ thống đối tác hoặc bản sao lưu không?
- **Thời gian tồn tại:** sai lệch kéo dài bao lâu trước khi phát hiện và khắc phục?
- **Khả năng phát hiện:** tổ chức có log, đối soát, cảnh báo hoặc nguồn dữ liệu độc lập không?
- **Khả năng khôi phục:** có bản sao đáng tin, lịch sử phiên bản và khả năng xác định thời điểm sai lệch bắt đầu không?
- **Tính đảo ngược:** có thể khôi phục mà không làm mất các thay đổi hợp lệ phát sinh sau đó không?
- **Phụ thuộc:** hệ thống hoặc quyết định nào sử dụng dữ liệu bị sai?
- **Nghĩa vụ:** có thời hạn thông báo, lưu trữ, kiểm toán hoặc bồi thường không?

Ví dụ, sửa sai một bản ghi thử nghiệm có thể có impact thấp nếu được phát hiện trước khi sử dụng. Sửa sai một bản ghi số dư đã được đồng bộ sang sổ cái, báo cáo và đối tác có thể có impact cao dù số bản ghi ban đầu rất nhỏ.

## 7. Thang đánh giá impact đối với integrity

Tổ chức cần định nghĩa thang đánh giá để các nhóm sử dụng nhất quán. Một thang định tính 5 mức minh họa:

| Mức | Mô tả hậu quả | Ví dụ minh họa |
|---|---|---|
| **1 – Không đáng kể** | Sai lệch nhỏ, phạm vi hẹp, phát hiện ngay, không ảnh hưởng quyết định hoặc nghĩa vụ; khôi phục đơn giản | Một trường thông tin nội bộ bị nhập sai và được sửa trước khi sử dụng |
| **2 – Thấp** | Ảnh hưởng hạn chế đến một nhóm nhỏ; cần xử lý thủ công nhưng không làm thay đổi kết quả trọng yếu | Một số hồ sơ hỗ trợ bị thiếu trường không trọng yếu, có thể đối chiếu và bổ sung |
| **3 – Trung bình** | Sai lệch ảnh hưởng quy trình hoặc nhóm khách hàng; cần đối soát, điều chỉnh và có thể gây chậm trễ hoặc chi phí đáng kể | Một lô hóa đơn bị tính sai, cần kiểm tra và phát hành lại |
| **4 – Cao** | Sai lệch lan sang nhiều hệ thống hoặc quyết định trọng yếu; ảnh hưởng tài chính, khách hàng, nghĩa vụ hoặc hoạt động đáng kể | Dữ liệu thanh toán bị sửa và đồng bộ sang hệ thống đối soát |
| **5 – Rất cao** | Mất khả năng tin cậy vào dữ liệu hoặc hệ thống trọng yếu trên diện rộng; có nguy cơ gây hậu quả nghiêm trọng, kéo dài hoặc khó đảo ngược | Mã nguồn phát hành bị thay đổi trái phép, ảnh hưởng nhiều khách hàng hoặc hệ thống thiết yếu |

Đây là thang tham khảo, không phải ngưỡng bắt buộc. Tổ chức cần hiệu chỉnh theo quy mô, loại tài sản, nghĩa vụ và khẩu vị rủi ro. Có thể định nghĩa ngưỡng định lượng riêng cho chi phí, số khách hàng, thời gian gián đoạn hoặc tỷ lệ dữ liệu sai, nhưng không nên dùng một ngưỡng số duy nhất cho mọi loại tác động.

### Tiêu chí phân biệt các mức

Để giảm khác biệt giữa người đánh giá, nên ghi rõ các câu hỏi cho từng mức:

- Sai lệch có ảnh hưởng đến quyết định hoặc giao dịch không?
- Có cần dừng quy trình hoặc chuyển sang vận hành thủ công không?
- Có thể xác định chính xác dữ liệu đúng từ nguồn độc lập không?
- Phạm vi khắc phục có giới hạn trong một hệ thống hay lan qua nhiều bên?
- Có phát sinh nghĩa vụ báo cáo, thông báo, bồi thường hoặc kiểm toán không?
- Có nguy cơ gây hậu quả an toàn hoặc ảnh hưởng quyền lợi thiết yếu không?

Không nên tự động lấy mức cao nhất trong mọi chiều mà không giải thích. Tuy nhiên, cũng không được để điểm trung bình che khuất một hậu quả rất nghiêm trọng ở một chiều, ví dụ tác động đến an toàn con người hoặc tính hợp lệ của giao dịch trọng yếu. Quy tắc tổng hợp cần có guardrail cho các tác động nghiêm trọng.

## 8. Đánh giá tác động vốn có và tác động còn lại

**Inherent impact (tác động vốn có)** là hậu quả có thể phát sinh theo kịch bản trước khi tính đến hiệu quả của các biện pháp làm giảm hậu quả. **Residual impact (tác động còn lại)** là hậu quả dự kiến sau khi xem xét các biện pháp giảm phạm vi, thời gian, mức lan truyền hoặc khả năng khôi phục.

Ví dụ với dữ liệu giao dịch:

- Nếu dữ liệu số dư bị sửa và không có đối soát độc lập, sai lệch có thể ảnh hưởng nhiều giao dịch, gây thanh toán nhầm và khó xác định giá trị đúng. Đây là cơ sở xem xét inherent impact.
- Nếu có nhật ký bất biến, đối soát độc lập, giới hạn giao dịch, bản sao có kiểm chứng và quy trình đảo giao dịch, phạm vi và thời gian ảnh hưởng có thể giảm. Đây là các yếu tố làm giảm residual impact.

Phải đánh giá bằng chứng cho thấy biện pháp giảm tác động thực sự hoạt động. Một bản sao lưu chưa từng thử khôi phục không đủ để khẳng định có thể phục hồi dữ liệu đúng. Một log có thể bị sửa bởi cùng tài khoản quản trị gây sai lệch thì không phải bằng chứng độc lập đáng tin cậy.

### Kiểm soát tác động và kiểm soát likelihood

Một kiểm soát có thể tác động vào nhiều giai đoạn của kịch bản:

| Loại kiểm soát | Tác động chính | Ví dụ |
|---|---|---|
| Phòng ngừa | Giảm khả năng sự kiện xảy ra | Phân quyền tối thiểu, phê duyệt kép, xác thực mạnh, kiểm tra đầu vào |
| Phát hiện | Rút ngắn thời gian sai lệch không bị phát hiện | Đối soát, kiểm tra tính toàn vẹn, cảnh báo thay đổi bất thường |
| Giảm thiểu/khôi phục | Giảm phạm vi hoặc thời gian hậu quả | Rollback, versioning, backup bất biến, quy trình sửa và đối soát |
| Bù trừ | Giảm hậu quả khi kiểm soát chính chưa thể triển khai | Giới hạn giá trị giao dịch, xác nhận thủ công cho thay đổi nhạy cảm |

Kiểm soát phòng ngừa thường tác động đến likelihood. Kiểm soát phát hiện và khôi phục có thể giảm impact bằng cách giới hạn thời gian, phạm vi hoặc mức độ sai lệch. Cần tránh tính một kiểm soát hai lần theo cách làm giảm cả likelihood và impact mà không có căn cứ.

## 9. Đánh giá khả năng phát hiện và khôi phục

Hai yếu tố thường quyết định mức độ hậu quả là thời gian tổ chức không biết dữ liệu đã sai và khả năng khôi phục trạng thái đúng.

### Khả năng phát hiện

Reviewer nên xem xét:

- Có log ghi lại ai thay đổi dữ liệu, thay đổi gì, lúc nào và từ đâu không?
- Log có được bảo vệ khỏi sửa hoặc xóa bởi cùng tài khoản có thể sửa dữ liệu không?
- Có đối soát độc lập giữa nguồn, hệ thống xử lý và kết quả cuối không?
- Có kiểm tra ràng buộc, chữ ký số, checksum hoặc kiểm tra tính toàn vẹn phù hợp không?
- Có cảnh báo khi thay đổi bất thường về số lượng, giá trị, tần suất hoặc mẫu truy cập không?
- Thời gian phát hiện trung bình có phù hợp với tốc độ lan truyền của dữ liệu không?

### Khả năng khôi phục

Khả năng khôi phục cần được đánh giá theo độ tin cậy của dữ liệu phục hồi, không chỉ việc hệ thống có backup. Cần xác định:

- Bản sao có tồn tại trước thời điểm sai lệch không?
- Bản sao có bị ảnh hưởng bởi cùng quyền hoặc cùng sự kiện không?
- Có thể xác định thời điểm dữ liệu bắt đầu sai không?
- Có thể phục hồi một phần mà không ghi đè thay đổi hợp lệ khác không?
- Có thể đối chiếu dữ liệu phục hồi với nguồn độc lập không?
- Thời gian khôi phục có phù hợp với yêu cầu nghiệp vụ không?
- Có quy trình phê duyệt, kiểm thử và xác nhận dữ liệu sau khôi phục không?

Nếu tổ chức chỉ có backup toàn hệ thống và không có lịch sử giao dịch, việc khôi phục có thể làm mất các giao dịch hợp lệ sau thời điểm backup. Vì vậy, phục hồi integrity có thể cần khôi phục theo thời điểm, đối soát giao dịch, replay sự kiện hoặc xử lý thủ công.

## 10. Tác động dây chuyền và lan truyền dữ liệu sai

Một thay đổi sai có thể được nhân rộng tự động qua API, ETL, message queue, báo cáo, kho dữ liệu, hệ thống đối tác và bản sao lưu. Khi dữ liệu sai đã trở thành đầu vào cho quyết định hoặc hệ thống khác, sửa bản ghi nguồn chưa chắc khôi phục được trạng thái đúng trên toàn bộ chuỗi.

Ví dụ, một giá sản phẩm bị sửa sai trong hệ thống quản lý danh mục. Dữ liệu được đồng bộ sang website, ứng dụng bán hàng, hệ thống hóa đơn và nền tảng phân tích. Sau khi phát hiện, tổ chức cần xác định:

- Giá sai đã được hiển thị trong bao lâu?
- Có giao dịch nào được tạo theo giá sai không?
- Dữ liệu đã được đưa vào báo cáo doanh thu hoặc mô hình dự báo chưa?
- Bên thứ ba hoặc đối tác có nhận bản sao dữ liệu không?
- Có cần điều chỉnh hóa đơn, hoàn tiền hoặc thông báo khách hàng không?
- Các bản sao lưu hoặc kho phân tích có giữ giá trị sai không?

Đánh giá impact cần lập bản đồ phụ thuộc và luồng dữ liệu, không dừng ở hệ thống nơi sai lệch được phát hiện. Các tài sản hỗ trợ, nhà cung cấp và người dùng hạ nguồn có thể làm tăng phạm vi hậu quả.

## 11. Impact đối với integrity theo loại tài sản

Các nhóm tài sản có cách biểu hiện và hậu quả mất integrity khác nhau.

| Loại tài sản | Ví dụ sai lệch | Câu hỏi đánh giá tác động |
|---|---|---|
| Dữ liệu nghiệp vụ | Số tiền, trạng thái, quyền lợi hoặc thông tin khách hàng bị sửa | Có giao dịch/quyết định nào đã dựa trên dữ liệu sai? |
| Cơ sở dữ liệu | Bản ghi bị xóa, cập nhật sai hoặc khóa liên kết bị thay đổi | Có thể xác định bản ghi đúng và phục hồi quan hệ không? |
| Cấu hình hạ tầng | Firewall, IAM, DNS hoặc cấu hình cloud bị thay đổi | Thay đổi có mở quyền, làm sai luồng dữ liệu hoặc ảnh hưởng dịch vụ nào? |
| Mã nguồn và pipeline | Code, dependency hoặc artifact bị chèn/sửa | Có bản phát hành nào đã được triển khai và người dùng nào bị ảnh hưởng? |
| Log và bằng chứng | Dấu vết bị xóa hoặc sửa | Tổ chức còn điều tra và chứng minh được hoạt động không? |
| Mô hình và dữ liệu huấn luyện | Nhãn, dữ liệu hoặc tham số bị thao túng | Kết quả tự động có sai lệch trên quy mô nào và có thể phát hiện không? |
| Tài liệu và hồ sơ | Hợp đồng, hồ sơ phê duyệt hoặc chứng từ bị thay đổi | Quyết định hoặc nghĩa vụ nào bị ảnh hưởng? |
| Danh tính và quyền | Vai trò, nhóm hoặc thuộc tính danh tính bị sửa | Người dùng có thể nhận quyền hoặc thực hiện hành động trái phép nào? |

## 12. Quy trình đánh giá impact đối với integrity

Một quy trình thực tế có thể thực hiện theo các bước:

1. **Xác định tài sản và owner:** làm rõ dữ liệu, hệ thống hoặc quy trình bị ảnh hưởng và người chịu trách nhiệm.
2. **Mô tả kịch bản:** nêu nguồn gây ra, điều kiện, dạng sai lệch và sự kiện.
3. **Xác định phạm vi:** số bản ghi, giao dịch, khách hàng, hệ thống, đơn vị và phụ thuộc.
4. **Xác định cách sử dụng dữ liệu:** ai dùng dữ liệu, cho quyết định nào và dữ liệu có được chia sẻ tiếp không.
5. **Đánh giá hậu quả:** xem xét tài chính, vận hành, khách hàng, pháp lý, an toàn, uy tín và chiến lược.
6. **Đánh giá thời gian và khả năng phát hiện:** xác định thời gian sai lệch tồn tại và cơ chế phát hiện.
7. **Đánh giá khả năng khôi phục:** kiểm tra backup, versioning, log, đối soát và nguồn dữ liệu độc lập.
8. **Xem xét kiểm soát:** xác định biện pháp làm giảm phạm vi hoặc hậu quả và bằng chứng vận hành.
9. **Xếp mức impact:** áp dụng thang đo, ghi căn cứ và bất định.
10. **Rà soát và phê duyệt:** owner, risk owner và các chức năng liên quan xác nhận kết quả theo thẩm quyền.
11. **Cập nhật khi có thay đổi:** đánh giá lại khi dữ liệu, quy trình, phụ thuộc hoặc kiểm soát thay đổi.

```mermaid
flowchart TD
    A[Chọn tài sản và owner] --> B[Mô tả kịch bản sai lệch integrity]
    B --> C[Xác định phạm vi và luồng phụ thuộc]
    C --> D[Phân tích quyết định và quy trình bị ảnh hưởng]
    D --> E[Đánh giá hậu quả theo nhiều chiều]
    E --> F[Đánh giá phát hiện và khôi phục]
    F --> G[Xem xét kiểm soát giảm tác động]
    G --> H[Xếp mức impact và ghi căn cứ]
    H --> I[Owner/risk owner rà soát]
    I --> J[Theo dõi và cập nhật]
```

## 13. Tình huống thực hành: dữ liệu thanh toán bị sửa đổi

Một doanh nghiệp xử lý giao dịch thanh toán qua ứng dụng. Dữ liệu giao dịch được lưu trong cơ sở dữ liệu, đồng bộ sang sổ cái, hệ thống đối soát và báo cáo quản trị. Nhóm vận hành phát hiện một tài khoản quản trị đã thay đổi số tiền và trạng thái của một nhóm giao dịch.

### Mô tả kịch bản

“Nếu tài khoản quản trị bị sử dụng trái phép để thay đổi số tiền và trạng thái giao dịch, dữ liệu sai có thể được đồng bộ sang sổ cái và báo cáo trước khi đối soát phát hiện. Tổ chức có thể thanh toán nhầm, ghi nhận sai doanh thu và phải điều tra, điều chỉnh giao dịch, xử lý tranh chấp với khách hàng.”

### Xác định phạm vi

Nhóm đánh giá xác định thời điểm thay đổi đầu tiên, số giao dịch bị sửa, giá trị liên quan, tài khoản thực hiện, các hệ thống đã nhận dữ liệu và các kỳ đối soát bị ảnh hưởng. Cần kiểm tra cả giao dịch đã hoàn tất, giao dịch đang chờ và bản ghi bị xóa hoặc chèn thêm.

### Phân tích hậu quả

| Chiều tác động | Câu hỏi và hậu quả có thể có |
|---|---|
| Tài chính | Có thanh toán sai, thất thoát hoặc chi phí hoàn trả không? |
| Vận hành | Có phải tạm dừng đối soát hoặc chuyển sang xử lý thủ công không? |
| Khách hàng | Khách hàng có bị trừ tiền sai hoặc nhận thông tin giao dịch không chính xác không? |
| Pháp lý/tuân thủ | Có phải lưu bằng chứng, báo cáo hoặc thông báo theo nghĩa vụ không? |
| Uy tín | Có ảnh hưởng niềm tin nếu giao dịch sai kéo dài hoặc tái diễn không? |
| Integrity dài hạn | Sổ cái, báo cáo và kho dữ liệu có còn đồng nhất sau khi sửa không? |

### Xem xét phát hiện và khôi phục

Nhóm kiểm tra log quản trị, nhật ký giao dịch bất biến, dữ liệu từ cổng thanh toán và bản sao lưu. Nếu log được lưu độc lập và có dấu thời gian đáng tin, có thể xác định những thay đổi trái phép. Nếu dữ liệu đã đồng bộ sang nhiều hệ thống, cần đối soát và sửa từng nơi theo thứ tự để tránh dữ liệu sai được nhập lại.

### Kết luận impact

Giả sử sai lệch ảnh hưởng đến nhiều giao dịch đã được xử lý, tổ chức phải tạm dừng một phần thanh toán, đối soát lại và liên hệ khách hàng. Theo thang nội bộ, impact có thể ở mức cao. Nếu sai lệch ảnh hưởng đến số dư lớn, không thể xác định dữ liệu gốc hoặc tác động đến nghĩa vụ trọng yếu, tổ chức có thể cần xem xét mức rất cao. Mức cuối cùng phải dựa trên ngưỡng và bằng chứng thực tế của tổ chức.

### Hành động

Control owner có thể bổ sung phê duyệt kép cho thay đổi nhạy cảm, tách quyền quản trị khỏi quyền phê duyệt giao dịch, bảo vệ log độc lập, thiết lập đối soát tự động và kiểm thử quy trình phục hồi. Risk owner xem xét impact còn lại, phạm vi rủi ro và quyết định theo thẩm quyền.

## 14. Bằng chứng cần dùng khi đánh giá integrity impact

Kết luận cần dựa trên dữ liệu có thể truy xuất và kiểm chứng. Một số nguồn bằng chứng:

| Bằng chứng | Nội dung hỗ trợ | Lưu ý |
|---|---|---|
| Asset inventory và data catalog | Giá trị, owner, phân loại và phụ thuộc của tài sản | Kiểm tra danh mục có cập nhật và đầy đủ không |
| Data lineage và sơ đồ luồng | Hệ thống nhận, biến đổi và sử dụng dữ liệu | Xác minh luồng thực tế, không chỉ sơ đồ thiết kế |
| Audit log và change log | Ai thay đổi gì, khi nào và qua kênh nào | Kiểm tra log có thể bị sửa hoặc thiếu không |
| Reconciliation report | Chênh lệch giữa nguồn và hệ thống nhận | Xác định quy tắc đối soát và trường hợp bị loại trừ |
| Backup/restore test | Khả năng khôi phục dữ liệu và thời gian cần thiết | Kiểm tra tính toàn vẹn của bản sao và kết quả phục hồi |
| Version history | Các phiên bản trước và lịch sử thay đổi | Xác định có bao phủ toàn bộ tài sản không |
| Incident/problem record | Phạm vi, thời gian, nguyên nhân và tác động đã xảy ra | Phân biệt sự kiện đã xác nhận với giả định |
| Transaction records | Giao dịch, phê duyệt và trạng thái xử lý | Bảo vệ dữ liệu cá nhân và bí mật giao dịch |
| Control testing | Kết quả kiểm tra phê duyệt, phân quyền, log và đối soát | Mẫu và kỳ kiểm tra cần phù hợp |
| Customer/vendor communication | Khiếu nại, thông báo và tác động bên ngoài | Ghi rõ nguồn, thời điểm và mức xác nhận |

Khi chưa có đủ bằng chứng, cần ghi rõ phần chưa xác minh và giả định dùng để ước lượng. Không nên mặc định dữ liệu đúng chỉ vì chưa có khiếu nại hoặc chưa phát hiện sai lệch.

## 15. Chỉ số theo dõi tính toàn vẹn

Chỉ số có thể giúp nhận diện xu hướng sai lệch và đánh giá khả năng kiểm soát. Cần chọn chỉ số phù hợp với tài sản và mục tiêu.

| Chỉ số | Cách hiểu | Ví dụ sử dụng |
|---|---|---|
| Tỷ lệ bản ghi không khớp khi đối soát | Số bản ghi chênh lệch trên tổng số bản ghi đối chiếu | Theo dõi đồng bộ giữa hệ thống giao dịch và sổ cái |
| Số thay đổi trái phép hoặc không có phê duyệt | Số trường hợp thay đổi ngoài quy trình | Giám sát cấu hình và quyền quản trị |
| Tỷ lệ thay đổi có audit trail đầy đủ | Mức bao phủ bằng chứng thay đổi | Kiểm tra khả năng truy vết |
| Thời gian phát hiện sai lệch | Khoảng thời gian từ khi sai lệch xảy ra đến khi được phát hiện | Đánh giá khả năng phát hiện và giới hạn lan truyền |
| Thời gian khôi phục dữ liệu đúng | Thời gian xác định và khôi phục trạng thái đáng tin | Kiểm tra năng lực phục hồi |
| Số lỗi dữ liệu tái diễn | Lỗi lặp lại theo loại hoặc hệ thống | Xác định nguyên nhân gốc chưa được xử lý |
| Tỷ lệ backup restore test đạt | Tỷ lệ thử nghiệm khôi phục đáp ứng tiêu chí | Kiểm tra khả năng phục hồi, không chỉ việc tạo backup |
| Số sai lệch lan sang hệ thống hạ nguồn | Số hệ thống hoặc luồng nhận dữ liệu sai | Đánh giá tác động dây chuyền |

Mỗi chỉ số cần có định nghĩa, nguồn, phạm vi, owner, tần suất và ngưỡng cảnh báo. Không nên đặt mục tiêu “không có sai lệch” nếu điều đó khiến nhóm che giấu lỗi; nên khuyến khích phát hiện và xử lý sớm, đồng thời theo dõi mức độ nghiêm trọng và thời gian tồn tại.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ đánh giá số lượng bản ghi bị sửa | Bỏ qua mức quan trọng và hậu quả nghiệp vụ | Xem xét loại dữ liệu, quyết định và hệ thống phụ thuộc |
| Coi integrity chỉ là chống sửa dữ liệu trái phép | Bỏ sót lỗi con người, lỗi đồng bộ và sai lệch xử lý | Đánh giá cả nguyên nhân cố ý và vô ý |
| Nhầm impact với likelihood | Xếp mức sai và chọn kiểm soát không phù hợp | Đánh giá riêng khả năng xảy ra và hậu quả |
| Cho rằng có backup là khôi phục được | Có thể phục hồi dữ liệu đã sai hoặc mất thay đổi hợp lệ | Kiểm thử restore, đối soát và xác minh dữ liệu |
| Chỉ sửa hệ thống nguồn | Dữ liệu sai còn tồn tại ở hệ thống hạ nguồn | Lập bản đồ luồng dữ liệu và kiểm tra các bản sao |
| Dùng log do cùng tài khoản quản trị kiểm soát làm bằng chứng duy nhất | Kẻ gây sai lệch có thể xóa dấu vết | Lưu log độc lập, hạn chế quyền và bảo vệ tính bất biến |
| Lấy điểm trung bình để che tác động nghiêm trọng | Một chiều tác động rất cao bị làm mờ | Dùng quy tắc tổng hợp có guardrail và giải thích riêng |
| Chỉ xem thiệt hại tài chính | Bỏ qua khách hàng, pháp lý, an toàn và uy tín | Đánh giá đa chiều theo bối cảnh |
| Không xem xét thời gian phát hiện | Đánh giá thấp mức lan truyền và chi phí điều tra | Đo thời gian tồn tại của sai lệch và khả năng phát hiện |
| Không đánh giá dữ liệu đầu vào của mô hình | Quyết định tự động có thể sai trên quy mô lớn | Kiểm tra lineage, chất lượng và khả năng phát hiện data poisoning |

## 17. Mẫu ghi nhận impact đối với integrity

Hồ sơ đánh giá có thể sử dụng các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Risk ID | Mã kịch bản rủi ro |
| Asset/data/process | Tài sản, tập dữ liệu hoặc quy trình bị ảnh hưởng |
| Owner | Asset owner, data owner và risk owner |
| Scenario | Nguồn gây ra, điều kiện, dạng sai lệch và sự kiện |
| Scope | Số bản ghi, khách hàng, giao dịch, hệ thống và đơn vị |
| Integrity property | Accuracy, completeness, consistency, validity, authenticity hoặc traceability bị ảnh hưởng |
| Downstream dependencies | Hệ thống, đối tác và quyết định sử dụng dữ liệu |
| Time to detect | Thời gian dự kiến hoặc thực tế trước khi phát hiện |
| Recovery capability | Backup, versioning, đối soát, nguồn độc lập và kết quả thử nghiệm |
| Impact dimensions | Tài chính, vận hành, khách hàng, pháp lý, an toàn, uy tín và chiến lược |
| Inherent impact | Mức hậu quả trước biện pháp giảm tác động |
| Existing controls | Kiểm soát phòng ngừa, phát hiện, khôi phục và bù trừ |
| Control evidence | Kết quả kiểm tra thiết kế, vận hành và ngoại lệ |
| Residual impact | Mức hậu quả sau khi xem xét biện pháp hiện có |
| Confidence/uncertainty | Độ tin cậy, giả định và phần chưa xác minh |
| Treatment/action | Hành động, owner, thời hạn và tiêu chí hoàn thành |
| Approval/review date | Người phê duyệt và thời điểm đánh giá lại |

Hồ sơ cần liên kết đến bằng chứng gốc hoặc bản trích xuất có kiểm soát. Không lưu mật khẩu, token hoặc dữ liệu khách hàng không cần thiết trong tài liệu đánh giá. Cần phân quyền truy cập theo mức nhạy cảm của dữ liệu.

## Tự kiểm tra

Trước khi chốt impact đối với integrity, hãy tự hỏi:

- Tài sản và thuộc tính integrity bị ảnh hưởng đã được xác định chưa?
- Kịch bản mô tả rõ sự kiện sửa, xóa, chèn hoặc sai lệch chưa?
- Phạm vi dữ liệu, người dùng, giao dịch và hệ thống hạ nguồn đã được xác định chưa?
- Đã xem xét hậu quả tài chính, vận hành, khách hàng, pháp lý, an toàn và uy tín chưa?
- Đã đánh giá thời gian sai lệch tồn tại và khả năng phát hiện chưa?
- Bằng chứng về backup, versioning và khôi phục có được kiểm chứng không?
- Các kiểm soát làm giảm likelihood có được phân biệt với kiểm soát làm giảm impact không?
- Inherent impact và residual impact có căn cứ rõ ràng không?
- Thang đánh giá và quy tắc tổng hợp có ngăn việc che khuất hậu quả nghiêm trọng không?
- Owner, hành động, thời hạn và trigger đánh giá lại đã được xác định chưa?

Nếu chưa thể trả lời, cần ghi rõ khoảng trống và người chịu trách nhiệm xác minh. Một đánh giá impact đáng tin cậy phải giải thích được dữ liệu nào có thể sai, ai hoặc điều gì bị ảnh hưởng, hậu quả kéo dài ra sao và tổ chức có thể khôi phục trạng thái đúng bằng cách nào.

## Kết luận

Impact đối với integrity là hậu quả khi thông tin, dữ liệu hoặc trạng thái hệ thống không còn chính xác, đầy đủ, nhất quán hay đáng tin cậy. Tác động có thể vượt xa bản ghi bị sửa đổi ban đầu vì dữ liệu thường được sử dụng trong giao dịch, báo cáo, quyết định và các hệ thống phụ thuộc.

Để đánh giá đúng, tổ chức cần mô tả kịch bản cụ thể, xác định phạm vi và luồng dữ liệu, xem xét nhiều chiều hậu quả, thời gian phát hiện, khả năng khôi phục và bằng chứng về kiểm soát. Việc phân biệt impact với likelihood, cũng như tác động vốn có với tác động còn lại, giúp risk owner hiểu mức hậu quả và lựa chọn biện pháp phù hợp. Khi được ghi nhận nhất quán và liên kết với tài sản, kiểm soát cùng hồ sơ bằng chứng, đánh giá integrity impact hỗ trợ quyết định quản trị và cải thiện khả năng bảo vệ dữ liệu đáng tin cậy.
