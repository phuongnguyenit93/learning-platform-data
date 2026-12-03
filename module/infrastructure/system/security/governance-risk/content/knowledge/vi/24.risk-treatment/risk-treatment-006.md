# Chọn treatment theo mục tiêu

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích mối liên hệ giữa mục tiêu xử lý rủi ro, khẩu vị rủi ro và phương án treatment.
- Phân biệt các lựa chọn xử lý: tránh, thay đổi rủi ro, chia sẻ/chuyển giao và duy trì rủi ro.
- Chọn phương án dựa trên nguyên nhân, khả năng xảy ra, tác động, mức rủi ro mục tiêu và điều kiện thực tế.
- So sánh lợi ích, chi phí, tính khả thi, thời gian và rủi ro phát sinh của các phương án.
- Xây dựng kế hoạch xử lý có chủ sở hữu, nguồn lực, thời hạn, chỉ số và tiêu chí hoàn tất.
- Đánh giá rủi ro còn lại và trình phê duyệt khi rủi ro vượt thẩm quyền hoặc khẩu vị.

## 1. Chọn treatment bắt đầu từ mục tiêu

Xử lý rủi ro (risk treatment) là quá trình lựa chọn và triển khai các biện pháp để thay đổi rủi ro. Trong quản trị rủi ro an toàn thông tin, mục tiêu xử lý cần xuất phát từ điều tổ chức muốn bảo vệ hoặc duy trì: bảo mật dữ liệu, tính toàn vẹn của giao dịch, tính sẵn sàng của dịch vụ, tuân thủ nghĩa vụ, an toàn của con người hoặc khả năng đạt mục tiêu nghiệp vụ.

Một phương án treatment chỉ có ý nghĩa khi trả lời được câu hỏi: sau khi thực hiện, trạng thái rủi ro cần thay đổi như thế nào để phù hợp với mục tiêu và giới hạn đã được phê duyệt? Nếu mục tiêu là giảm nguy cơ lộ dữ liệu khách hàng, biện pháp cần tác động đến đường truy cập, quyền, khả năng lấy dữ liệu hoặc hậu quả của việc lộ dữ liệu. Nếu mục tiêu là duy trì dịch vụ thanh toán, chỉ tăng cường bảo mật thông tin mà không cải thiện khả năng phục hồi có thể chưa giải quyết đúng vấn đề.

Không nên chọn một biện pháp chỉ vì tổ chức đã có sẵn công cụ hoặc vì biện pháp đó quen thuộc. Cần hiểu kịch bản rủi ro, nguyên nhân, tài sản chịu ảnh hưởng, mức rủi ro hiện tại và mức rủi ro tổ chức muốn đạt được. Từ đó mới so sánh các lựa chọn và xác định biện pháp phù hợp.

Ví dụ, nếu một hệ thống quản lý hồ sơ nhân sự có nguy cơ truy cập trái phép do tài khoản dùng chung, mục tiêu có thể là giảm khả năng truy cập không được quy trách nhiệm và bảo đảm mọi hành động nhạy cảm được truy vết. Các lựa chọn gồm loại bỏ tài khoản dùng chung, cấp danh tính riêng, áp dụng xác thực mạnh, giới hạn quyền và giám sát. Nếu mục tiêu là ngừng hoàn toàn việc xử lý dữ liệu trong một ứng dụng không còn cần thiết, lựa chọn phù hợp có thể là chấm dứt ứng dụng và xử lý dữ liệu theo quy trình lưu giữ, xóa được phê duyệt.

## 2. Xác định mục tiêu xử lý rủi ro

Trước khi chọn treatment, cần chuyển đánh giá rủi ro thành một kết quả mong muốn có thể kiểm tra. Mục tiêu nên gắn với kịch bản cụ thể, mức rủi ro mục tiêu, thời hạn và tiêu chí xác nhận.

### 2.1. Làm rõ điều cần bảo vệ

Xác định mục tiêu nghiệp vụ và thuộc tính tài sản bị đe dọa. Với thông tin và hệ thống, thường xem xét:

- **Bảo mật:** chỉ người hoặc hệ thống được phép mới có thể truy cập thông tin.
- **Toàn vẹn:** dữ liệu và cấu hình được duy trì chính xác, đầy đủ và có thể phát hiện thay đổi trái phép.
- **Sẵn sàng:** dịch vụ và dữ liệu có thể được truy cập khi cần theo yêu cầu nghiệp vụ.
- **Tuân thủ và quyền riêng tư:** hoạt động xử lý đáp ứng nghĩa vụ pháp lý, hợp đồng và chính sách.
- **Khả năng phục hồi:** tổ chức có thể phát hiện, ứng phó, khôi phục và duy trì hoạt động trong giới hạn chấp nhận được.

Một kịch bản có thể ảnh hưởng nhiều mục tiêu cùng lúc. Chẳng hạn, mã độc mã hóa máy chủ vừa ảnh hưởng tính sẵn sàng, vừa có thể ảnh hưởng tính toàn vẹn và bảo mật nếu dữ liệu bị đánh cắp trước đó. Mục tiêu xử lý cần bao quát những hậu quả quan trọng, không chỉ xử lý biểu hiện dễ nhìn thấy nhất.

### 2.2. Xác định mức rủi ro mục tiêu

Mức rủi ro mục tiêu (target risk) là trạng thái rủi ro tổ chức dự kiến đạt được sau khi các biện pháp xử lý được triển khai và hoạt động như thiết kế. Mức này cần phù hợp với khẩu vị, dung sai và giới hạn rủi ro đã được phê duyệt.

Ví dụ:

| Trạng thái | Ví dụ đối với rủi ro truy cập trái phép vào dữ liệu nhân sự |
|---|---|
| Rủi ro hiện tại | Nhiều tài khoản dùng chung, quyền chưa được rà soát; khả năng truy cập không được quy trách nhiệm ở mức cao |
| Mục tiêu xử lý | Mỗi người dùng có danh tính riêng, quyền theo vai trò và mọi truy cập nhạy cảm được ghi nhận |
| Rủi ro mục tiêu | Khả năng truy cập trái phép giảm xuống mức phù hợp với khẩu vị; tác động còn lại được kiểm soát bằng giám sát và ứng phó |
| Tiêu chí xác nhận | Không còn tài khoản dùng chung trong phạm vi, quyền được chủ sở hữu phê duyệt, nhật ký được kiểm tra và cảnh báo được thử nghiệm |

Không đặt mức rủi ro mục tiêu chỉ để làm cho bảng điểm trông thấp hơn. Mức mục tiêu cần có căn cứ về hiệu lực dự kiến của biện pháp và được xác nhận bởi chủ sở hữu rủi ro. Nếu mức rủi ro mục tiêu vẫn vượt khẩu vị hoặc giới hạn, cần xem xét phương án bổ sung, thay đổi hoạt động hoặc trình cấp có thẩm quyền.

### 2.3. Xác định điều kiện bắt buộc

Một số yêu cầu không thể được đánh đổi bằng chi phí hoặc lợi ích kinh doanh. Ví dụ, nghĩa vụ pháp lý, điều khoản hợp đồng, yêu cầu bảo vệ dữ liệu hoặc chính sách bắt buộc có thể giới hạn những phương án được phép lựa chọn. Trước khi so sánh, cần xác định:

- Những yêu cầu pháp lý, quy định và hợp đồng áp dụng.
- Những giới hạn hoặc nguyên tắc cấp tổ chức không được vi phạm.
- Mức độ rủi ro không được phép chấp nhận theo khẩu vị hoặc thẩm quyền.
- Các thời hạn bắt buộc, cam kết dịch vụ và điều kiện thông báo.
- Những phụ thuộc kỹ thuật hoặc nghiệp vụ khiến một phương án không khả thi.

## 3. Các lựa chọn xử lý rủi ro

Các lựa chọn thường gặp gồm tránh rủi ro, thay đổi rủi ro bằng biện pháp kiểm soát, chia sẻ hoặc chuyển giao một phần rủi ro, và duy trì rủi ro bằng quyết định chấp nhận. Tổ chức có thể kết hợp nhiều lựa chọn trong một kế hoạch.

### 3.1. Tránh rủi ro (avoid)

Tránh rủi ro là không bắt đầu, dừng hoặc thay đổi hoạt động tạo ra rủi ro khi không thể đưa rủi ro về mức phù hợp bằng các lựa chọn khác hoặc khi lợi ích của hoạt động không còn tương xứng với rủi ro.

Ví dụ:

- Không triển khai một dịch vụ xử lý dữ liệu nếu không thể đáp ứng yêu cầu bảo vệ bắt buộc.
- Ngừng sử dụng ứng dụng lỗi thời không còn được hỗ trợ và không thể gia cố an toàn.
- Loại bỏ một kết nối từ xa không còn cần thiết.
- Dừng một quy trình chia sẻ dữ liệu với đối tác khi không có căn cứ hoặc cơ chế bảo vệ phù hợp.

Tránh rủi ro có thể loại bỏ một kịch bản cụ thể, nhưng quyết định dừng hoạt động có thể tạo ra rủi ro khác như gián đoạn dịch vụ, chi phí chuyển đổi, mất doanh thu hoặc ảnh hưởng hợp đồng. Cần đánh giá cả rủi ro phát sinh do việc dừng và kế hoạch chuyển tiếp.

### 3.2. Thay đổi rủi ro (modify)

Thay đổi rủi ro là triển khai biện pháp làm giảm khả năng xảy ra, giảm tác động hoặc cả hai. Đây là lựa chọn thường gặp trong an toàn thông tin.

**Giảm khả năng xảy ra** có thể gồm:

- Vá lỗ hổng, cập nhật phần mềm và gia cố cấu hình.
- Áp dụng xác thực đa yếu tố, quyền tối thiểu và phân tách nhiệm vụ.
- Phân đoạn mạng, giới hạn truy cập và loại bỏ dịch vụ không cần thiết.
- Kiểm thử thay đổi, kiểm soát phát hành và rà soát mã nguồn.
- Đào tạo người dùng, xác minh yêu cầu và tăng kiểm soát quy trình.

**Giảm tác động** có thể gồm:

- Sao lưu độc lập và kiểm thử khôi phục.
- Phân đoạn dữ liệu để giới hạn phạm vi bị ảnh hưởng.
- Mã hóa và quản lý khóa phù hợp để giảm khả năng sử dụng dữ liệu bị lấy cắp.
- Giám sát, phát hiện, cô lập và ứng phó sự cố kịp thời.
- Duy trì phương án thay thế, dự phòng và quy trình liên tục kinh doanh.

Không phải mọi biện pháp đều làm giảm cả khả năng và tác động. Vá lỗi có thể giảm khả năng khai thác lỗ hổng cụ thể, nhưng không nhất thiết giảm hậu quả nếu một tài khoản hợp lệ bị lạm dụng. Sao lưu có thể giảm tác động của mất dữ liệu nhưng không ngăn dữ liệu bị tiết lộ. Cần xác định rõ biện pháp tác động đến phần nào của kịch bản.

### 3.3. Chia sẻ hoặc chuyển giao rủi ro (share/transfer)

Chia sẻ rủi ro là phân bổ một phần hậu quả, trách nhiệm thực hiện hoặc năng lực xử lý cho bên khác thông qua hợp đồng, bảo hiểm, dịch vụ thuê ngoài hoặc thỏa thuận hợp tác.

Ví dụ:

- Mua bảo hiểm an ninh mạng để hỗ trợ một phần chi phí phục hồi hoặc trách nhiệm được bảo hiểm.
- Thuê nhà cung cấp dịch vụ giám sát an ninh để tăng năng lực phát hiện.
- Sử dụng dịch vụ lưu trữ có cam kết về sao lưu, phục hồi và mức dịch vụ.
- Thỏa thuận với đối tác về trách nhiệm bảo vệ dữ liệu, thông báo sự cố và hỗ trợ ứng phó.

Chuyển giao không có nghĩa tổ chức hết trách nhiệm. Tổ chức vẫn có thể chịu nghĩa vụ pháp lý, trách nhiệm với khách hàng, trách nhiệm giám sát nhà cung cấp và hậu quả uy tín. Hợp đồng cũng không bảo đảm bên kia có năng lực thực hiện khi khủng hoảng xảy ra. Cần thẩm định nhà cung cấp, xem xét điều khoản, giới hạn trách nhiệm, ngoại lệ, phạm vi bảo hiểm, thời hạn thông báo và khả năng thực thi.

### 3.4. Duy trì hoặc chấp nhận rủi ro (retain/accept)

Duy trì rủi ro là quyết định có chủ đích giữ lại rủi ro sau khi đã xem xét các lựa chọn. Việc này có thể phù hợp khi mức rủi ro nằm trong khẩu vị, chi phí xử lý không tương xứng với lợi ích, không có biện pháp khả thi hơn hoặc tổ chức cần một khoảng thời gian chuyển tiếp có kiểm soát.

Chấp nhận rủi ro phải có:

- Mô tả rõ kịch bản và mức rủi ro còn lại.
- Căn cứ vì sao rủi ro được giữ lại và các phương án đã xem xét.
- Người có thẩm quyền phê duyệt theo ma trận thẩm quyền.
- Thời hạn hoặc điều kiện xem xét lại.
- Biện pháp giám sát, dự phòng và hành động nếu rủi ro tăng.

Không được dùng quyết định chấp nhận nội bộ để miễn trừ nghĩa vụ pháp lý, yêu cầu bắt buộc hoặc điều kiện hợp đồng. Nếu rủi ro vượt khẩu vị hay giới hạn, phải trình cấp có thẩm quyền hoặc thay đổi hoạt động để đưa rủi ro về mức cho phép.

## 4. Liên kết mục tiêu với lựa chọn treatment

Một mục tiêu có thể được hỗ trợ bởi nhiều phương án. Bảng dưới đây minh họa cách liên kết giữa vấn đề, mục tiêu và lựa chọn.

| Mục tiêu cần đạt | Lựa chọn treatment có thể phù hợp | Câu hỏi kiểm tra |
|---|---|---|
| Không tiếp tục một hoạt động có rủi ro không thể kiểm soát | Tránh | Có thể dừng hoặc thay đổi hoạt động mà không tạo hậu quả lớn hơn không? |
| Giảm khả năng khai thác lỗ hổng | Thay đổi rủi ro | Biện pháp có loại bỏ lỗ hổng hoặc chặn được đường khai thác thực tế không? |
| Giảm phạm vi và thời gian gián đoạn | Thay đổi rủi ro | Có phương án dự phòng, cô lập và phục hồi đã kiểm thử không? |
| Chia sẻ một phần chi phí hoặc năng lực xử lý | Chia sẻ/chuyển giao | Phạm vi trách nhiệm, ngoại lệ và năng lực của bên nhận có được xác minh không? |
| Giữ rủi ro trong giới hạn đã phê duyệt | Duy trì/chấp nhận | Rủi ro có trong khẩu vị, đúng thẩm quyền và có giám sát hay không? |

Khi mục tiêu có nhiều chiều, có thể cần kết hợp phương án. Ví dụ, tổ chức có thể thuê nhà cung cấp lưu trữ để chia sẻ năng lực vận hành, đồng thời mã hóa dữ liệu, quản lý khóa độc lập và kiểm thử kế hoạch thoát dịch vụ. Chỉ ký hợp đồng với nhà cung cấp không đủ để đạt mục tiêu bảo vệ dữ liệu.

## 5. Quy trình chọn phương án treatment

### Bước 1: Xác nhận rủi ro cần xử lý

Rà soát mã rủi ro, kịch bản, tài sản, chủ sở hữu, nguyên nhân, khả năng xảy ra, tác động, mức rủi ro hiện tại và bằng chứng. Xác định đánh giá còn hiệu lực hay đã thay đổi do sự cố, công nghệ, nhà cung cấp hoặc kiểm soát mới.

Không nên lập kế hoạch xử lý chỉ từ một tiêu đề như “rủi ro ransomware” hoặc “rủi ro lộ dữ liệu”. Cần biết đường xâm nhập, tài sản, hậu quả và điều kiện khiến kịch bản xảy ra.

### Bước 2: Xác định mục tiêu và mức rủi ro mục tiêu

Mô tả kết quả mong muốn theo cách có thể xác nhận. Ví dụ: “Giảm số tài khoản đặc quyền không được quản lý về không trong phạm vi hệ thống thanh toán và bảo đảm mọi tài khoản khẩn cấp được phê duyệt, giám sát, rà soát hằng quý.” Mục tiêu nên nêu phạm vi, thời hạn, mức rủi ro dự kiến và tiêu chí nghiệm thu.

### Bước 3: Xác định các ràng buộc

Kiểm tra yêu cầu pháp lý, hợp đồng, khẩu vị, ngân sách, năng lực kỹ thuật, nguồn nhân lực, thời gian gián đoạn cho phép và phụ thuộc với các dự án khác. Loại bỏ các phương án không đáp ứng yêu cầu bắt buộc hoặc không thể triển khai an toàn.

### Bước 4: Đề xuất nhiều phương án

Đưa ra các lựa chọn thực tế, bao gồm phương án kết hợp. Mỗi phương án cần mô tả biện pháp, phạm vi, cơ chế tác động đến rủi ro, điều kiện tiên quyết và rủi ro mới có thể phát sinh.

Không mặc định chỉ có một giải pháp kỹ thuật. Một rủi ro có thể được xử lý bằng thay đổi quy trình, giảm dữ liệu thu thập, điều chỉnh hợp đồng, thay nhà cung cấp, tăng năng lực phục hồi hoặc dừng một chức năng.

### Bước 5: So sánh lợi ích, chi phí và tính khả thi

Đánh giá mỗi phương án theo các tiêu chí:

- Mức giảm khả năng xảy ra và/hoặc tác động.
- Mức độ đáp ứng khẩu vị và mức rủi ro mục tiêu.
- Chi phí đầu tư, vận hành, chuyển đổi và bảo trì.
- Thời gian triển khai và thời gian rủi ro tiếp tục tồn tại.
- Năng lực, nguồn lực và sự phụ thuộc vào nhà cung cấp.
- Tác động đến trải nghiệm người dùng và hoạt động nghiệp vụ.
- Rủi ro mới do chính biện pháp tạo ra.
- Khả năng kiểm chứng hiệu lực và duy trì lâu dài.

### Bước 6: Chọn phương án và xác định người phê duyệt

Chọn phương án phù hợp nhất với mục tiêu, khẩu vị và ràng buộc. Ghi rõ lý do lựa chọn, phương án bị loại và đánh đổi được chấp nhận. Xác định người phê duyệt theo mức rủi ro, phạm vi ảnh hưởng và thẩm quyền ngân sách.

### Bước 7: Lập kế hoạch triển khai

Chuyển lựa chọn thành các hành động cụ thể, có người chịu trách nhiệm, thời hạn, nguồn lực, phụ thuộc, sản phẩm bàn giao và bằng chứng hoàn tất. Với biện pháp lớn, chia thành các mốc để giảm rủi ro trong thời gian chuyển đổi.

### Bước 8: Kiểm chứng và đánh giá rủi ro còn lại

Sau triển khai, xác minh biện pháp đã hoạt động đúng phạm vi và có hiệu lực. Đánh giá lại khả năng, tác động và rủi ro còn lại dựa trên bằng chứng. Nếu mức còn lại vượt khẩu vị hoặc mục tiêu, cần bổ sung biện pháp hoặc trình quyết định theo thẩm quyền.

## 6. So sánh phương án theo giá trị và tính khả thi

Một phương án có hiệu quả kỹ thuật cao nhưng triển khai quá lâu có thể để tổ chức tiếp tục phơi nhiễm trong thời gian dài. Một phương án rẻ nhưng không xử lý nguyên nhân có thể tạo chi phí vận hành lặp lại. Vì vậy, cần đánh giá cả kết quả và khả năng thực hiện.

Ví dụ bảng so sánh cho rủi ro truy cập trái phép vào hệ thống lưu trữ hồ sơ:

| Phương án | Lợi ích chính | Chi phí/đánh đổi | Điều kiện cần kiểm tra |
|---|---|---|---|
| A. Vá và gia cố hệ thống hiện tại | Giảm lỗ hổng và bề mặt tấn công | Cần cửa sổ bảo trì, kiểm thử tương thích | Bản vá có xử lý đúng điểm yếu; có thể quay lui nếu lỗi |
| B. Thay nền tảng lưu trữ | Có thể loại bỏ hạn chế kiến trúc cũ và cải thiện kiểm soát | Chi phí chuyển đổi cao, rủi ro di trú và gián đoạn | Khả năng di trú, quyền truy cập, tính toàn vẹn và kế hoạch thoát |
| C. Thuê dịch vụ quản lý lưu trữ | Bổ sung năng lực vận hành và giám sát | Phụ thuộc nhà cung cấp, chi phí định kỳ và rủi ro hợp đồng | Thẩm định nhà cung cấp, vị trí dữ liệu, quyền kiểm toán và thông báo sự cố |
| D. Giới hạn chức năng và phạm vi truy cập | Giảm phơi nhiễm nhanh trong thời gian chuyển tiếp | Có thể giảm tiện ích hoặc tăng thao tác thủ công | Đơn vị nghiệp vụ xác nhận phạm vi có thể hạn chế và thời hạn áp dụng |
| E. Chấp nhận rủi ro có thời hạn | Tránh gián đoạn tức thời khi chưa thể triển khai phương án | Rủi ro tiếp tục tồn tại và cần giám sát chặt | Phải đúng thẩm quyền, có lý do, biện pháp bù đắp và ngày hết hạn |

Không nên chấm điểm các tiêu chí bằng cảm tính rồi cộng lại mà không định nghĩa trọng số. Nếu dùng mô hình so sánh có trọng số, tổ chức cần thống nhất tiêu chí, cách chấm và người phê duyệt. Một số điều kiện bắt buộc có thể loại một phương án ngay cả khi tổng điểm hấp dẫn.

### 6.1. Đánh giá chi phí và lợi ích

Chi phí treatment không chỉ là giá mua công cụ. Cần tính cả chi phí triển khai, tích hợp, đào tạo, vận hành, giám sát, bảo trì, chuyển đổi, gián đoạn và thoát khỏi dịch vụ. Lợi ích có thể gồm giảm tổn thất dự kiến, giảm thời gian ngừng hoạt động, giảm nghĩa vụ phát sinh, tăng khả năng phát hiện và cải thiện niềm tin của khách hàng.

Không phải lợi ích nào cũng quy đổi chính xác thành tiền. Khi khó lượng hóa, ghi nhận bằng tiêu chí định tính có căn cứ, chẳng hạn mức giảm phạm vi dữ liệu bị ảnh hưởng, thời gian phục hồi hoặc mức độ đáp ứng nghĩa vụ.

### 6.2. Xem xét rủi ro phát sinh từ treatment

Biện pháp xử lý có thể tạo rủi ro mới. Ví dụ, triển khai xác thực mạnh có thể gây gián đoạn nếu không có quy trình khôi phục tài khoản; chuyển dữ liệu sang nhà cung cấp mới có thể tạo rủi ro di trú; tập trung giám sát vào một nền tảng có thể tạo điểm phụ thuộc mới; mã hóa dữ liệu có thể làm mất khả năng khôi phục nếu khóa bị mất.

Mỗi phương án cần có bước nhận diện rủi ro phát sinh, đánh giá và kế hoạch kiểm soát. Rủi ro phát sinh có thể cần được ghi thành kịch bản riêng trong hồ sơ quản trị rủi ro.

## 7. Kế hoạch treatment cần có gì?

Một kế hoạch xử lý rủi ro nên đủ rõ để người thực hiện biết phải làm gì và người giám sát có thể xác nhận kết quả.

| Trường thông tin | Nội dung |
|---|---|
| Mã rủi ro | Liên kết với hồ sơ rủi ro đã đánh giá |
| Mục tiêu xử lý | Kết quả mong muốn và mức rủi ro mục tiêu |
| Lựa chọn treatment | Tránh, thay đổi, chia sẻ/chuyển giao, duy trì hoặc kết hợp |
| Biện pháp cụ thể | Kiểm soát, thay đổi quy trình, hợp đồng, công nghệ hoặc hoạt động cần thực hiện |
| Chủ sở hữu hành động | Người chịu trách nhiệm hoàn thành từng hành động |
| Người phê duyệt | Cấp có thẩm quyền đối với kế hoạch và rủi ro còn lại |
| Nguồn lực và ngân sách | Nhân sự, công cụ, chi phí và thời gian cần thiết |
| Mốc thời gian | Ngày bắt đầu, mốc trung gian, hạn hoàn thành và ngày rà soát |
| Phụ thuộc | Hệ thống, nhà cung cấp, dự án hoặc quyết định khác cần có trước |
| Chỉ số và bằng chứng | Cách kiểm tra triển khai và hiệu lực của biện pháp |
| Rủi ro phát sinh | Rủi ro mới do treatment tạo ra và cách xử lý |
| Rủi ro còn lại | Mức dự kiến và kết quả đánh giá sau khi triển khai |
| Trạng thái | Chưa bắt đầu, đang thực hiện, chờ xác minh, hoàn tất hoặc quá hạn |

Kế hoạch cần được cập nhật khi phạm vi, thời hạn, nguồn lực hoặc hiệu lực kiểm soát thay đổi. Việc hoàn thành một nhiệm vụ không tự động có nghĩa rủi ro đã được xử lý; cần kiểm chứng kết quả và đánh giá lại rủi ro.

## 8. Ví dụ thực hành: chọn treatment cho dữ liệu khách hàng

Một doanh nghiệp lưu dữ liệu khách hàng trên nền tảng đám mây. Đánh giá cho thấy một số tài khoản có quyền rộng, quyền truy cập chưa được rà soát thường xuyên và nhật ký chưa được giám sát đầy đủ. Kịch bản rủi ro là tài khoản bị chiếm quyền có thể truy cập và lấy dữ liệu khách hàng. Tác động tiềm tàng gồm lộ thông tin cá nhân, chi phí ứng phó, nghĩa vụ thông báo và mất niềm tin.

**Mục tiêu xử lý:** giảm khả năng truy cập trái phép, giới hạn lượng dữ liệu có thể bị lấy, phát hiện hành vi bất thường và bảo đảm có thể ứng phó kịp thời. Mức rủi ro mục tiêu phải nằm trong khẩu vị đã được phê duyệt.

**Các phương án được xem xét:**

1. **Thay đổi rủi ro:** loại bỏ tài khoản không cần thiết, cấp danh tính riêng, áp dụng xác thực đa yếu tố, quyền tối thiểu và rà soát quyền định kỳ.
2. **Giảm tác động:** phân loại dữ liệu, giới hạn xuất dữ liệu, mã hóa phù hợp, tách vùng lưu trữ và kiểm soát khóa.
3. **Tăng khả năng phát hiện:** bật nhật ký đầy đủ, tập trung cảnh báo truy cập bất thường và kiểm thử quy trình phản ứng.
4. **Chia sẻ một phần rủi ro:** đánh giá lại hợp đồng và năng lực bảo mật của nhà cung cấp, yêu cầu hỗ trợ điều tra, thông báo sự cố và bằng chứng kiểm soát.
5. **Tránh một phần hoạt động:** ngừng thu thập các trường dữ liệu không còn cần thiết và xóa dữ liệu hết thời hạn lưu giữ theo quy trình được duyệt.

**Lựa chọn:** kết hợp các biện pháp thay đổi rủi ro, giảm tác động và cải thiện phát hiện. Việc thuê nhà cung cấp không thay thế trách nhiệm của doanh nghiệp đối với dữ liệu. Dừng thu thập dữ liệu dư thừa cũng giúp giảm phạm vi hậu quả. Nếu có tài khoản chưa thể loại bỏ ngay do phụ thuộc kỹ thuật, cần áp dụng quyền giới hạn, giám sát tăng cường và ngoại lệ có thời hạn.

**Kế hoạch và kiểm chứng:** chủ sở hữu nền tảng chịu trách nhiệm loại bỏ tài khoản dư thừa và cấu hình xác thực; chủ sở hữu dữ liệu phê duyệt vai trò truy cập; nhóm an toàn thông tin xác minh nhật ký và cảnh báo; bộ phận pháp chế/mua sắm rà soát điều khoản nhà cung cấp. Bằng chứng hoàn tất gồm danh sách tài khoản, kết quả rà soát quyền, cấu hình xác thực, thử nghiệm cảnh báo, biên bản kiểm tra xuất dữ liệu và quyết định phê duyệt.

Sau khi triển khai, tổ chức đánh giá lại khả năng và tác động dựa trên bằng chứng. Nếu quyền đã được thu hẹp nhưng dữ liệu vẫn có thể bị xuất hàng loạt qua một tài khoản hợp lệ, cần xem xét thêm giới hạn xuất, phát hiện bất thường và kiểm soát quy trình. Chỉ đóng kế hoạch khi mục tiêu đạt được hoặc rủi ro còn lại đã được người có thẩm quyền quyết định.

## 9. Quản lý rủi ro còn lại và quyết định chấp nhận

Rủi ro còn lại (residual risk) là phần rủi ro vẫn tồn tại sau khi các biện pháp xử lý đã được triển khai. Nó có thể xuất hiện do giới hạn kỹ thuật, chi phí, phụ thuộc, yếu tố con người hoặc vì không thể loại bỏ hoàn toàn sự bất định.

Khi đánh giá rủi ro còn lại:

- Xác minh biện pháp đã triển khai đúng phạm vi và có bằng chứng vận hành.
- Đánh giá lại khả năng xảy ra và tác động theo cùng phương pháp đã dùng trước đó.
- Xem xét rủi ro phát sinh do treatment.
- So sánh với khẩu vị, dung sai và giới hạn đã phê duyệt.
- Xác định người có thẩm quyền chấp nhận hoặc yêu cầu xử lý bổ sung.
- Ghi thời hạn, điều kiện xem xét lại và chỉ số theo dõi.

Phân biệt rủi ro mục tiêu với rủi ro còn lại thực tế. Rủi ro mục tiêu là dự kiến trong kế hoạch; rủi ro còn lại chỉ được ghi nhận sau khi kiểm soát được triển khai và kiểm chứng. Không giảm điểm rủi ro chỉ vì kế hoạch đã được phê duyệt hoặc công cụ đã được mua.

Nếu rủi ro còn lại nằm trong khẩu vị, người có thẩm quyền vẫn cần xác nhận theo quy trình tổ chức. Nếu vượt khẩu vị hoặc giới hạn, phải bổ sung treatment, thay đổi hoạt động hoặc trình cấp cao hơn. Việc chấp nhận cần có thời hạn và được rà soát khi điều kiện thay đổi.

## 10. Theo dõi hiệu quả treatment

Theo dõi không chỉ để biết hành động đã hoàn tất hay chưa mà còn để xác nhận rủi ro có thực sự giảm. Nên kết hợp chỉ số thực hiện và chỉ số kết quả.

| Loại chỉ số | Ví dụ | Điều cần chứng minh |
|---|---|---|
| Tiến độ | Tỷ lệ hành động hoàn thành đúng hạn | Kế hoạch đang được triển khai theo cam kết |
| Bao phủ | Tỷ lệ tài khoản đặc quyền đã được rà soát | Biện pháp áp dụng đến đúng phạm vi cần kiểm soát |
| Hiệu lực | Tỷ lệ cảnh báo được kiểm thử thành công | Kiểm soát hoạt động theo mục tiêu thiết kế |
| Kết quả rủi ro | Số tài khoản có quyền vượt nhu cầu; số truy cập bất thường chưa được xử lý | Mức phơi nhiễm hoặc khả năng xảy ra đang giảm |
| Phục hồi | Thời gian khôi phục thực tế trong diễn tập | Tác động và thời gian gián đoạn có thể được hạn chế |
| Ngoại lệ | Số ngoại lệ quá hạn hoặc chưa có phê duyệt | Rủi ro còn lại được quản lý đúng thẩm quyền |

Chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, người chịu trách nhiệm và ngưỡng kích hoạt hành động. Một tỷ lệ hoàn thành cao không chứng minh treatment hiệu quả nếu biện pháp không tác động đến nguyên nhân hoặc không được vận hành đúng cách.

Rà soát kế hoạch khi có sự cố, thay đổi kiến trúc, thay đổi nhà cung cấp, phát hiện kiểm toán, thay đổi pháp lý hoặc khi chỉ số cho thấy kiểm soát suy giảm. Nếu biện pháp không đạt mục tiêu, cần điều chỉnh kế hoạch và đánh giá lại rủi ro.

## 11. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu rủi ro | Đề xuất mục tiêu, lựa chọn phương án, theo dõi rủi ro và chịu trách nhiệm về đề xuất chấp nhận |
| Chủ sở hữu tài sản/quy trình | Xác định yêu cầu bảo vệ, phạm vi, mức độ trọng yếu và tác động nghiệp vụ |
| Người thực hiện hành động | Triển khai biện pháp, cung cấp bằng chứng và báo cáo sai lệch |
| Nhóm an toàn thông tin/quản lý rủi ro | Tư vấn phương pháp, đánh giá tính phù hợp, theo dõi chỉ số và thách thức giả định |
| Mua sắm/pháp chế/quản lý nhà cung cấp | Rà soát điều khoản, nghĩa vụ, bảo hiểm, trách nhiệm và khả năng thực thi |
| Lãnh đạo có thẩm quyền | Phê duyệt kế hoạch, ngân sách, ngoại lệ và chấp nhận rủi ro theo giới hạn được giao |
| Kiểm toán nội bộ | Đánh giá độc lập về thiết kế, triển khai và hiệu lực của cơ chế xử lý |

Người thực hiện kiểm soát không mặc nhiên có quyền chấp nhận rủi ro còn lại. Bộ phận tư vấn không thay thế trách nhiệm của chủ sở hữu rủi ro. Cần phân định người đề xuất, người phê duyệt, người thực hiện và người xác minh để tránh xung đột vai trò.

## 12. Những sai lầm thường gặp

- **Chọn công cụ trước khi xác định mục tiêu:** mua giải pháp quen thuộc nhưng không xử lý nguyên nhân hoặc hậu quả của kịch bản.
- **Chỉ tập trung giảm khả năng xảy ra:** bỏ qua biện pháp hạn chế tác động, phát hiện và phục hồi.
- **Coi chuyển giao là hết trách nhiệm:** không giám sát nhà cung cấp, điều khoản hợp đồng và nghĩa vụ còn lại.
- **Chấp nhận rủi ro không đúng thẩm quyền:** không đối chiếu khẩu vị, giới hạn và ma trận phê duyệt.
- **Không xem xét rủi ro phát sinh:** biện pháp mới tạo điểm lỗi, phụ thuộc hoặc gián đoạn khác.
- **Đánh giá rủi ro mục tiêu như kết quả:** giảm điểm trước khi biện pháp được triển khai và kiểm chứng.
- **Thiếu chủ sở hữu và thời hạn:** kế hoạch tồn tại trên giấy nhưng không ai chịu trách nhiệm hoàn thành.
- **Dùng tỷ lệ hoàn thành làm bằng chứng duy nhất:** không xác minh kiểm soát hoạt động và rủi ro có giảm hay không.
- **Không quản lý ngoại lệ:** để biện pháp tạm thời kéo dài mà không có hạn chót hoặc phê duyệt lại.
- **Không đánh giá lại sau thay đổi:** tiếp tục dùng phương án cũ dù rủi ro, công nghệ hoặc bối cảnh đã khác.

## 13. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức dùng máy chủ tại chỗ để lưu hồ sơ hợp đồng. Máy chủ đã hết thời hạn hỗ trợ, có lỗ hổng chưa được vá và quyền truy cập chưa được rà soát. Bộ phận nghiệp vụ vẫn cần dữ liệu trong sáu tháng để hoàn tất chuyển đổi sang hệ thống mới. Việc tắt máy chủ ngay sẽ làm gián đoạn quy trình và có thể ảnh hưởng nghĩa vụ lưu trữ.

Hãy thực hiện các yêu cầu sau:

1. Xác định mục tiêu xử lý trong sáu tháng chuyển tiếp và trạng thái rủi ro mục tiêu.
2. Đề xuất ít nhất ba phương án treatment, trong đó có thể kết hợp tránh, thay đổi, chia sẻ hoặc duy trì rủi ro.
3. So sánh lợi ích, chi phí, thời gian, tính khả thi và rủi ro phát sinh của từng phương án.
4. Xác định biện pháp tạm thời cần triển khai ngay để giảm phơi nhiễm.
5. Xác định chủ sở hữu hành động, người phê duyệt ngoại lệ và bằng chứng cần có.
6. Nêu cách đánh giá rủi ro còn lại và điều kiện chấm dứt máy chủ cũ.

Một phương án tốt có thể giới hạn truy cập vào máy chủ, cô lập mạng, sao lưu và kiểm thử khôi phục, tăng giám sát, rà soát tài khoản, đồng thời lập kế hoạch di trú có thời hạn. Việc duy trì máy chủ trong sáu tháng cần có căn cứ nghiệp vụ, đánh giá rủi ro, biện pháp bù đắp, người có thẩm quyền phê duyệt và mốc rà soát. Khi hệ thống mới được xác nhận đầy đủ, cần chuyển dữ liệu, đối soát, xử lý lưu giữ và ngừng máy chủ cũ theo quy trình được duyệt.

## Kết luận

Chọn treatment theo mục tiêu giúp tổ chức tập trung vào kết quả cần đạt thay vì triển khai biện pháp theo thói quen. Người đánh giá cần hiểu kịch bản, xác định mức rủi ro mục tiêu, xem xét ràng buộc, so sánh các lựa chọn tránh, thay đổi, chia sẻ hoặc duy trì rủi ro, rồi lập kế hoạch có chủ sở hữu và bằng chứng. Sau triển khai, phải kiểm chứng hiệu lực, đánh giá rủi ro còn lại và bảo đảm mọi quyết định chấp nhận nằm trong khẩu vị và thẩm quyền được phê duyệt.
