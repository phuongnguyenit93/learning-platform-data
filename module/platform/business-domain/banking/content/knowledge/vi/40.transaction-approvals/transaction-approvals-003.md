# Phê duyệt theo số tiền, đồng tiền và loại nghiệp vụ

Phê duyệt giao dịch ngân hàng là quyết định cho phép một chỉ thị được thực hiện trong phạm vi quyền hạn đã được cấp. Quyết định phải dựa trên ít nhất ba yếu tố: **giá trị giao dịch**, **đồng tiền và giá trị quy đổi**, và **loại nghiệp vụ/rủi ro của giao dịch**. Một khoản chuyển tiền có giá trị nhỏ vẫn có thể cần phê duyệt bổ sung nếu liên quan đến ngoại tệ, tài khoản bị hạn chế hoặc người thụ hưởng rủi ro cao. Ngược lại, một giao dịch lớn không được chia nhỏ chỉ để nằm dưới ngưỡng phê duyệt.

Thẩm quyền phê duyệt phải được xác định theo chính sách có hiệu lực, chức danh, đơn vị, sản phẩm, khách hàng, đồng tiền, hạn mức được giao và trạng thái giao dịch. Việc nhân viên có quyền nhập lệnh hoặc kiểm tra hồ sơ không đồng nghĩa người đó có quyền phê duyệt. Phê duyệt cũng không tự động đồng nghĩa tiền đã được ghi Nợ/Ghi Có: ngân hàng chỉ hạch toán khi các điều kiện thực hiện đã được đáp ứng và giao dịch được xác nhận thành công.

Trong phân tích nghiệp vụ, phải làm rõ giá trị nào được đem so với ngưỡng, tỷ giá nào được dùng, có cộng gộp các chỉ thị liên quan hay không, ai có quyền duyệt, phê duyệt có còn hiệu lực khi dữ liệu thay đổi không, và trạng thái số dư/hạn mức trong lúc chờ duyệt được xử lý ra sao. Một chỉ thị bị gửi lại sau timeout chỉ được phê duyệt/thực hiện một lần; hai chỉ thị độc lập do khách hàng xác nhận riêng phải được đánh giá và ghi nhận riêng.

## 1. Phê duyệt giao dịch là gì?

Phê duyệt là quyết định nghiệp vụ của cá nhân hoặc cấp có thẩm quyền xác nhận giao dịch đáp ứng điều kiện về khách hàng, hạn mức, số tiền, loại nghiệp vụ, hồ sơ và rủi ro. Quyết định này có thể cho phép tiếp tục, từ chối, yêu cầu bổ sung hoặc chuyển cấp cao hơn.

### Phê duyệt khác với xác thực khách hàng

Xác thực xác định người yêu cầu là ai và có quyền đưa ra chỉ thị hay không. Phê duyệt xác định ngân hàng có cho phép giao dịch được thực hiện theo hạn mức và thẩm quyền nội bộ hay không. Một giao dịch có thể được khách hàng ký hợp lệ nhưng vẫn cần phê duyệt của cấp quản lý ngân hàng.

### Phê duyệt khác với kiểm tra

Kiểm tra hồ sơ xác nhận dữ liệu, chứng từ, số dư, tỷ giá và điều kiện có chính xác hay không. Người kiểm tra có thể phát hiện sai lệch và trả lại hồ sơ; người phê duyệt chịu trách nhiệm ra quyết định trong phạm vi được giao. Tùy mô hình, hai vai trò có thể nằm trong cùng luồng nhưng phải tuân thủ nguyên tắc phân tách nhiệm vụ.

### Phê duyệt khác với hạch toán

Phê duyệt không làm thay đổi số dư tiền gửi, dư nợ cho vay hay số dư cam kết nếu chưa có bút toán hoặc sự kiện ghi nhận tương ứng. Giao dịch đã duyệt nhưng chưa thực hiện có thể giữ chỗ số dư/hạn mức để tránh sử dụng cùng nguồn lực cho giao dịch khác. Khi giao dịch thực hiện thành công, khoản giữ được chuyển thành biến động thực tế; khi thất bại chắc chắn, khoản giữ được giải phóng.

## 2. Ba căn cứ chính để xác định thẩm quyền

### Giá trị giao dịch

Giá trị giao dịch được dùng để chọn cấp phê duyệt. Phải xác định rõ đó là:

- Số tiền khách hàng yêu cầu.
- Số tiền thực tế ghi Nợ tài khoản.
- Số tiền ghi Có người thụ hưởng.
- Tổng giá trị gồm phí/thuế nếu chính sách quy định tính cả phí.
- Giá trị nghĩa vụ tối đa của ngân hàng, ví dụ số tiền bảo lãnh.
- Giá trị giải ngân hoặc hạn mức tín dụng được cấp.
- Giá trị ngoại lệ, miễn giảm, điều chỉnh hoặc bút toán đảo.

Không dùng một định nghĩa giá trị chung cho mọi nghiệp vụ. Ví dụ, với bảo lãnh, cơ sở phê duyệt thường cần xét nghĩa vụ tối đa mà ngân hàng cam kết; với chuyển tiền, chính sách phải xác định dùng số tiền chuyển hay tổng số tiền ghi Nợ gồm phí; với khoản vay, cần phân biệt số tiền giải ngân, hạn mức cam kết và dư nợ hiện tại.

### Đồng tiền giao dịch

Đồng tiền ảnh hưởng đến giá trị quy đổi, rủi ro tỷ giá, nguồn vốn và cấp kiểm soát. Một giao dịch USD phải được so với ngưỡng phê duyệt theo quy tắc quy đổi của ngân hàng nếu ngưỡng được quản lý bằng VND. Giao dịch ngoại tệ cũng có thể cần phê duyệt riêng của đơn vị kinh doanh ngoại hối dù giá trị quy đổi thấp.

### Loại nghiệp vụ

Loại nghiệp vụ xác định điều kiện và cấp chuyên môn cần tham gia. Chuyển tiền, rút tiền mặt, đổi ngoại tệ, giải ngân, tất toán trước hạn, phát hành bảo lãnh, miễn phí, cơ cấu nợ và điều chỉnh bút toán có rủi ro khác nhau. Một giao dịch có thể cần đồng thời phê duyệt theo giá trị và phê duyệt chuyên biệt theo loại nghiệp vụ.

## 3. Xác định giá trị được dùng để phê duyệt

Trước khi so với ma trận thẩm quyền, ngân hàng phải chọn đúng cơ sở tính. Cơ sở này cần được quy định trong chính sách và áp dụng nhất quán.

| Loại nghiệp vụ | Giá trị thường cần xem xét | Điểm cần làm rõ |
|---|---|---|
| Rút tiền mặt | Tổng tiền mặt chi ra | Có tính tổng nhiều phiếu liên quan trong ngày không |
| Chuyển tiền | Số tiền chuyển và/hoặc tổng số tiền ghi Nợ | Phí, thuế, tiền quy đổi và nhiều lệnh liên quan |
| Mua/bán ngoại tệ | Giá trị danh nghĩa từng vế hoặc giá trị quy đổi | Dùng đồng tiền cơ sở nào, tỷ giá nào và hạn mức vị thế nào |
| Tiền gửi có kỳ hạn | Số tiền gửi, tất toán hoặc tái tục | Có phê duyệt ngoại lệ lãi suất hoặc tất toán trước hạn không |
| Giải ngân khoản vay | Số tiền giải ngân và hạn mức đã duyệt | Giải ngân từng lần hay tổng cam kết |
| Cấp/tăng hạn mức tín dụng | Tổng hạn mức sau thay đổi | Phải xét toàn bộ nghĩa vụ và nhóm khách hàng liên quan theo chính sách |
| Phát hành bảo lãnh | Giá trị cam kết tối đa còn hiệu lực | Không dùng số tiền phí hoặc ký quỹ thay cho nghĩa vụ cam kết |
| Sửa đổi bảo lãnh | Phần tăng thêm và tổng cam kết sau sửa đổi | Có cần phê duyệt lại toàn bộ giá trị mới không |
| Miễn/giảm lãi, phí | Số tiền được miễn/giảm | Có cộng dồn các lần miễn giảm cùng khoản vay/kỳ không |
| Đảo/điều chỉnh bút toán | Giá trị bút toán đảo/điều chỉnh gộp | Phải tham chiếu giao dịch gốc và lý do |
| Chuyển khoản nội bộ giữa tài khoản khách hàng | Giá trị ghi Nợ của chỉ thị | Không cộng Nợ và Có thành hai lần giá trị khách hàng |

### Phí và thuế

Nếu khách hàng chuyển 100 triệu đồng và trả phí 22.000 đồng, số tiền chuyển là 100 triệu, còn tổng ghi Nợ là 100.022.000 đồng. Ma trận có thể quy định ngưỡng theo số tiền chuyển, tổng ghi Nợ hoặc cả hai. Nhân viên không được tự chọn cơ sở có lợi để tránh chuyển cấp.

### Giao dịch nhiều vế

Với giao dịch đổi ngoại tệ, có thể có số tiền ghi Nợ ở đồng tiền này và ghi Có ở đồng tiền khác. Không cộng hai vế quy đổi thành hai lần giá trị giao dịch. Phải dùng cơ sở được chính sách quy định, chẳng hạn giá trị danh nghĩa lớn hơn sau quy đổi hoặc giá trị nghĩa vụ/rủi ro. Với chuyển tiền có ngân hàng trung gian, phân biệt tiền gốc, phí ngân hàng trung gian và số tiền người thụ hưởng nhận.

### Giao dịch sửa đổi

Khi tăng số tiền bảo lãnh từ 1 tỷ lên 1,5 tỷ, phần tăng là 500 triệu nhưng tổng cam kết sau sửa đổi là 1,5 tỷ. Chính sách phải nêu ngưỡng duyệt dựa trên phần tăng hay tổng cam kết sau sửa đổi. Nếu thay đổi làm tăng rủi ro, không chỉ xét phần tăng mà bỏ qua tổng phơi nhiễm.

## 4. Quy đổi ngoại tệ để so ngưỡng phê duyệt

Nếu ma trận thẩm quyền được quy định bằng đồng tiền cơ sở, giao dịch ngoại tệ phải được quy đổi trước khi chọn cấp phê duyệt.

### Chọn tỷ giá

Chính sách phải xác định:

- Đồng tiền cơ sở của ma trận, ví dụ VND.
- Loại tỷ giá: tỷ giá nội bộ, tỷ giá mua/bán, tỷ giá chuyển khoản, tỷ giá giao dịch hoặc nguồn được phê duyệt.
- Thời điểm lấy tỷ giá: lúc lập lệnh, lúc trình duyệt, lúc phê duyệt hay lúc thực hiện.
- Quy tắc làm tròn và số chữ số thập phân.
- Cách xử lý khi tỷ giá thay đổi trong lúc chờ duyệt.
- Cách xử lý giao dịch có nhiều đồng tiền hoặc không có tỷ giá trực tiếp.

Không dùng tỷ giá thị trường bất kỳ hoặc tỷ giá trên website công khai nếu chính sách yêu cầu tỷ giá nội bộ được phê duyệt.

### Ví dụ quy đổi

Giả định ma trận dùng VND và tỷ giá nội bộ được chụp tại thời điểm trình duyệt là 1 USD = 25.200 VND. Khách hàng yêu cầu chuyển 120.000 USD:

\[
120.000 \times 25.200 = 3.024.000.000\text{ VND}
\]

Nếu ngưỡng cấp phê duyệt cao nhất trong ma trận minh họa bắt đầu trên 2 tỷ đồng, giao dịch này phải chuyển cấp tương ứng. Nếu chính sách tính cả phí 50 USD vào giá trị ghi Nợ, cơ sở quy đổi là 120.050 USD, tương đương 3.025.260.000 VND. Chính sách phải xác định dùng cách nào.

### Tỷ giá thay đổi trước khi thực hiện

Nếu tỷ giá mới làm giá trị quy đổi vượt ngưỡng phê duyệt ban đầu, hệ thống phải yêu cầu phê duyệt lại hoặc chuyển cấp theo quy tắc. Không được giữ phê duyệt cấp thấp khi giá trị đã vượt thẩm quyền. Nếu giá trị giảm, chỉ hạ cấp khi chính sách cho phép và dữ liệu phê duyệt được cập nhật rõ ràng.

### Giao dịch nhiều đồng tiền

Với giao dịch có tiền nguồn, tiền trung gian và tiền thụ hưởng ở các đồng tiền khác nhau, lưu số tiền và đồng tiền của từng vế, tỷ giá áp dụng, nguồn tỷ giá, thời điểm chốt và giá trị quy đổi dùng cho ngưỡng. Không chỉ lưu một con số VND mà mất dữ liệu gốc để đối chiếu.

## 5. Ma trận thẩm quyền phê duyệt

Ma trận thẩm quyền là quy định nội bộ của ngân hàng. Các mức dưới đây chỉ là ví dụ để minh họa cách vận hành; không phải ngưỡng pháp lý hoặc ngưỡng mặc định áp dụng cho mọi ngân hàng.

### Ma trận minh họa theo giá trị quy đổi VND

| Giá trị giao dịch | Cấp phê duyệt minh họa | Kiểm soát bổ sung |
|---|---|---|
| Đến 100 triệu đồng | Trưởng bộ phận/kiểm soát viên được ủy quyền | Nhân viên lập không tự duyệt lệnh của mình |
| Trên 100 triệu đến 500 triệu đồng | Giám đốc/phó giám đốc chi nhánh theo phân quyền | Kiểm tra độc lập số dư và hồ sơ |
| Trên 500 triệu đến 2 tỷ đồng | Cấp quản lý vùng hoặc đơn vị nghiệp vụ có thẩm quyền | Có thể cần hai người phê duyệt |
| Trên 2 tỷ đồng | Hội sở/ủy ban/cấp có thẩm quyền theo chính sách | Kiểm soát rủi ro và nguồn tiền |

Ma trận thực tế có thể khác theo sản phẩm, phân khúc khách hàng, đơn vị, thời gian, đồng tiền và loại giao dịch. Không tự điền các ngưỡng ví dụ vào hệ thống sản xuất.

### Ma trận theo loại nghiệp vụ

| Loại nghiệp vụ | Kiểm tra chuyên biệt có thể bắt buộc |
|---|---|
| Rút tiền mặt lớn | Hạn mức quỹ, tiền mặt, xác thực khách hàng, người kiểm soát quầy |
| Chuyển tiền trong nước | Người thụ hưởng, mục đích, hạn mức, kiểm soát thanh toán |
| Chuyển tiền quốc tế | Ngoại hối, thông tin người thụ hưởng, chứng từ/mục đích, kiểm soát tuân thủ |
| Mua/bán ngoại tệ | Tỷ giá, vị thế, hạn mức ngoại hối, quyền giao dịch viên |
| Giải ngân | Điều kiện tiên quyết, khế ước, mục đích, tài khoản nhận |
| Tăng hạn mức vay | Thẩm định tín dụng, tài sản bảo đảm, nhóm khách hàng, cấp phê duyệt tín dụng |
| Phát hành bảo lãnh | Nghĩa vụ tối đa, hạn mức cam kết, ký quỹ và wording |
| Miễn/giảm phí hoặc lãi | Căn cứ miễn giảm, số tiền cộng dồn, thẩm quyền ngoại lệ |
| Tất toán trước hạn | Công thức lãi/phí, quyền tất toán, điều kiện hợp đồng |
| Đảo/điều chỉnh bút toán | Giao dịch gốc, nguyên nhân, bằng chứng và phê duyệt độc lập |

### Kết hợp hai chiều phê duyệt

Giao dịch có thể cần đồng thời:

1. Phê duyệt theo giá trị quy đổi.
2. Phê duyệt theo loại nghiệp vụ/chuyên môn.

Ví dụ chuyển tiền quốc tế 80 triệu đồng có thể thấp hơn ngưỡng phê duyệt theo giá trị, nhưng vẫn cần kiểm tra ngoại hối/tuân thủ do loại giao dịch. Ngược lại, chuyển tiền nội bộ 3 tỷ đồng có thể cần cấp duyệt giá trị cao dù không có yếu tố ngoại tệ.

### Nhiều cấp cùng phê duyệt

Chính sách phải xác định phê duyệt tuần tự hay đồng thời, cần một hay hai người, có cần cấp chuyên môn cùng cấp kinh doanh hay không, và quyết định nào có quyền phủ quyết. Không cộng số lượng phê duyệt một cách hình thức; mỗi người phải kiểm tra đúng nội dung thuộc trách nhiệm của mình.

## 6. Phê duyệt theo loại giao dịch ngân hàng

### Rút tiền và chi tiền mặt

Giá trị phê duyệt thường gắn với tổng tiền mặt chi ra. Cần kiểm tra số dư khả dụng, trạng thái tài khoản, quyền của người rút, hạn mức rút trong ngày, tồn quỹ và hạn mức của giao dịch viên. Nếu khách hàng rút tiền tại nhiều quầy/chi nhánh, hạn mức ngày phải được cộng trên phạm vi được quy định, không tách riêng từng quầy.

### Chuyển tiền trong nước và nội bộ

Kiểm tra số tiền chuyển, tổng ghi Nợ nếu có phí, người thụ hưởng, trạng thái tài khoản, hạn mức chuyển và dấu hiệu giao dịch liên quan. Chuyển tiền nội bộ vẫn là giao dịch tài chính cần kiểm soát; không miễn phê duyệt chỉ vì hai tài khoản cùng ngân hàng.

### Chuyển tiền quốc tế

Ngoài giá trị, kiểm tra đồng tiền, tỷ giá, thông tin ngân hàng trung gian, người thụ hưởng, mục đích và chứng từ theo chính sách. Giao dịch có thể cần phê duyệt của cấp thanh toán quốc tế/ngoại hối hoặc bộ phận tuân thủ. Nếu phí được trừ riêng, xác định rõ cơ sở giá trị so ngưỡng.

### Mua bán ngoại tệ

Xem xét giá trị từng vế, tỷ giá chào, thời điểm chốt, đồng tiền và vị thế sau giao dịch. Giao dịch vượt hạn mức dealer hoặc làm vượt vị thế phải chuyển cấp có thẩm quyền. Phê duyệt phải gắn với báo giá/quote cụ thể; nếu quote hết hạn hoặc tỷ giá thay đổi vượt biên độ, cần xin lại phê duyệt.

### Tiền gửi có kỳ hạn

Gửi tiền, tái tục, tất toán trước hạn hoặc thay đổi lãi suất có thể có thẩm quyền khác nhau. Phê duyệt ngoại lệ lãi suất phải dựa trên mức chênh lệch so biểu chuẩn, kỳ hạn, số tiền, phân khúc khách hàng và tổng chi phí vốn. Tất toán trước hạn cần kiểm tra điều khoản và cách tính lãi; không chỉ phê duyệt số tiền khách hàng yêu cầu.

### Giải ngân và điều chỉnh khoản vay

Giải ngân cần kiểm tra hạn mức tín dụng còn lại, điều kiện tiên quyết, khế ước, tài khoản nhận và mục đích sử dụng vốn. Giải ngân từng lần phải nằm trong tổng hạn mức và thời hạn cam kết. Gia hạn, cơ cấu, miễn lãi, giảm phí hoặc thay đổi tài sản bảo đảm có thể cần cấp phê duyệt tín dụng riêng, kể cả khi số tiền điều chỉnh nhỏ.

### Bảo lãnh ngân hàng

Giá trị dùng để phê duyệt phải phản ánh nghĩa vụ cam kết tối đa của ngân hàng, không chỉ số tiền ký quỹ hoặc phí. Tăng giá trị hoặc gia hạn có thể làm tăng thời gian và mức phơi nhiễm; phải kiểm tra hạn mức, tài sản bảo đảm và wording. Giảm giá trị chỉ được phê duyệt khi có căn cứ theo thư và chính sách.

### Miễn/giảm phí, lãi và điều chỉnh

Phê duyệt phải xét tổng giá trị miễn/giảm trên cùng khoản vay, khách hàng hoặc kỳ theo quy tắc. Không chia một quyết định miễn 100 triệu thành nhiều phiếu nhỏ để nằm dưới thẩm quyền. Điều chỉnh bút toán phải tham chiếu giao dịch gốc, chứng minh nguyên nhân và có người kiểm tra độc lập.

## 7. Cộng gộp giao dịch liên quan và chống chia nhỏ

Ngưỡng phê duyệt có thể bị né tránh nếu một nghĩa vụ lớn được chia thành nhiều giao dịch nhỏ. Ngân hàng cần quy định tiêu chí nhận diện và cách cộng gộp.

### Dấu hiệu giao dịch liên quan

- Cùng khách hàng/tài khoản nguồn.
- Cùng người thụ hưởng hoặc nhóm người thụ hưởng liên quan.
- Cùng hợp đồng, hóa đơn, khế ước, mục đích hoặc nghĩa vụ.
- Được tạo gần nhau trong khoảng thời gian chính sách quy định.
- Có cùng người lập, cùng chi nhánh hoặc cùng lô xử lý.
- Các khoản có tổng giá trị phù hợp với một nghĩa vụ lớn hơn.
- Có chỉ thị chia khoản thanh toán hoặc kế hoạch chuyển theo nhiều đợt.

Không một dấu hiệu riêng lẻ nào luôn chứng minh giao dịch bị chia nhỏ. Hai khoản thanh toán có thể độc lập nếu khách hàng có hai nghĩa vụ, hai lịch hoặc hai chỉ thị riêng. Cần dùng căn cứ nghiệp vụ và quy tắc đã công bố.

### Ví dụ chia nhỏ để né ngưỡng

Giả định ngưỡng cần cấp phê duyệt cao hơn là 500 triệu đồng. Một hóa đơn 900 triệu được nhập thành ba lệnh 300 triệu trong cùng ngày, cùng người thụ hưởng và cùng mã hóa đơn. Nếu chính sách yêu cầu cộng gộp các khoản cùng nghĩa vụ, tổng giá trị 900 triệu phải chuyển cấp cao hơn.

### Hai giao dịch độc lập

Khách hàng chuyển 300 triệu cho nhà cung cấp A để thanh toán hóa đơn số 1 và 300 triệu cho nhà cung cấp B theo hóa đơn số 2. Hai chỉ thị có người thụ hưởng, hóa đơn và mục đích riêng. Nếu chính sách không yêu cầu cộng gộp theo khách hàng/ngày, mỗi giao dịch có thể được xét theo giá trị riêng. Không tự động gộp chỉ vì cùng tài khoản nguồn.

### Phê duyệt theo lô

Với file trả lương hoặc lô thanh toán, cần xác định ngưỡng theo tổng lô, từng dòng, hoặc cả hai. Một lô có tổng 5 tỷ nhưng gồm 100 khoản 50 triệu có thể cần phê duyệt tổng lô và kiểm tra từng dòng theo chính sách. Nếu một dòng bị sửa sau khi duyệt, phải xác định phê duyệt toàn lô còn hiệu lực hay cần duyệt lại dòng/lô.

## 8. Phân biệt retry với hai giao dịch hợp lệ

Đây là điều kiện cốt lõi khi xử lý giao dịch ngân hàng. Cùng số tiền, cùng tài khoản hoặc cùng người thụ hưởng không đủ để kết luận hai chỉ thị là trùng.

### Một lệnh bị gửi lại

Khách hàng tạo lệnh chuyển 700 triệu đồng. Ngân hàng đã nhận lệnh, kiểm tra và phê duyệt, nhưng ứng dụng timeout trước khi trả kết quả. Khách hàng gửi lại cùng chỉ thị với mã thông điệp mới.

Ngân hàng phải liên kết lần gửi lại với mã nghiệp vụ gốc, kiểm tra nội dung lệnh, trạng thái phê duyệt, số tiền, đồng tiền, người thụ hưởng và bút toán. Nếu lệnh gốc đã được duyệt/thực hiện, lần gửi lại trả trạng thái gốc; không tạo lần phê duyệt mới làm tiêu thụ hạn mức lần hai, không ghi Nợ lần hai và không gửi tiền lần hai.

Nếu lệnh gốc đang pending/unknown, giữ trạng thái và tra soát. Không kết luận thất bại chỉ vì chưa có phản hồi, cũng không gửi lại như giao dịch mới.

### Hai giao dịch độc lập

Khách hàng tạo hai lệnh chuyển 350 triệu đồng: một lệnh trả hóa đơn A và một lệnh trả hóa đơn B. Hai lệnh có mã nghiệp vụ, chứng từ và xác nhận riêng. Cả hai phải được kiểm tra thẩm quyền theo quy tắc. Nếu mỗi lệnh được phê duyệt và thực hiện, ngân hàng ghi Nợ tổng 700 triệu đồng.

### Bảng phân biệt

| Dấu hiệu | Retry cùng chỉ thị | Hai chỉ thị độc lập |
|---|---|---|
| Ý chí khách hàng | Một yêu cầu được gửi lại | Hai yêu cầu được xác nhận riêng |
| Mã nghiệp vụ gốc | Một mã gốc, nhiều mã thông điệp có thể liên kết | Hai mã gốc |
| Nội dung | Cùng số tiền, người thụ hưởng, mục đích và điều khoản gốc | Có thể giống một số thuộc tính nhưng có căn cứ riêng |
| Phê duyệt | Dùng lại quyết định gắn với phiên bản lệnh gốc nếu còn hiệu lực | Mỗi lệnh có trạng thái và quyết định riêng |
| Giữ chỗ hạn mức | Một lần cho lệnh gốc | Mỗi chỉ thị giữ chỗ theo quy tắc |
| Ghi Nợ | Một lần | Hai lần nếu cả hai thực hiện |
| Đối soát | Một giao dịch, nhiều dấu vết gửi | Hai giao dịch và hai bộ tham chiếu |

### Nội dung lệnh thay đổi sau phê duyệt

Nếu khách hàng sửa số tiền, đồng tiền, người thụ hưởng, tài khoản nguồn, mục đích hoặc điều kiện quan trọng sau khi được duyệt, đó là phiên bản giao dịch khác. Phê duyệt cũ không tự động áp dụng; phải tính lại giá trị, kiểm tra ngưỡng và yêu cầu duyệt lại theo chính sách.

## 9. Vai trò, quyền hạn và phân tách nhiệm vụ

Thẩm quyền phải gắn với cá nhân/nhóm vai trò và đơn vị cụ thể, không chỉ gắn với chức danh chung.

### Người lập lệnh

Tiếp nhận chỉ thị, nhập dữ liệu, đính kèm chứng từ và trình duyệt. Không tự phê duyệt giao dịch do mình lập nếu chính sách yêu cầu maker-checker.

### Người kiểm tra

Đối chiếu khách hàng, tài khoản, số tiền, đồng tiền, tỷ giá, người thụ hưởng, hồ sơ và điều kiện. Có quyền trả lại khi thiếu dữ liệu hoặc sai lệch.

### Người phê duyệt

Ra quyết định trong hạn mức được cấp. Phải kiểm tra giá trị và loại nghiệp vụ thuộc phạm vi; không duyệt vượt thẩm quyền hoặc dùng quyền của chi nhánh khác.

### Cấp phê duyệt chuyên môn

Đơn vị ngoại hối, tín dụng, thanh toán quốc tế, quản trị rủi ro, pháp chế hoặc vận hành có thể phải xác nhận điều kiện chuyên biệt. Phê duyệt chuyên môn không thay thế phê duyệt giá trị nếu ma trận yêu cầu cả hai.

### Người thực hiện/hạch toán

Thực hiện lệnh sau khi đủ phê duyệt, kiểm tra trạng thái tiền/hạn mức và điều kiện cuối. Không tự thay đổi nội dung đã được duyệt.

### Phân tách nhiệm vụ

Ngân hàng cần quy định người lập, người kiểm tra, người phê duyệt và người hạch toán có được trùng vai trò hay không. Với giao dịch rủi ro cao, thường yêu cầu hai người độc lập hoặc nhiều cấp duyệt. Nếu một người có nhiều quyền do quy mô đơn vị, cần kiểm soát thay thế và lưu lý do.

## 10. Ủy quyền và hiệu lực quyền phê duyệt

### Nội dung ủy quyền

Văn bản/quyết định ủy quyền phải xác định:

- Người ủy quyền và người được ủy quyền.
- Vai trò/chức danh và đơn vị.
- Loại nghiệp vụ được duyệt.
- Đồng tiền và giới hạn giá trị.
- Phạm vi khách hàng/sản phẩm/chi nhánh.
- Ngày bắt đầu và ngày hết hiệu lực.
- Điều kiện hoặc trường hợp không được ủy quyền tiếp.
- Người thay thế và cơ chế thu hồi quyền.

### Kiểm tra quyền tại thời điểm duyệt

Kiểm tra quyền còn hiệu lực khi phê duyệt, không chỉ khi tạo lệnh. Nếu quyền đã hết hạn, bị thu hồi hoặc người phê duyệt chuyển đơn vị, quyết định không hợp lệ theo ma trận mới.

### Không tự động ủy quyền tiếp

Người được ủy quyền không được chuyển quyền phê duyệt cho người khác nếu quyết định không cho phép. Không dùng tài khoản đăng nhập của người khác để hoàn tất phê duyệt.

### Vắng mặt và phê duyệt thay thế

Nếu người có thẩm quyền vắng mặt, dùng người thay thế được chỉ định chính thức và kiểm tra hạn mức tương ứng. Không phê duyệt hồi tố để hợp thức hóa giao dịch đã thực hiện trái quy trình, trừ khi có quy trình xử lý sự cố được cấp có thẩm quyền cho phép.

## 11. Trạng thái phê duyệt và thay đổi giao dịch

Mỗi giao dịch cần có trạng thái rõ ràng để nhân viên biết việc gì đã hoàn thành và việc gì còn chờ.

| Trạng thái | Ý nghĩa | Tác động số dư/hạn mức |
|---|---|---|
| Nháp | Chưa gửi duyệt | Không ghi sổ; có thể chưa giữ chỗ |
| Chờ kiểm tra | Đang xác minh dữ liệu/chứng từ | Không ghi sổ; giữ chỗ nếu chính sách yêu cầu |
| Chờ phê duyệt | Đủ hồ sơ, chờ cấp có thẩm quyền | Có thể giữ chỗ tiền/hạn mức |
| Đã phê duyệt | Được phép tiếp tục theo nội dung/phiên bản đã duyệt | Chưa tự động ghi sổ; khoản giữ có thể tiếp tục |
| Từ chối | Không được thực hiện | Giải phóng khoản giữ nếu không còn nghĩa vụ |
| Yêu cầu bổ sung | Cần thêm chứng từ/thông tin | Không thực hiện; giữ hoặc giải phóng theo quy tắc |
| Hết hiệu lực | Phê duyệt/quote/ủy quyền không còn hiệu lực | Không thực hiện; cần trình lại nếu tiếp tục |
| Đã hủy | Chỉ thị bị hủy hợp lệ trước khi thực hiện | Giải phóng khoản giữ nếu không có giao dịch đã ghi sổ |
| Đang thực hiện | Đã qua phê duyệt và gửi thực hiện | Chưa kết luận thành công nếu chưa có xác nhận cuối |
| Unknown/tra soát | Không xác định được kết quả cuối | Không gửi lại như lệnh mới; duy trì kiểm soát khoản tiền/hạn mức |
| Thành công | Giao dịch đã thực hiện và có bằng chứng | Ghi nhận bút toán và cập nhật số dư/hạn mức |
| Thất bại | Có xác nhận không thực hiện | Giải phóng khoản giữ và lưu lý do |

### Phê duyệt gắn với phiên bản

Quyết định duyệt phải gắn với nội dung lệnh tại thời điểm duyệt: số tiền, đồng tiền, tài khoản nguồn, người thụ hưởng, mục đích, tỷ giá/quote, phí và chứng từ. Nếu thay đổi trường quan trọng, chuyển về chờ duyệt lại.

### Phê duyệt hết hạn

Nếu quote ngoại hối hết hạn, tỷ giá thay đổi vượt biên độ, giấy tờ hết hiệu lực, quyền ủy quyền bị thu hồi hoặc lệnh vượt thời hạn thực hiện, không sử dụng phê duyệt cũ. Phải cập nhật dữ liệu và trình lại theo quy tắc.

### Từ chối và khiếu nại

Lưu lý do từ chối, cấp quyết định, thời điểm, người phê duyệt và nội dung khách hàng được thông báo. Nếu khách hàng bổ sung hồ sơ hoặc thay đổi chỉ thị, tạo phiên bản mới và đánh giá lại; không xóa lịch sử từ chối.

## 12. Tác động của phê duyệt đến số dư và hạn mức

Phê duyệt là quyết định kiểm soát. Tác động tài chính phụ thuộc việc ngân hàng có giữ chỗ hay đã thực hiện giao dịch.

### Chờ phê duyệt có giữ chỗ

Ví dụ khách hàng có số dư khả dụng 800 triệu và yêu cầu chuyển 600 triệu. Ngân hàng có thể giữ chỗ 600 triệu trong lúc chờ phê duyệt. Khi đó:

- Số dư kế toán chưa thay đổi.
- Số dư khả dụng giảm còn 200 triệu.
- Giao dịch vẫn ở trạng thái chờ.
- Nếu bị từ chối hoặc hủy hợp lệ, khoản giữ được giải phóng.
- Nếu được duyệt và thực hiện thành công, khoản giữ chuyển thành ghi Nợ thực tế.

### Đã duyệt nhưng chưa thực hiện

Nếu phê duyệt đã xong nhưng chưa gửi lệnh thanh toán, không ghi Nợ tài khoản chỉ dựa trên trạng thái đã duyệt. Khoản giữ có thể tiếp tục cho đến khi giao dịch được thực hiện, hết hiệu lực hoặc bị hủy.

### Giao dịch thành công

Ví dụ chuyển 600 triệu từ tài khoản tiền gửi sang clearing:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng | 600.000.000 | |
| Clearing/chuyển tiền đi | | 600.000.000 |

Số dư tiền gửi giảm 600 triệu. Khoản giữ 600 triệu được tất toán, không tiếp tục trừ thêm 600 triệu khỏi số dư khả dụng.

### Giao dịch thất bại

Nếu có xác nhận lệnh không thực hiện và chưa có bút toán ghi Nợ, giải phóng khoản giữ. Nếu đã ghi Nợ nhưng thanh toán bị trả lại, cần bút toán hoàn/đảo theo quy trình và liên kết với giao dịch gốc.

### Hạn mức tín dụng và cam kết

Phê duyệt giải ngân có thể giữ chỗ phần hạn mức dự kiến dùng cho lần giải ngân đó. Khi giải ngân thành công, khoản giữ được chuyển thành dư nợ và hạn mức chưa sử dụng giảm tương ứng. Phê duyệt bảo lãnh có thể dành chỗ hạn mức cho cam kết dự kiến; khi phát hành, ghi nhận nghĩa vụ ngoại bảng. Không đồng thời tính cùng một phần giá trị vừa là cam kết chưa phát hành vừa là dư nợ/khoản trả thay đã phát sinh.

## 13. Ví dụ kết hợp giá trị, đồng tiền và loại nghiệp vụ

### Ví dụ A: chuyển tiền VND

Giả định ma trận minh họa:

- Đến 500 triệu: cấp chi nhánh.
- Trên 500 triệu đến 2 tỷ: cấp vùng.
- Trên 2 tỷ: cấp hội sở.

Khách hàng yêu cầu chuyển 1,2 tỷ đồng. Giá trị vượt 500 triệu nhưng không quá 2 tỷ, nên cần cấp vùng theo ví dụ. Nếu đây là chuyển tiền thuộc diện kiểm soát đặc biệt, có thể cần phê duyệt tuân thủ bổ sung.

### Ví dụ B: chuyển tiền USD

Khách hàng yêu cầu chuyển 120.000 USD. Tỷ giá nội bộ 25.200 VND/USD:

\[
120.000 \times 25.200 = 3.024.000.000\text{ VND}
\]

Theo ma trận ví dụ, giá trị quy đổi vượt 2 tỷ nên chuyển cấp hội sở. Nếu tỷ giá thay đổi thành 25.500 trước khi thực hiện:

\[
120.000 \times 25.500 = 3.060.000.000\text{ VND}
\]

Giao dịch vẫn ở cấp hội sở nhưng phải cập nhật giá trị và điều kiện phê duyệt theo quy tắc. Nếu mức thay đổi làm thay đổi cấp duyệt hoặc vượt biên độ cho phép, cần trình lại.

### Ví dụ C: phát hành bảo lãnh

Khách hàng yêu cầu bảo lãnh 2,5 tỷ đồng, ký quỹ 20% tương đương 500 triệu. Giá trị dùng để xét ngưỡng cam kết là 2,5 tỷ, không phải 500 triệu ký quỹ. Nếu ma trận yêu cầu hội sở duyệt trên 2 tỷ, hồ sơ phải được trình hội sở.

### Ví dụ D: miễn giảm phí

Khách hàng được đề xuất miễn phí 120 triệu đồng trên một khoản vay. Dù khoản vay có dư nợ lớn hơn nhiều, giá trị quyết định miễn giảm là 120 triệu. Nếu cùng kỳ đã có miễn 80 triệu trước đó và chính sách cộng gộp, tổng miễn giảm là 200 triệu để xác định thẩm quyền.

### Ví dụ E: hai chỉ thị riêng

Khách hàng gửi hai lệnh 400 triệu đồng cho hai hóa đơn riêng. Nếu mỗi chỉ thị có căn cứ và được xác nhận độc lập, áp dụng quy tắc từng lệnh và quy tắc cộng gộp theo chính sách. Nếu cả hai thực hiện, tổng ghi Nợ 800 triệu. Không tự xem đây là một lệnh 800 triệu hoặc một lệnh retry.

## 14. Ngoại lệ và kiểm soát vượt thẩm quyền

Ngoại lệ có thể phát sinh khi giao dịch vượt hạn mức, thiếu chứng từ, tỷ giá biến động, hệ thống lỗi hoặc khách hàng yêu cầu xử lý khẩn. Ngoại lệ phải có căn cứ, người có quyền và dấu vết.

### Vượt hạn mức

Không cho phép giao dịch vượt hạn mức chỉ vì có phê duyệt miệng. Cần quyết định tăng hạn mức hoặc phê duyệt ngoại lệ đúng cấp, có phạm vi và thời hạn rõ ràng. Nếu tăng hạn mức chỉ cho một giao dịch, phải ghi rõ giao dịch được áp dụng và ngày hết hiệu lực.

### Thiếu chứng từ

Nếu chứng từ là điều kiện bắt buộc, không bỏ qua bằng cách đánh dấu đã kiểm tra. Có thể tiếp nhận yêu cầu và chờ bổ sung nếu chính sách cho phép; chỉ thực hiện khi điều kiện đã được đáp ứng hoặc có quyết định ngoại lệ hợp lệ.

### Phê duyệt khẩn

Quy trình khẩn phải quy định loại giao dịch được áp dụng, người có quyền, bằng chứng tối thiểu, kênh xác nhận và thời hạn hoàn thiện hồ sơ. Không biến quy trình khẩn thành cơ chế phê duyệt hồi tố thường xuyên.

### Miễn/giảm ngoài chính sách

Nếu yêu cầu miễn giảm vượt thẩm quyền, chuyển cấp có quyền. Người đề xuất không tự sửa biểu phí hoặc lãi suất để giao dịch nằm trong hạn mức.

### Thay đổi sau phê duyệt

Thay đổi số tiền, đồng tiền, người thụ hưởng, tỷ giá, thời hạn hoặc điều khoản quan trọng phải được đánh giá lại. Không cho phép nhân viên chỉnh sửa lệnh sau phê duyệt mà không lưu phiên bản và phê duyệt lại.

## 15. Kiểm soát hạn mức khi nhiều giao dịch đồng thời

Nhiều yêu cầu có thể được tạo từ quầy, kênh số, chi nhánh và batch cùng lúc. Ma trận thẩm quyền phải được áp dụng trên dữ liệu nhất quán và hạn mức dùng chung.

### Hạn mức của người phê duyệt

Một người phê duyệt có thể có giới hạn theo giao dịch, ngày, loại nghiệp vụ hoặc tổng giá trị đang chờ. Nếu nhiều lệnh cùng được trình, hệ thống phải tính cả phần đã duyệt/chưa thực hiện nếu chính sách quy định. Không cho phép nhiều giao dịch đồng thời cùng sử dụng một hạn mức phê duyệt đã hết.

### Hạn mức khách hàng

Hạn mức chuyển tiền, rút tiền, tín dụng hoặc bảo lãnh có thể áp dụng toàn ngân hàng. Giao dịch từ các chi nhánh/kênh phải cập nhật cùng hạn mức. Không tách theo chi nhánh nếu quyết định cấp hạn mức là theo khách hàng hoặc nhóm liên quan.

### Giao dịch batch

Với lô thanh toán, kiểm tra tổng giá trị lô, từng dòng, người thụ hưởng, đồng tiền và các dòng thay đổi sau phê duyệt. Nếu batch có một dòng bị từ chối, chính sách phải quy định hủy cả lô hay tiếp tục các dòng hợp lệ. Không coi phê duyệt tổng lô là cho phép tự thêm/sửa dòng sau đó.

### Giao dịch cùng nghĩa vụ

Nếu khách hàng chia hóa đơn thành nhiều lệnh, cộng gộp theo tiêu chí liên quan trong chính sách. Nếu là hai hóa đơn riêng, giữ hai hồ sơ nhưng vẫn kiểm tra hạn mức tổng ngày nếu quy định áp dụng.

### Độ trễ và tính chính xác

Đặt mục tiêu p95/p99 cho kiểm tra hạn mức, quy đổi tỷ giá, trình duyệt, phê duyệt và trả trạng thái. Theo dõi giao dịch chờ lâu, phê duyệt gần hết hạn, lệnh bị sửa sau duyệt, giao dịch vượt ngưỡng, số dư bị giữ trùng và lệnh unknown. Không dùng dữ liệu hạn mức hoặc tỷ giá cũ để chấp thuận giao dịch khi nguồn dữ liệu mới chưa sẵn sàng.

## 16. Giao dịch chưa rõ kết quả sau phê duyệt

Một giao dịch có thể đã được duyệt nhưng kết quả thực hiện chưa rõ do mất kết nối với core banking, hệ thống thanh toán, ngân hàng nhận hoặc kênh phản hồi.

### Dữ liệu cần lưu

- Mã yêu cầu nghiệp vụ gốc.
- Mã thông điệp và các lần gửi lại.
- Phiên bản nội dung đã được duyệt.
- Số tiền, đồng tiền và giá trị quy đổi.
- Tỷ giá/quote, nguồn và thời điểm áp dụng.
- Người lập, người kiểm tra, người phê duyệt và cấp thẩm quyền.
- Tài khoản nguồn, người thụ hưởng và loại nghiệp vụ.
- Mã giữ chỗ số dư/hạn mức.
- Mã bút toán, mã clearing và phản hồi kênh.
- Trạng thái thực hiện cuối, người xử lý và hạn tra soát.

### Quy tắc xử lý

- Không gửi lại như giao dịch mới chỉ vì chưa nhận phản hồi.
- Tra cứu mã nghiệp vụ gốc và trạng thái phê duyệt/thực hiện.
- Không giữ chỗ số dư hoặc hạn mức nhiều lần cho cùng chỉ thị.
- Không ghi Nợ/Ghi Có lần hai.
- Nếu giao dịch đã thành công, trả lại trạng thái và mã gốc.
- Nếu thất bại chắc chắn và chưa có biến động, giải phóng khoản giữ.
- Nếu tiền đã bị ghi Nợ nhưng chưa có xác nhận người thụ hưởng, đối chiếu clearing và ngân hàng nhận.
- Nếu phê duyệt hết hiệu lực trong lúc tra soát, không tạo lệnh mới; xử lý kết quả của lệnh gốc theo căn cứ ngày giá trị và điều khoản.

### Phê duyệt lại có cần thiết không?

Nếu chỉ gửi lại cùng chỉ thị và nội dung không đổi, quyết định phê duyệt gốc có thể được dùng lại nếu còn hiệu lực. Nếu nội dung, tỷ giá, quote, chứng từ hoặc điều kiện thay đổi, phải đánh giá lại theo chính sách. Không tạo thêm quyết định phê duyệt chỉ để thay thế mã thông điệp.

## 17. Đối soát phê duyệt và giao dịch cuối ngày

Đối soát phải chứng minh giao dịch đã thực hiện đúng người, đúng cấp, đúng giá trị, đúng đồng tiền và đúng phiên bản được duyệt.

### Nguồn dữ liệu

1. Chỉ thị khách hàng và hồ sơ/chứng từ.
2. Giá trị gốc và đồng tiền giao dịch.
3. Tỷ giá, nguồn tỷ giá, thời điểm và giá trị quy đổi.
4. Ma trận thẩm quyền có hiệu lực tại thời điểm duyệt.
5. Danh sách người lập, người kiểm tra, người phê duyệt.
6. Quyết định/phê duyệt và phiên bản lệnh.
7. Mã giữ chỗ số dư/hạn mức.
8. Bút toán core banking và clearing.
9. Phản hồi ngân hàng nhận/đơn vị thực hiện.
10. Trạng thái retry, unknown, hủy, thất bại hoặc hoàn/đảo.
11. Phê duyệt ngoại lệ, miễn giảm hoặc thay đổi hạn mức.
12. Nhật ký thông báo cho khách hàng.

### Đối chiếu phê duyệt

Kiểm tra giá trị dùng để duyệt khớp số tiền/đồng tiền và tỷ giá của lệnh thực hiện. Kiểm tra người duyệt có quyền đúng thời điểm, đúng loại nghiệp vụ, đúng chi nhánh và đúng ngưỡng. Nếu lệnh thay đổi sau duyệt, phải có quyết định mới hoặc căn cứ cho phép.

### Đối chiếu số dư và khoản giữ

\[
\text{Số dư cuối}
= \text{Số dư đầu}
+ \text{Ghi Có thành công}
- \text{Ghi Nợ thành công}
\pm \text{Điều chỉnh hợp lệ}
\]

Khoản giữ chỗ chưa phải bút toán. Đối chiếu riêng số dư khả dụng:

\[
\text{Số dư khả dụng}
= \text{Số dư kế toán}
- \text{Phong tỏa}
- \text{Khoản giữ hợp lệ}
+ \text{Hạn mức thấu chi khả dụng (nếu có)}
\]

Không trừ khoản giữ lần nữa sau khi bút toán đã ghi Nợ và khoản giữ được chuyển trạng thái/giải phóng.

### Đối chiếu hạn mức

Với hạn mức tín dụng/ cam kết:

\[
\text{Hạn mức còn khả dụng}
= \text{Hạn mức được duyệt}
- \text{Dư nợ/ cam kết sử dụng}
- \text{Phần giữ chỗ hợp lệ}
\]

Phải xác định chính sách có tính khoản giữ chỗ hay chỉ giao dịch đã phát sinh vào hạn mức sử dụng. Không cộng trùng cùng một nghĩa vụ ở trạng thái chờ và trạng thái đã phát sinh.

### Sai lệch cần phát hiện

- Giao dịch vượt ngưỡng nhưng được duyệt ở cấp thấp.
- Dùng sai tỷ giá hoặc tỷ giá đã hết hiệu lực.
- Giá trị quy đổi làm vượt ngưỡng nhưng không trình lại.
- Người duyệt đã hết quyền/ủy quyền.
- Người lập tự phê duyệt trái nguyên tắc phân tách.
- Lệnh thay đổi người thụ hưởng/số tiền sau duyệt.
- Hai yêu cầu độc lập bị gộp hoặc một retry bị tính thành hai lệnh.
- Khoản giữ bị tạo hai lần hoặc không được giải phóng.
- Giao dịch đã ghi Nợ nhưng vẫn bị giữ thêm lần nữa.
- Bút toán thành công nhưng trạng thái phê duyệt không truy vết được.
- Giao dịch unknown bị gửi lại và ghi sổ lần hai.
- Hạn mức bị vượt do nhiều chi nhánh cùng kiểm tra số dư cũ.

Mỗi sai lệch phải có mã giao dịch, khách hàng, tài khoản, loại nghiệp vụ, giá trị gốc/quy đổi, tỷ giá, người duyệt, quyết định, bút toán, trạng thái, nguyên nhân, người xử lý và hạn hoàn tất.

## 18. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra phê duyệt theo số tiền, đồng tiền và loại nghiệp vụ. Ngưỡng, tỷ giá, vai trò và cách cộng gộp phải lấy từ ma trận thẩm quyền và chính sách có hiệu lực; số liệu minh họa trong bài không phải hạn mức thực tế.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| AP-01 | Tạo giao dịch có số tiền và đồng tiền | Lưu đúng giá trị gốc, đồng tiền và loại nghiệp vụ |
| AP-02 | Giao dịch có phí/thuế | Xác định rõ cơ sở so ngưỡng: tiền gốc hay tổng ghi Nợ |
| AP-03 | Giao dịch nhiều vế tiền tệ | Không cộng trùng hai vế; dùng đúng cơ sở theo chính sách |
| AP-04 | Giao dịch ngoại tệ cần so ngưỡng VND | Quy đổi theo tỷ giá, nguồn và thời điểm được quy định |
| AP-05 | Tỷ giá thay đổi trước khi thực hiện | Tính lại giá trị; yêu cầu duyệt lại nếu vượt ngưỡng/biên độ |
| AP-06 | Không có tỷ giá trực tiếp | Dùng quy tắc quy đổi chéo được phê duyệt hoặc dừng xử lý |
| AP-07 | Giao dịch đúng ngưỡng cấp thấp | Chuyển đúng cấp có quyền và lưu căn cứ |
| AP-08 | Giao dịch vượt ngưỡng cấp hiện tại | Chuyển cấp cao hơn; không cho người cấp thấp tự duyệt |
| AP-09 | Giao dịch có yêu cầu phê duyệt chuyên môn | Có đủ phê duyệt giá trị và chuyên môn theo ma trận |
| AP-10 | Rút tiền mặt giá trị lớn | Kiểm tra số dư, quỹ, hạn mức và thẩm quyền quầy |
| AP-11 | Chuyển tiền trong nước | Kiểm tra số tiền, người thụ hưởng, tài khoản và hạn mức |
| AP-12 | Chuyển tiền quốc tế | Kiểm tra đồng tiền, tỷ giá, mục đích/chứng từ và cấp chuyên môn |
| AP-13 | Mua/bán ngoại tệ | Gắn phê duyệt với quote, tỷ giá, thời hạn và vị thế |
| AP-14 | Gửi/tất toán tiền gửi | Áp dụng đúng thẩm quyền và điều kiện lãi suất/sản phẩm |
| AP-15 | Giải ngân khoản vay | Không vượt hạn mức và đủ điều kiện tiên quyết |
| AP-16 | Tăng hạn mức tín dụng | Duyệt trên tổng hạn mức sau thay đổi và phơi nhiễm liên quan |
| AP-17 | Phát hành bảo lãnh | Dùng giá trị cam kết tối đa, không dùng số ký quỹ làm giá trị duyệt |
| AP-18 | Tăng giá trị bảo lãnh | Kiểm tra phần tăng và tổng cam kết sau sửa đổi |
| AP-19 | Miễn/giảm phí hoặc lãi | Xét đúng số tiền miễn giảm và quy tắc cộng dồn |
| AP-20 | Đảo/điều chỉnh bút toán | Có tham chiếu giao dịch gốc, lý do và phê duyệt độc lập |
| AP-21 | Hai giao dịch liên quan cùng nghĩa vụ | Cộng gộp theo quy tắc chống chia nhỏ |
| AP-22 | Hai chỉ thị có hóa đơn/mục đích riêng | Không tự gộp nếu chính sách xác định là độc lập |
| AP-23 | Batch có tổng giá trị lớn | Áp dụng ngưỡng tổng lô và ngưỡng từng dòng theo quy tắc |
| AP-24 | Dòng batch bị sửa sau duyệt | Yêu cầu duyệt lại theo phạm vi thay đổi |
| AP-25 | Người lập gửi giao dịch của mình | Không tự phê duyệt nếu chính sách yêu cầu maker-checker |
| AP-26 | Người phê duyệt không đủ quyền | Chặn phê duyệt và chỉ rõ thiếu thẩm quyền |
| AP-27 | Ủy quyền hết hạn/bị thu hồi | Không chấp nhận quyết định phê duyệt mới từ người đó |
| AP-28 | Người được ủy quyền muốn ủy quyền tiếp | Chỉ cho phép nếu quyết định gốc cho phép rõ ràng |
| AP-29 | Nhiều cấp phê duyệt | Kiểm tra đúng thứ tự/số lượng và quyền phủ quyết |
| AP-30 | Phê duyệt gắn với phiên bản lệnh | Lưu mã phiên bản và bản nội dung đủ để chứng minh chính xác lệnh được duyệt |
| AP-31 | Sửa số tiền/đồng tiền/người thụ hưởng sau duyệt | Vô hiệu hoặc yêu cầu duyệt lại theo chính sách |
| AP-32 | Quote ngoại hối hết hạn | Không thực hiện bằng phê duyệt/quote cũ |
| AP-33 | Giao dịch chờ phê duyệt có giữ chỗ | Giảm số dư khả dụng/hạn mức đúng một lần, không ghi sổ |
| AP-34 | Giao dịch bị từ chối | Giải phóng khoản giữ hợp lệ và lưu lý do |
| AP-35 | Giao dịch được duyệt nhưng chưa thực hiện | Không ghi Nợ/Ghi Có chỉ vì đã duyệt |
| AP-36 | Giao dịch thực hiện thành công | Chuyển khoản giữ thành bút toán thực tế, không trừ hai lần |
| AP-37 | Giao dịch thất bại chắc chắn | Giải phóng giữ và không tạo biến động tài chính |
| AP-38 | Một lệnh bị gửi lại sau timeout | Dùng mã gốc; không phê duyệt/ghi Nợ/gửi tiền lần hai |
| AP-39 | Hai giao dịch độc lập cùng số tiền | Có hai mã gốc, hai phê duyệt và hai biến động nếu đều thành công |
| AP-40 | Giao dịch unknown | Tra soát mã gốc, giữ trạng thái và không gửi lệnh mới |
| AP-41 | Hai chi nhánh trình giao dịch đồng thời | Hạn mức và quyền được kiểm tra trên trạng thái dùng chung |
| AP-42 | Nhiều giao dịch cùng dùng hạn mức người duyệt | Không vượt tổng hạn mức theo chính sách |
| AP-43 | Đối soát giá trị phê duyệt với lệnh thực hiện | Số tiền, đồng tiền, tỷ giá và phiên bản khớp |
| AP-44 | Đối soát số dư khả dụng | Không trừ khoản giữ lần hai sau khi đã ghi Nợ |
| AP-45 | Đối soát hạn mức tín dụng/cam kết | Không tính trùng khoản giữ và khoản đã phát sinh |
| AP-46 | Phê duyệt ngoại lệ | Có lý do, phạm vi, người duyệt, thời hạn và chứng từ |
| AP-47 | Từ chối giao dịch | Lưu lý do, cấp quyết định, thời điểm và thông báo |
| AP-48 | Tải cao làm phản hồi chậm | Theo dõi p95/p99; trạng thái unknown không bị coi là thất bại |
| AP-49 | Hồ sơ phê duyệt | Truy vết được người lập, kiểm tra, duyệt, thực hiện và bút toán |
| AP-50 | Đối soát cuối ngày | Phê duyệt, khoản giữ, số dư, hạn mức và giao dịch unknown khớp nhau |

Một ca nghiệm thu cần có chỉ thị khách hàng, số tiền/đồng tiền gốc, tỷ giá và thời điểm, ma trận thẩm quyền, danh sách vai trò, quyết định phê duyệt, khoản giữ, bút toán và trạng thái cuối. Với retry, chứng minh một mã nghiệp vụ gốc chỉ tạo một quyết định hiệu lực và một lần biến động số dư/hạn mức. Với hai chỉ thị độc lập, chứng minh hai mã gốc, căn cứ riêng, quyết định riêng và biến động cộng dồn chính xác.

## 19. Những lỗi nghiệp vụ cần tránh

- Dùng số tiền chuyển thay cho tổng ghi Nợ khi chính sách yêu cầu tính cả phí.
- Dùng sai đồng tiền cơ sở hoặc tỷ giá đã hết hiệu lực.
- Không lưu tỷ giá và thời điểm quy đổi dùng cho quyết định.
- Chỉ xét số tiền mà bỏ qua loại nghiệp vụ và rủi ro chuyên biệt.
- Dùng số tiền ký quỹ thay cho giá trị cam kết bảo lãnh.
- Không cộng gộp giao dịch cùng nghĩa vụ khi chính sách yêu cầu.
- Tự gộp hai giao dịch độc lập chỉ vì cùng tài khoản hoặc người thụ hưởng.
- Chia nhỏ giao dịch để né ngưỡng phê duyệt.
- Để người lập tự phê duyệt trái nguyên tắc phân tách.
- Chấp nhận người duyệt đã hết quyền hoặc ủy quyền hết hạn.
- Dùng phê duyệt cũ sau khi số tiền, đồng tiền, người thụ hưởng hoặc quote thay đổi.
- Nhầm trạng thái đã duyệt với đã ghi sổ.
- Giữ chỗ số dư/hạn mức hai lần cho một retry.
- Ghi Nợ lần hai khi giao dịch gốc đã thành công.
- Giải phóng khoản giữ khi kết quả vẫn unknown.
- Không giải phóng khoản giữ sau khi giao dịch thất bại chắc chắn.
- Tính trùng khoản giữ và dư nợ/cam kết đã phát sinh vào hạn mức.
- Phê duyệt ngoại lệ không có căn cứ hoặc thời hạn.
- Không đối soát quyết định phê duyệt với bút toán cuối ngày.

Phê duyệt theo số tiền, đồng tiền và loại nghiệp vụ phải dùng đúng cơ sở giá trị, tỷ giá và ma trận thẩm quyền có hiệu lực. Quyết định được gắn với phiên bản chỉ thị cụ thể; thay đổi trọng yếu phải được đánh giá lại. Khoản giữ chỗ chỉ ảnh hưởng số dư khả dụng/hạn mức theo quy tắc, còn bút toán chỉ phát sinh khi giao dịch thực hiện thành công. Một retry được tra cứu theo mã gốc và chỉ tạo một lần biến động; hai chỉ thị độc lập được phê duyệt và hạch toán riêng.
