# Dữ liệu đầu vào định lượng

## Mở đầu: kết quả định lượng chỉ đáng tin khi đầu vào có căn cứ

Một doanh nghiệp muốn ước lượng tổn thất tài chính hằng năm do ransomware đối với hệ thống quản lý khách hàng. Nhóm phân tích có thể tìm thấy số sự cố trong nhật ký an toàn thông tin, thời gian gián đoạn trong hệ thống quản lý dịch vụ, chi phí thuê chuyên gia từ phòng tài chính, số lượng hồ sơ khách hàng trong kho dữ liệu và kết quả diễn tập khôi phục. Tuy nhiên, các nguồn này dùng đơn vị, khoảng thời gian và cách ghi nhận khác nhau. Một sự cố có thể xuất hiện trong nhiều hệ thống; chi phí khắc phục có thể chưa được hạch toán; sự cố không được phát hiện có thể không có trong dữ liệu lịch sử. Nếu lấy các con số hiện có rồi đưa thẳng vào công thức, kết quả trông có vẻ chính xác nhưng có thể phản ánh sai mức rủi ro.

**Dữ liệu đầu vào định lượng** là tập hợp dữ liệu quan sát, số liệu vận hành, giả định, ước lượng chuyên gia và thông tin bối cảnh được sử dụng để mô hình hóa khả năng xảy ra và mức độ tổn thất của một kịch bản rủi ro. Đầu vào có thể là số đếm, tỷ lệ, thời gian, chi phí, phân bố xác suất, khoảng giá trị hoặc tham số của mô hình.

Trong module **SECURITY_GOVERNANCE_RISK**, dữ liệu đầu vào định lượng giúp chuyển đánh giá rủi ro thành ước lượng có thể so sánh và giải thích. Dữ liệu hỗ trợ quyết định về tài sản cần ưu tiên, mức đầu tư kiểm soát, phương án ứng phó, khẩu vị rủi ro và rủi ro còn lại. Chất lượng kết quả phụ thuộc vào việc xác định đúng kịch bản, chọn nguồn phù hợp, hiểu giới hạn dữ liệu và ghi lại các giả định.

Định lượng không có nghĩa là mọi thứ đều phải có một con số chính xác. Khi dữ liệu không đầy đủ, một khoảng ước lượng có căn cứ và nêu rõ độ không chắc chắn thường hữu ích hơn một con số duy nhất tạo cảm giác chắc chắn giả.

## 1. Dữ liệu đầu vào trong phân tích rủi ro định lượng là gì?

Phân tích rủi ro định lượng sử dụng dữ liệu và mô hình để ước lượng tần suất sự kiện, quy mô tổn thất hoặc phân bố kết quả trong một khoảng thời gian xác định. Đầu vào là những thông tin cần thiết để xây dựng và kiểm tra các ước lượng đó.

Tùy phương pháp, một mô hình có thể cần:

- Số lần sự kiện hoặc nỗ lực tấn công xảy ra trong một khoảng thời gian.
- Mức độ phơi nhiễm của tài sản, dịch vụ, người dùng hoặc dữ liệu.
- Xác suất một sự kiện dẫn đến tổn thất.
- Tần suất sự cố thực tế hoặc số sự kiện dự kiến trong năm.
- Mức tổn thất khi sự kiện xảy ra.
- Chi phí khắc phục, gián đoạn, điều tra, pháp lý và hỗ trợ khách hàng.
- Hiệu lực của kiểm soát phòng ngừa, phát hiện và khắc phục.
- Thời gian phát hiện, ứng phó và phục hồi.
- Các yếu tố bối cảnh như quy mô hoạt động, thay đổi công nghệ, nhà cung cấp và mối đe dọa.
- Giả định, khoảng giá trị và ý kiến chuyên gia cho những phần chưa có dữ liệu.

Không phải mọi mô hình đều cần tất cả các loại đầu vào. Người phân tích cần bắt đầu từ câu hỏi ra quyết định và cấu trúc kịch bản, sau đó mới xác định dữ liệu cần thu thập. Thu thập thật nhiều dữ liệu không bảo đảm mô hình tốt nếu dữ liệu không liên quan hoặc không thể truy xuất.

### Phân biệt dữ liệu đầu vào, tham số và kết quả

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Dữ liệu nguồn | Thông tin được ghi nhận hoặc thu thập từ hệ thống, hồ sơ hay chuyên gia | 12 sự cố trong 5 năm; 6 giờ gián đoạn; chi phí ứng phó 300 triệu đồng. |
| Tham số đầu vào | Giá trị hoặc phân bố được đưa vào mô hình sau khi xử lý dữ liệu | Tần suất tổn thất dự kiến 0,2 sự kiện/năm; mức tổn thất trung bình 500 triệu đồng. |
| Giả định | Điều kiện tạm dùng khi thiếu dữ liệu hoặc để xác định phạm vi | Giả định hệ thống vận hành 24/7 và một sự cố ảnh hưởng một cụm dịch vụ. |
| Kết quả mô hình | Giá trị hoặc phân bố được tính từ đầu vào và phương pháp | Tổn thất kỳ vọng hằng năm, phân vị P90 hoặc xác suất vượt ngưỡng. |
| Bằng chứng kiểm chứng | Tài liệu hỗ trợ dữ liệu, giả định và cách xử lý | Nhật ký sự cố, hóa đơn, báo cáo BIA, kết quả diễn tập và biên bản chuyên gia. |

Một con số được đưa vào bảng tính chưa tự động trở thành dữ liệu đáng tin. Cần biết nó đến từ đâu, được đo thế nào, áp dụng cho phạm vi nào và ai xác nhận.

## 2. Bắt đầu từ câu hỏi và kịch bản rủi ro

Trước khi thu thập dữ liệu, cần xác định câu hỏi mà phân tích phải hỗ trợ. Ví dụ:

- Tổn thất hằng năm do gián đoạn hệ thống thanh toán có thể nằm trong khoảng nào?
- Nếu dữ liệu khách hàng bị lộ, chi phí trực tiếp và hậu quả thứ cấp có thể là bao nhiêu?
- Một biện pháp xác thực mạnh có thể làm giảm tần suất sự cố hoặc tổn thất dự kiến đến mức nào?
- Có nên đầu tư thêm năng lực khôi phục để giảm thời gian gián đoạn?
- Rủi ro còn lại có vượt khẩu vị hoặc ngưỡng tổ chức đã phê duyệt không?

### 2.1. Mô tả kịch bản đủ cụ thể

Một kịch bản định lượng nên nêu:

1. Tài sản, dịch vụ hoặc quy trình bị ảnh hưởng.
2. Mối đe dọa hoặc điều kiện khởi phát.
3. Sự kiện có thể xảy ra.
4. Hậu quả có thể phát sinh.
5. Phạm vi và khoảng thời gian đánh giá.
6. Kiểm soát hiện có được xét trong mô hình.

Ví dụ:

> Do tài khoản quản trị của nền tảng CRM có thể bị chiếm đoạt, kẻ tấn công có thể mã hóa dữ liệu và làm gián đoạn dịch vụ. Tổ chức phải điều tra, khôi phục dữ liệu, hỗ trợ khách hàng và xử lý giao dịch tồn đọng. Phân tích ước lượng số sự kiện gây tổn thất trong một năm và chi phí cho mỗi sự kiện.

Kịch bản này xác định được dữ liệu cần tìm: số lần sự kiện, số tài khoản phơi nhiễm, lịch sử sự cố, thời gian gián đoạn, chi phí phục hồi, quy mô khách hàng và hiệu lực kiểm soát. Nếu chỉ ghi “rủi ro ransomware”, phạm vi có thể quá rộng để chọn dữ liệu phù hợp.

### 2.2. Xác định đơn vị phân tích và kỳ thời gian

Đơn vị phân tích có thể là một hệ thống, dịch vụ, quy trình, tập dữ liệu, đơn vị kinh doanh hoặc toàn doanh nghiệp. Kỳ thời gian có thể là một năm, một quý hoặc vòng đời của dự án.

Phải thống nhất đơn vị và kỳ thời gian giữa các nguồn. Ví dụ, số sự cố trong 36 tháng không thể so trực tiếp với số sự kiện của một quý nếu chưa chuẩn hóa. Chi phí theo tháng cần được quy đổi về cùng kỳ; số liệu tiền tệ cần ghi rõ loại tiền, năm giá và cách xử lý lạm phát.

## 3. Các nhóm dữ liệu đầu vào chính

### 3.1. Dữ liệu về sự kiện và tần suất

Dữ liệu sự kiện giúp ước lượng tần suất một kịch bản có thể dẫn đến tổn thất. Nguồn có thể gồm:

- Sự cố an toàn thông tin đã xác nhận.
- Sự kiện gần xảy ra (near miss) hoặc cảnh báo được xử lý trước khi gây tổn thất.
- Nỗ lực tấn công, lần đăng nhập bất thường hoặc số lần khai thác được ghi nhận.
- Số lần gián đoạn, lỗi dịch vụ, thay đổi thất bại hoặc yêu cầu khôi phục.
- Báo cáo từ nhà cung cấp, đối tác hoặc ngành.
- Kết quả kiểm thử xâm nhập, diễn tập và kiểm tra kiểm soát.

Khi dùng số đếm, cần xác định một bản ghi tương ứng với điều gì: cảnh báo, nỗ lực, sự kiện, sự cố hay một đợt sự cố. Một cuộc tấn công kéo dài nhiều ngày có thể tạo hàng nghìn cảnh báo nhưng chỉ là một sự kiện tổn thất. Nếu đếm cảnh báo như sự cố, tần suất sẽ bị phóng đại.

Các trường dữ liệu hữu ích:

| Trường | Mục đích |
| --- | --- |
| Event/Incident ID | Nhận diện duy nhất và loại bản ghi trùng |
| Thời điểm bắt đầu, phát hiện, kết thúc | Xác định kỳ, thời gian tồn tại và thời gian xử lý |
| Tài sản/dịch vụ | Xác định phạm vi và mức phơi nhiễm |
| Loại sự kiện và nguyên nhân | Phân nhóm kịch bản nhất quán |
| Mức độ nghiêm trọng | So sánh sự kiện theo tiêu chí chung |
| Trạng thái xác minh | Phân biệt cảnh báo, nghi ngờ và sự cố đã xác nhận |
| Hậu quả/tổn thất | Liên kết với dữ liệu mức độ tổn thất |
| Kiểm soát đã hoạt động | Xem xét vai trò của kiểm soát |

Không nên dùng số sự cố đã ghi nhận như một phép đo hoàn hảo của tần suất thực tế. Những sự kiện không được phát hiện, không được báo cáo hoặc bị phân loại sai sẽ làm dữ liệu thiếu.

### 3.2. Dữ liệu về mức độ phơi nhiễm

Phơi nhiễm mô tả quy mô hoạt động hoặc cơ hội mà rủi ro có thể tác động. Tần suất sự kiện thường cần được xem xét theo một mẫu số phù hợp, chẳng hạn:

- Số tài khoản, tài khoản đặc quyền hoặc người dùng có quyền truy cập.
- Số máy chủ, thiết bị, ứng dụng hoặc điểm cuối Internet.
- Số giao dịch, phiên truy cập, yêu cầu API hoặc lượt xử lý dữ liệu.
- Số khách hàng, hồ sơ hoặc bản ghi nhạy cảm.
- Số lần thay đổi sản xuất hoặc lần triển khai.
- Số nhà cung cấp trọng yếu và kết nối bên thứ ba.
- Số giờ vận hành hoặc số ngày hệ thống được cung cấp.

Ví dụ, 10 sự cố đăng nhập bất thường trong 1 triệu phiên khác với 10 sự cố trong 10 nghìn phiên. Số lượng tuyệt đối giống nhau nhưng tỷ lệ phơi nhiễm khác nhau. Mẫu số phải có cùng phạm vi, kỳ thời gian và định nghĩa với tử số.

### 3.3. Dữ liệu về khả năng sự kiện dẫn đến tổn thất

Không phải mọi nỗ lực hoặc bất thường đều dẫn đến tổn thất. Mô hình có thể cần ước lượng xác suất một nỗ lực thành công, một điểm yếu bị khai thác hoặc một sự kiện vượt qua kiểm soát.

Đầu vào có thể gồm:

- Tỷ lệ nỗ lực tấn công dẫn đến xâm nhập được xác nhận.
- Tỷ lệ lỗ hổng bị khai thác trong môi trường có mức phơi nhiễm tương tự.
- Kết quả kiểm thử kiểm soát và kiểm thử xâm nhập.
- Tỷ lệ giao dịch bất thường được chặn trước khi hoàn tất.
- Tỷ lệ cảnh báo được phát hiện trước khi hậu quả mở rộng.
- Mức độ phức tạp, quyền cần thiết và điều kiện để khai thác.
- Năng lực của đối tượng đe dọa và hiệu lực kiểm soát hiện có.

Các tỷ lệ này thường nhạy với bối cảnh. Tỷ lệ từ một ngành hoặc công nghệ khác không nên áp dụng trực tiếp nếu chưa kiểm tra tính tương đồng. Khi số mẫu nhỏ, cần dùng khoảng xác suất hoặc phân tích độ nhạy thay vì khẳng định một tỷ lệ chính xác.

### 3.4. Dữ liệu về mức độ tổn thất

Mức độ tổn thất (loss magnitude) mô tả quy mô hậu quả khi sự kiện gây tổn thất xảy ra. Có thể chia thành tổn thất trực tiếp và tổn thất thứ cấp để tránh bỏ sót hoặc cộng trùng.

**Tổn thất trực tiếp** có thể gồm:

- Chi phí điều tra, ứng phó và thuê chuyên gia.
- Chi phí khôi phục hệ thống, dữ liệu, thiết bị hoặc dịch vụ.
- Chi phí làm thêm, nhân lực tạm thời và xử lý thủ công.
- Doanh thu mất đi trong thời gian gián đoạn.
- Chi phí thay thế công nghệ hoặc tăng năng lực hạ tầng.
- Chi phí hỗ trợ khách hàng và xử lý giao dịch tồn đọng.

**Tổn thất thứ cấp** có thể gồm:

- Chi phí pháp lý, tư vấn, điều tra độc lập và xử lý khiếu nại.
- Nghĩa vụ bồi thường hoặc chi phí hợp đồng khi có căn cứ.
- Chi phí thông báo và hỗ trợ người bị ảnh hưởng.
- Mất khách hàng, giảm doanh thu trong tương lai hoặc chậm cơ hội kinh doanh.
- Tác động đến đối tác, chuỗi cung ứng và khả năng huy động vốn.
- Hậu quả pháp lý, quy định hoặc danh tiếng.

Không phải mọi hậu quả đều có thể quy đổi thành tiền một cách đáng tin cậy. Có thể giữ riêng các chiều phi tài chính hoặc dùng khoảng ước lượng kèm giải thích. Không nên cộng một khoản “mất doanh thu” và một khoản “mất khách hàng” nếu hai khoản đang phản ánh cùng một tác động.

### 3.5. Dữ liệu về hiệu lực kiểm soát

Kiểm soát ảnh hưởng đến khả năng sự kiện xảy ra, khả năng sự kiện gây tổn thất hoặc mức độ hậu quả. Dữ liệu có thể gồm:

- Tỷ lệ tài khoản được bảo vệ bằng MFA.
- Tỷ lệ lỗ hổng nghiêm trọng được xử lý đúng hạn.
- Tỷ lệ thay đổi có phê duyệt và kiểm thử.
- Tỷ lệ cảnh báo được xử lý trong SLA.
- Thời gian trung bình phát hiện và khống chế sự cố.
- Tỷ lệ bản sao lưu được kiểm tra và khôi phục thành công.
- Kết quả kiểm thử phân đoạn mạng, quyền truy cập và cấu hình.
- Số lượng ngoại lệ và thời gian tồn tại.

Một kiểm soát được triển khai không có nghĩa là nó hoạt động hiệu quả. Cần phân biệt thiết kế kiểm soát, mức độ bao phủ và hiệu lực vận hành. Ví dụ, MFA có thể được bật cho 95% tài khoản nhưng 5% còn lại có thể là tài khoản quản trị trọng yếu. Tỷ lệ tổng thể không thể hiện đầy đủ rủi ro.

### 3.6. Dữ liệu thời gian và phục hồi

Đối với rủi ro gián đoạn, thời gian là đầu vào quan trọng:

- Thời gian từ khi sự kiện xảy ra đến khi được phát hiện.
- Thời gian điều tra và xác định phạm vi.
- Thời gian khống chế, loại bỏ nguyên nhân và khôi phục.
- Thời gian tồn đọng được xử lý hết.
- RTO và RPO của dịch vụ.
- Kết quả diễn tập và kiểm thử khôi phục.
- Thời gian gián đoạn của nhà cung cấp hoặc thành phần phụ thuộc.

Thời gian trung bình có thể che khuất một số trường hợp kéo dài bất thường. Nên xem phân bố, trung vị, phân vị cao và số trường hợp vượt ngưỡng, đặc biệt với dịch vụ trọng yếu.

### 3.7. Dữ liệu bối cảnh kinh doanh và vận hành

Để quy đổi hậu quả, mô hình có thể cần:

- Doanh thu hoặc giá trị giao dịch theo giờ/ngày.
- Số lượng giao dịch và tỷ lệ giao dịch có thể xử lý bù.
- Chi phí nhân sự theo giờ và chi phí vận hành bổ sung.
- Số khách hàng, mức độ quan trọng và phân khúc dịch vụ.
- SLA, điều khoản bồi thường và cam kết thời gian.
- Lịch vận hành, mùa cao điểm và thời điểm chốt sổ.
- Mức độ phụ thuộc giữa các dịch vụ và đơn vị.

Ví dụ, gián đoạn trong giờ cao điểm có thể gây tác động lớn hơn cùng khoảng thời gian vào giờ thấp điểm. Dữ liệu doanh thu trung bình cả ngày có thể không phản ánh đúng đặc điểm này.

### 3.8. Dữ liệu bên ngoài

Khi dữ liệu nội bộ ít, có thể tham khảo:

- Báo cáo sự cố và xu hướng đe dọa của ngành.
- Dữ liệu tổn thất tổng hợp từ hiệp hội, tổ chức nghiên cứu hoặc cơ quan chuyên môn.
- Thông tin về lỗ hổng, chiến thuật và kỹ thuật tấn công.
- Báo cáo công khai về chi phí phục hồi hoặc gián đoạn.
- Dữ liệu bảo hiểm và yêu cầu bồi thường nếu có quyền sử dụng.
- Báo cáo bảo đảm và mức dịch vụ của nhà cung cấp.

Dữ liệu bên ngoài cần được kiểm tra về nguồn, kỳ thu thập, định nghĩa, phạm vi, quy mô mẫu và mức tương đồng. Một báo cáo về doanh nghiệp lớn ở thị trường khác có thể không đại diện cho tổ chức nhỏ hoặc ngành có quy trình khác.

### 3.9. Ý kiến chuyên gia và giả định

Khi dữ liệu quan sát thiếu, chuyên gia có thể ước lượng:

- Số sự kiện dự kiến trong một năm.
- Tỷ lệ một nỗ lực dẫn đến tổn thất.
- Khoảng chi phí xử lý một sự cố.
- Thời gian khôi phục trong điều kiện cụ thể.
- Khả năng kiểm soát làm giảm tần suất hoặc hậu quả.

Ý kiến chuyên gia cần có người tham gia, chuyên môn liên quan, câu hỏi cụ thể, cách tổng hợp, giả định và mức độ tự tin. Có thể hỏi theo khoảng thấp – thường gặp – cao hoặc theo phân vị để tránh ép chuyên gia đưa ra một giá trị chính xác giả.

## 4. Tham số tần suất và mức độ tổn thất

Nhiều phương pháp định lượng tách rủi ro thành hai thành phần chính:

- **Tần suất tổn thất (loss frequency):** số sự kiện gây tổn thất dự kiến trong một khoảng thời gian.
- **Mức độ tổn thất (loss magnitude):** quy mô tổn thất khi một sự kiện xảy ra.

Trong mô hình đơn giản, tổn thất kỳ vọng hằng năm có thể được ước lượng:

\[
\text{AEL} = \text{LEF} \times \text{LM}_{\text{mean}}
\]

Trong đó:

- AEL (Annualized Expected Loss) là tổn thất kỳ vọng hằng năm.
- LEF (Loss Event Frequency) là số sự kiện gây tổn thất kỳ vọng trong một năm.
- \(\text{LM}_{\text{mean}}\) là mức tổn thất trung bình cho mỗi sự kiện.

Ví dụ minh họa: nếu mô hình ước lượng trung bình 0,2 sự kiện gây tổn thất mỗi năm và mức tổn thất trung bình là 500 triệu đồng/sự kiện, thì:

\[
0{,}2 \times 500 = 100 \text{ triệu đồng/năm}
\]

Con số 100 triệu đồng là giá trị kỳ vọng dài hạn theo giả định mô hình. Nó không có nghĩa tổ chức chắc chắn mất đúng 100 triệu đồng mỗi năm. Có năm không có sự kiện; có năm có một hoặc nhiều sự kiện và tổn thất có thể lớn hơn nhiều.

### 4.1. Không nhầm số sự kiện với xác suất

Tần suất kỳ vọng có đơn vị “sự kiện/năm” và có thể lớn hơn 1. Xác suất có ít nhất một sự kiện trong năm nằm trong khoảng từ 0 đến 1. Hai đại lượng không giống nhau.

Nếu mô hình giả định số sự kiện tuân theo phân bố Poisson với tham số \(\lambda\) sự kiện/năm, xác suất có ít nhất một sự kiện trong một năm là:

\[
P(N \geq 1) = 1 - e^{-\lambda}
\]

Với \(\lambda = 0{,}2\), xác suất có ít nhất một sự kiện trong năm xấp xỉ 18,1%, theo giả định Poisson. Đây là ví dụ mô hình hóa, không phải kết luận cho một tổ chức cụ thể. Giả định Poisson cần được xem xét; sự kiện có thể tập trung theo đợt, phụ thuộc mùa vụ hoặc thay đổi theo mức phơi nhiễm.

### 4.2. Mô hình hóa phân bố thay vì một giá trị đơn

Tần suất và mức độ tổn thất thường không cố định. Một mô hình có thể biểu diễn:

- Tần suất bằng một phân bố phù hợp với số sự kiện trong kỳ.
- Mức độ tổn thất bằng phân bố hoặc khoảng giá trị cho chi phí mỗi sự kiện.
- Các yếu tố phụ thuộc như thời gian phục hồi, quy mô dữ liệu và mức phơi nhiễm.

Ví dụ, mức tổn thất có thể có phần lớn sự kiện ở mức vài chục triệu đồng nhưng một số ít sự kiện gây tổn thất hàng tỷ đồng. Dùng một giá trị trung bình duy nhất có thể không thể hiện rủi ro đuôi phân bố. Khi quyết định cần quan tâm đến khả năng vượt ngưỡng, nên xem thêm phân vị, kịch bản nghiêm trọng hợp lý và phân tích độ nhạy.

## 5. Nguồn dữ liệu nội bộ và cách khai thác

Các nguồn nội bộ thường hữu ích vì phản ánh hệ thống, quy trình và mức phơi nhiễm của chính tổ chức. Tuy nhiên, dữ liệu nằm ở nhiều hệ thống và được tạo ra cho mục đích khác nhau.

| Nguồn | Dữ liệu có thể khai thác | Lưu ý |
| --- | --- | --- |
| Hệ thống quản lý sự cố/SOC | Sự kiện, thời điểm, loại tấn công, tài sản, mức nghiêm trọng | Phân biệt cảnh báo với sự cố được xác nhận; xử lý bản ghi trùng |
| ITSM/service desk | Thời gian gián đoạn, yêu cầu hỗ trợ, lỗi vận hành và khôi phục | Mã ticket có thể gộp nhiều sự kiện hoặc một sự kiện có nhiều ticket |
| SIEM/EDR/NDR | Lượt phát hiện, thiết bị, tài khoản và hành vi bất thường | Dữ liệu phụ thuộc phạm vi cảm biến, quy tắc phát hiện và thời gian lưu |
| CMDB/danh mục tài sản | Số lượng hệ thống, thiết bị, chủ sở hữu và mức quan trọng | Kiểm tra tính đầy đủ và tài sản chưa được quản lý |
| IAM/PAM | Tài khoản, quyền, truy cập đặc quyền và kết quả rà soát | Tách tài khoản người dùng, dịch vụ và tài khoản dùng chung |
| Quản lý lỗ hổng | Điểm yếu, mức nghiêm trọng, thời gian tồn tại và thời gian khắc phục | Điểm kỹ thuật không tự động là xác suất bị khai thác hoặc mức tổn thất |
| Quản lý thay đổi | Số thay đổi, thay đổi thất bại, rollback và sự cố sau triển khai | Cần thống nhất định nghĩa thay đổi thất bại |
| Tài chính/kế toán | Chi phí điều tra, phục hồi, thuê ngoài, bồi thường và doanh thu | Có thể thiếu chi phí cơ hội hoặc chi phí chưa được phân bổ |
| BIA/BCP/DR | Mức quan trọng, RTO, RPO, phụ thuộc và thời gian khôi phục | Kiểm tra ngày cập nhật và kết quả kiểm thử thực tế |
| CRM/ERP/kinh doanh | Số khách hàng, giao dịch, doanh thu và quy trình | Xác định quyền sử dụng và phạm vi dữ liệu cá nhân |
| Quản lý nhà cung cấp | SLA, thời gian gián đoạn, sự cố và báo cáo bảo đảm | Phân biệt cam kết hợp đồng với kết quả thực tế |

### 5.1. Liên kết các nguồn bằng mã tham chiếu

Một sự cố có thể có mã trong hệ thống SOC, mã ticket trong ITSM, mã thay đổi trong hệ thống triển khai và mã chi phí trong kế toán. Cần có khóa liên kết hoặc bảng ánh xạ để nhận diện các bản ghi cùng một sự kiện.

Ví dụ:

| Incident ID | ITSM Ticket | Change ID | Tài sản | Loss record |
| --- | --- | --- | --- | --- |
| INC-1042 | INC-SD-7781 | CHG-2209 | CRM-PROD-01 | LOSS-2026-018 |

Mã trên chỉ minh họa. Trong thực tế, cần kiểm tra quan hệ một-nhiều: một sự cố có thể tạo nhiều ticket hoặc nhiều thay đổi, và một thay đổi có thể liên quan nhiều sự cố.

### 5.2. Đối chiếu và khử trùng lặp

Trước khi tính toán, cần xác định quy tắc:

- Khi nào hai bản ghi được xem là cùng một sự kiện?
- Một sự kiện kéo dài nhiều ngày được tính một lần hay nhiều lần?
- Một sự cố ảnh hưởng nhiều hệ thống được ghi theo sự kiện hay theo tài sản?
- Cảnh báo được chặn trước khi gây tổn thất có được tính vào dữ liệu tần suất sự kiện gây tổn thất không?
- Chi phí chung của một sự cố được phân bổ thế nào để tránh cộng nhiều lần?

Quy tắc cần được ghi trong từ điển dữ liệu. Nếu thay đổi cách đếm, cần lưu phiên bản và đánh giá ảnh hưởng đến xu hướng lịch sử.

## 6. Chuẩn hóa dữ liệu trước khi đưa vào mô hình

Dữ liệu thô thường không thể đưa trực tiếp vào mô hình. Cần chuẩn hóa định nghĩa, đơn vị, phạm vi và kỳ thời gian.

### 6.1. Chuẩn hóa đơn vị và kỳ thời gian

- Quy đổi chi phí về cùng loại tiền tệ và năm giá.
- Ghi rõ số tiền là trước hay sau thuế, chi phí trực tiếp hay tổng chi phí.
- Chuẩn hóa thời gian theo giờ, ngày hoặc phút và xác định múi giờ.
- Dùng cùng kỳ quan sát, chẳng hạn theo năm hoặc theo quý.
- Ghi rõ mẫu số khi tính tỷ lệ: trên mỗi tài khoản, giao dịch, thiết bị hay giờ vận hành.

Ví dụ, tỷ lệ sự cố theo số thiết bị cần dùng số thiết bị trung bình trong kỳ hoặc một quy tắc xác định rõ. Dùng số thiết bị cuối kỳ cho toàn bộ dữ liệu nhiều năm có thể làm sai tỷ lệ nếu quy mô thay đổi đáng kể.

### 6.2. Chuẩn hóa định nghĩa

Các đơn vị có thể dùng cùng từ nhưng ý nghĩa khác nhau. “Sự cố nghiêm trọng”, “gián đoạn”, “khách hàng bị ảnh hưởng” hoặc “chi phí khắc phục” cần được định nghĩa thống nhất.

Từ điển dữ liệu nên ghi:

- Tên trường và định nghĩa.
- Kiểu dữ liệu, đơn vị và định dạng.
- Nguồn hệ thống và chủ sở hữu dữ liệu.
- Quy tắc tính, lọc, gộp và loại trừ.
- Phạm vi, kỳ thời gian và tần suất cập nhật.
- Giá trị hợp lệ, cách xử lý thiếu và ngoại lệ.
- Phiên bản và lịch sử thay đổi.

### 6.3. Xử lý dữ liệu thiếu

Dữ liệu thiếu không đồng nghĩa với giá trị bằng không. Nếu tổ chức không có bản ghi về tổn thất, có thể là không xảy ra tổn thất, nhưng cũng có thể là không phát hiện, không báo cáo hoặc không ghi nhận chi phí.

Các cách xử lý có thể gồm:

- Giữ trạng thái thiếu và nêu rõ số lượng bản ghi bị thiếu.
- Thu thập bổ sung từ nguồn khác.
- Ước lượng bằng khoảng hoặc ý kiến chuyên gia.
- Dùng phương pháp thống kê phù hợp khi giả định về cơ chế thiếu dữ liệu có thể bảo vệ được.
- Thực hiện phân tích độ nhạy để xem kết quả thay đổi ra sao.

Không nên tự động thay mọi giá trị thiếu bằng 0 hoặc giá trị trung bình. Cách xử lý cần phù hợp với loại biến và được ghi lại.

### 6.4. Xử lý ngoại lệ

Một khoản tổn thất rất lớn có thể là sự kiện đặc biệt nhưng cũng có thể là phần quan trọng nhất của phân bố rủi ro. Không nên loại bỏ ngoại lệ chỉ vì nó làm trung bình tăng cao.

Trước khi xử lý, cần xác minh:

- Bản ghi có sai đơn vị, trùng lặp hoặc lỗi nhập liệu không?
- Khoản chi phí có thuộc kịch bản đang phân tích không?
- Đây là sự kiện hiếm nhưng có thật hay dữ liệu sai?
- Có thay đổi công nghệ hoặc mô hình kinh doanh làm dữ liệu cũ không còn tương đồng không?
- Mô hình có cần phân tích riêng nhóm tổn thất lớn không?

Nếu loại trừ một điểm dữ liệu, phải ghi lý do và trình bày kết quả có/không có điểm đó khi nó ảnh hưởng đáng kể đến kết luận.

### 6.5. Chuẩn hóa theo thay đổi quy mô

Số sự cố có thể tăng vì tổ chức có thêm hệ thống, tài khoản hoặc giao dịch, chứ không nhất thiết vì tỷ lệ rủi ro tăng. Cần xem cả số tuyệt đối và tỷ lệ theo mức phơi nhiễm.

Ví dụ, số sự cố tăng từ 5 lên 8 trong khi số phiên truy cập tăng gấp đôi. Tỷ lệ sự cố trên mỗi triệu phiên có thể giảm dù số lượng tuyệt đối tăng. Báo cáo nên trình bày cả hai để người ra quyết định hiểu đúng.

## 7. Chất lượng dữ liệu và độ tin cậy

Chất lượng dữ liệu cần được đánh giá trước khi đưa vào mô hình và tiếp tục theo dõi trong suốt vòng đời phân tích.

| Tiêu chí | Câu hỏi kiểm tra | Ví dụ vấn đề |
| --- | --- | --- |
| Chính xác | Giá trị có phản ánh đúng sự kiện hoặc chi phí không? | Chi phí ứng phó bị ghi thiếu một hợp đồng tư vấn. |
| Đầy đủ | Có thiếu tài sản, kỳ thời gian hoặc nhóm sự cố không? | Nhật ký chỉ bao phủ máy chủ, không có thiết bị đầu cuối. |
| Nhất quán | Định nghĩa và đơn vị có giống nhau giữa nguồn không? | Một đơn vị tính thời gian theo phút, đơn vị khác theo giờ. |
| Kịp thời | Dữ liệu có được cập nhật đủ nhanh cho quyết định không? | Hồ sơ sự cố được đóng sau nhiều tháng. |
| Có thể truy xuất | Có biết nguồn, người tạo và cách biến đổi không? | Một bảng tính không có liên kết đến hệ thống gốc. |
| Có thể so sánh | Phạm vi và phương pháp có ổn định qua thời gian không? | Quy trình phân loại sự cố thay đổi giữa các năm. |
| Đại diện | Dữ liệu có phản ánh nhóm tài sản và điều kiện đang đánh giá không? | Dùng dữ liệu của môi trường thử nghiệm để ước lượng hệ thống sản xuất. |

### 7.1. Chấm mức tin cậy của đầu vào

Tổ chức có thể phân loại mức tin cậy theo quy tắc đơn giản:

- **Cao:** dữ liệu nội bộ đã xác minh, phạm vi đầy đủ, định nghĩa ổn định và có thể truy xuất.
- **Trung bình:** dữ liệu có liên quan nhưng còn thiếu một phần, cần điều chỉnh hoặc có giới hạn mẫu.
- **Thấp:** chủ yếu dựa trên giả định, dữ liệu bên ngoài chưa được hiệu chỉnh hoặc ý kiến chuyên gia với độ bất định lớn.

Mức tin cậy không phải là một xác suất thống kê nếu chưa có phương pháp hiệu chuẩn. Cần nêu tiêu chí xếp loại và không dùng nhãn “cao” chỉ vì nguồn là hệ thống tự động.

### 7.2. Ma trận chất lượng và hành động

| Tình trạng | Cách xử lý |
| --- | --- |
| Đầu vào tin cậy cao, liên quan trực tiếp | Có thể sử dụng sau khi kiểm tra phạm vi và đơn vị |
| Đầu vào tin cậy trung bình | Bổ sung xác minh, ghi giả định và kiểm tra độ nhạy |
| Đầu vào tin cậy thấp | Dùng khoảng rộng, kịch bản hoặc ý kiến chuyên gia; nêu rõ giới hạn |
| Không có dữ liệu quan trọng | Không tự điền số; xác định nguồn bổ sung hoặc báo cáo rằng chưa đủ cơ sở định lượng |

Nếu dữ liệu quan trọng có độ tin cậy thấp, kết quả nên được trình bày như một khoảng hoặc phân tích kịch bản. Không nên báo cáo một giá trị duy nhất với nhiều chữ số thập phân.

## 8. Ước lượng khi dữ liệu lịch sử không đầy đủ

Nhiều tổ chức không có đủ sự cố hoặc dữ liệu tổn thất để ước lượng phân bố đáng tin cậy. Điều này đặc biệt phổ biến với sự kiện nghiêm trọng nhưng hiếm gặp.

### 8.1. Kết hợp nhiều nguồn

Có thể kết hợp:

- Dữ liệu nội bộ của tổ chức.
- Dữ liệu ngành hoặc báo cáo công khai.
- Kết quả kiểm thử, diễn tập và đánh giá kỹ thuật.
- Dữ liệu vận hành và mức phơi nhiễm.
- Ý kiến chuyên gia từ các đơn vị khác nhau.

Khi kết hợp, cần kiểm tra tính tương đồng về quy mô, ngành, công nghệ, thời gian, định nghĩa sự kiện và môi trường kiểm soát. Dữ liệu bên ngoài không nên được coi là đại diện cho tổ chức nếu chưa điều chỉnh.

### 8.2. Ước lượng theo khoảng

Thay vì yêu cầu chuyên gia đưa ra một giá trị duy nhất, có thể hỏi:

- Mức thấp hợp lý nếu điều kiện thuận lợi là bao nhiêu?
- Mức thường gặp trong điều kiện hiện tại là bao nhiêu?
- Mức cao hợp lý nếu nhiều yếu tố bất lợi cùng xuất hiện là bao nhiêu?
- Có những giả định nào làm thay đổi khoảng này?
- Bằng chứng nào có thể thu thập để thu hẹp khoảng?

Ví dụ, chi phí xử lý một sự cố có thể được ước lượng:

| Thành phần | Thấp | Cơ sở | Cao |
| --- | ---: | ---: | ---: |
| Điều tra và ứng phó | 80 triệu | 150 triệu | 300 triệu |
| Khôi phục hệ thống | 50 triệu | 120 triệu | 250 triệu |
| Hỗ trợ khách hàng và xử lý tồn đọng | 20 triệu | 80 triệu | 200 triệu |
| Chi phí pháp lý/tư vấn | 10 triệu | 50 triệu | 150 triệu |
| Tổng minh họa | 160 triệu | 400 triệu | 900 triệu |

Các giá trị trên chỉ minh họa cấu trúc ước lượng. Khi tính tổng, cần xác định các khoản có trùng lặp hay không, và liệu chi phí thứ cấp có được tính trong phạm vi mô hình hay báo cáo riêng.

### 8.3. Khai thác ý kiến chuyên gia có cấu trúc

Một quy trình lấy ý kiến có thể gồm:

1. Chọn chuyên gia có hiểu biết trực tiếp về kịch bản, hệ thống, chi phí hoặc kiểm soát.
2. Cung cấp mô tả kịch bản và định nghĩa các tham số.
3. Hỏi độc lập trước khi thảo luận để tránh một ý kiến có ảnh hưởng quá mức.
4. Thu thập khoảng thấp, cơ sở, cao hoặc các phân vị.
5. Yêu cầu giải thích bằng chứng và giả định.
6. So sánh khác biệt, làm rõ vì sao các ước lượng không giống nhau.
7. Tổng hợp theo phương pháp được quy định và lưu dấu vết.
8. Cập nhật khi có dữ liệu mới.

Có thể dùng kỹ thuật Delphi hoặc vòng hỏi đáp lặp lại khi cần hội tụ ý kiến. Tuy nhiên, hội tụ không có nghĩa là mọi chuyên gia phải đưa ra cùng một con số; bất đồng có căn cứ cần được lưu lại.

## 9. Độ không chắc chắn, tương quan và phân bố

Một mô hình định lượng thường có nhiều tham số không chắc chắn. Cần phân biệt:

- **Biến thiên tự nhiên (variability):** kết quả khác nhau giữa các sự kiện, dù điều kiện mô hình tương tự.
- **Độ không chắc chắn về tri thức (epistemic uncertainty):** thiếu hiểu biết hoặc dữ liệu về tham số, phạm vi hay cơ chế.
- **Độ không chắc chắn mô hình:** lựa chọn cấu trúc hoặc giả định mô hình có thể chưa phản ánh đầy đủ thực tế.

Ví dụ, chi phí phục hồi khác nhau giữa các sự cố là biến thiên; việc chưa biết tỷ lệ sự cố không được phát hiện là độ không chắc chắn về dữ liệu; giả định tần suất tuân theo Poisson là một lựa chọn mô hình cần kiểm tra.

### 9.1. Chọn phân bố phù hợp

Một số dạng phân bố có thể được dùng tùy loại dữ liệu và giả định:

| Loại dữ liệu | Phân bố hoặc cách biểu diễn có thể cân nhắc | Lưu ý |
| --- | --- | --- |
| Số sự kiện trong một kỳ | Poisson hoặc Negative Binomial | Cần xem xét tính độc lập, ổn định và hiện tượng tập trung theo đợt |
| Xác suất thành công/thất bại | Bernoulli hoặc Binomial | Cần xác định phép thử, mẫu số và tính độc lập |
| Thời gian đến sự kiện | Phân tích thời gian sống hoặc phân bố thời gian phù hợp | Cần xử lý dữ liệu kiểm duyệt và thay đổi mức phơi nhiễm |
| Chi phí tổn thất dương | Lognormal, Gamma, Weibull hoặc phân bố phù hợp khác | Tổn thất thường lệch phải; cần kiểm tra dữ liệu và đuôi phân bố |
| Giá trị trong khoảng giới hạn | Uniform hoặc Triangular khi thiếu dữ liệu hơn | Đây là giả định, không phải lựa chọn mặc định tốt nhất |
| Ý kiến chuyên gia theo phân vị | Khoảng thấp/cơ sở/cao hoặc phân bố được hiệu chuẩn | Cần ghi cách chuyển ý kiến thành tham số |

Không nên chọn phân bố chỉ vì phần mềm có sẵn. Cần xem dạng dữ liệu, số lượng quan sát, mức phù hợp, giả định và mục đích sử dụng. Với mẫu nhỏ, việc kiểm định thống kê có thể không đủ sức phân biệt các phân bố; nên kết hợp hiểu biết nghiệp vụ và phân tích độ nhạy.

### 9.2. Tương quan và phụ thuộc

Các đầu vào có thể phụ thuộc nhau. Ví dụ, sự kiện nghiêm trọng hơn có thể kéo dài thời gian khôi phục và tăng chi phí hỗ trợ khách hàng. Một nhà cung cấp dùng chung có thể khiến nhiều hệ thống gián đoạn đồng thời. Nếu mô hình giả định mọi biến độc lập, kết quả có thể đánh giá thấp rủi ro tổng hợp.

Người phân tích cần xác định:

- Những biến nào có thể cùng tăng hoặc cùng giảm?
- Có phụ thuộc chung vào nhà cung cấp, vùng địa lý, danh tính hoặc hạ tầng không?
- Một sự kiện có thể gây nhiều loại tổn thất đồng thời không?
- Các khoản chi phí có trùng hoặc phụ thuộc nhau không?

Không nên tự đặt hệ số tương quan nếu không có căn cứ. Khi chưa đủ dữ liệu, có thể dùng kịch bản phụ thuộc, kiểm tra nhiều giả định hoặc trình bày giới hạn của mô hình.

### 9.3. Phân tích độ nhạy

Phân tích độ nhạy thay đổi từng tham số hoặc nhóm giả định để xem kết quả thay đổi ra sao. Ví dụ:

- Tần suất sự kiện tăng gấp đôi.
- Thời gian phục hồi dài hơn 50%.
- Chi phí mỗi giờ gián đoạn cao hơn trong giờ cao điểm.
- Tỷ lệ sự cố được phát hiện thấp hơn giả định.
- Kiểm soát mới chỉ bao phủ 80% tài sản trọng yếu.

Kết quả giúp xác định đầu vào nào ảnh hưởng nhiều nhất và nơi cần đầu tư thu thập dữ liệu tốt hơn. Nếu một giả định nhỏ làm kết quả thay đổi rất lớn, cần nêu rõ điều đó với người ra quyết định.

## 10. Ví dụ thực hành: xây bộ đầu vào cho rủi ro ransomware

Một tổ chức vận hành hệ thống CRM và cổng dịch vụ khách hàng. Mục tiêu là ước lượng tổn thất hằng năm do ransomware làm gián đoạn CRM và có thể ảnh hưởng dữ liệu khách hàng.

### 10.1. Xác định kịch bản và phạm vi

Kịch bản: kẻ tấn công chiếm được tài khoản có quyền cao, mã hóa dữ liệu hoặc làm gián đoạn CRM. Tổ chức phải cô lập hệ thống, điều tra, khôi phục dữ liệu và xử lý tồn đọng.

Phạm vi: CRM sản xuất, dữ liệu khách hàng, cổng dịch vụ phụ thuộc, nhân viên hỗ trợ và nhà cung cấp hạ tầng. Kỳ đánh giá: một năm.

### 10.2. Lập danh sách đầu vào

| Tham số | Dữ liệu cần có | Nguồn dự kiến | Chất lượng ban đầu |
| --- | --- | --- | --- |
| Số sự kiện gây tổn thất | Sự cố ransomware hoặc sự kiện mã hóa có hậu quả tương tự | SOC, ITSM, hồ sơ điều tra | Trung bình; số mẫu ít |
| Mức phơi nhiễm | Số tài khoản đặc quyền, máy chủ, thiết bị và điểm truy cập | IAM, CMDB, EDR | Cao nếu danh mục được cập nhật |
| Khả năng vượt kiểm soát | Kết quả kiểm thử, tỷ lệ chặn, kết quả đánh giá quyền | Pentest, IAM, SOC | Trung bình |
| Thời gian gián đoạn | Thời gian phát hiện, khống chế và phục hồi | ITSM, DR test, BIA | Trung bình |
| Chi phí phục hồi | Nhân lực, thuê chuyên gia, khôi phục và thay thế | Tài chính, hợp đồng, ITSM | Trung bình |
| Tổn thất hoạt động | Giao dịch tồn đọng, doanh thu và chi phí xử lý thủ công | CRM, ERP, tài chính | Trung bình |
| Chi phí hỗ trợ khách hàng | Số yêu cầu, thời gian xử lý và chi phí hỗ trợ | CRM, contact center | Trung bình |
| Hậu quả thứ cấp | Pháp lý, thông báo, bồi thường hoặc mất khách hàng | Pháp chế, hợp đồng, CRM | Thấp đến trung bình |
| Hiệu lực kiểm soát | MFA, phân đoạn, EDR, backup và kiểm thử khôi phục | IAM, cấu hình, báo cáo diễn tập | Phụ thuộc bằng chứng kiểm thử |

### 10.3. Chuẩn hóa và xác minh

Nhóm phân tích đối chiếu Incident ID giữa SOC và ITSM, loại bản ghi trùng, xác định sự cố đã gây tổn thất và sự kiện được chặn trước khi gây hậu quả. Chi phí được chuẩn hóa về cùng loại tiền và kỳ giá. Thời gian gián đoạn được tính từ thời điểm dịch vụ không đáp ứng tiêu chí đến khi phục hồi mức dịch vụ đã định.

Nếu tổ chức chỉ có hai sự cố tương tự trong lịch sử, không nên xem tần suất quan sát là ước lượng chắc chắn. Có thể kết hợp dữ liệu ngành, mức phơi nhiễm hiện tại và ý kiến chuyên gia để xây khoảng tần suất, sau đó kiểm tra độ nhạy.

### 10.4. Minh họa tính tổn thất kỳ vọng

Giả sử sau khi rà soát, nhóm phân tích dùng tham số minh họa:

- Tần suất sự kiện gây tổn thất kỳ vọng: 0,2 sự kiện/năm.
- Mức tổn thất trung bình: 500 triệu đồng/sự kiện.

Tổn thất kỳ vọng hằng năm:

\[
0{,}2 \times 500 = 100 \text{ triệu đồng/năm}
\]

Giá trị này là kỳ vọng theo mô hình đơn giản. Để ra quyết định, nhóm cần trình bày thêm khoảng tổn thất, khả năng có năm không xảy ra sự kiện, khả năng có nhiều sự kiện, hậu quả nghiêm trọng và độ tin cậy của tham số. Không nên coi 100 triệu đồng là ngân sách chắc chắn cần chi hoặc giới hạn tối đa của tổn thất.

### 10.5. So sánh phương án kiểm soát

Giả sử tổ chức cân nhắc đầu tư MFA cho tài khoản đặc quyền, phân đoạn mạng và bản sao lưu bất biến. Để đánh giá lợi ích, cần ước lượng kiểm soát tác động đến tham số nào:

- MFA và quản lý quyền có thể làm giảm khả năng chiếm đoạt tài khoản.
- Phân đoạn có thể giới hạn phạm vi lan truyền.
- Bản sao lưu bất biến và kiểm thử khôi phục có thể giảm thời gian và chi phí phục hồi.
- Giám sát tập trung có thể rút ngắn thời gian phát hiện và khống chế.

Không nên giả định các kiểm soát làm rủi ro bằng không. Cần dữ liệu kiểm thử, phạm vi bao phủ, khả năng bị vô hiệu hóa và phụ thuộc chung để ước lượng rủi ro còn lại.

## 11. Đánh giá đầu vào cho mô phỏng và phân tích kịch bản

Khi dùng mô phỏng Monte Carlo hoặc mô hình phân bố, mỗi đầu vào cần có:

- Tên biến, định nghĩa và đơn vị.
- Loại biến: số đếm, tỷ lệ, thời gian, chi phí hoặc trạng thái.
- Phân bố hoặc khoảng giá trị.
- Tham số của phân bố và nguồn ước lượng.
- Kỳ thời gian và phạm vi áp dụng.
- Giả định về tương quan hoặc phụ thuộc.
- Mức tin cậy và giới hạn.
- Ngày cập nhật, chủ sở hữu và phiên bản.

Ví dụ bảng tham số:

| Biến | Định nghĩa | Đơn vị | Cách biểu diễn |
| --- | --- | --- | --- |
| Frequency | Số sự kiện gây tổn thất trong kỳ | Sự kiện/năm | Phân bố số đếm phù hợp |
| ResponseCost | Chi phí điều tra và ứng phó mỗi sự kiện | Đồng/sự kiện | Phân bố chi phí hoặc khoảng |
| Downtime | Thời gian dịch vụ bị gián đoạn | Giờ/sự kiện | Phân bố thời gian |
| RevenueRate | Giá trị hoạt động hoặc doanh thu chịu ảnh hưởng theo giờ | Đồng/giờ | Dữ liệu theo khung thời gian |
| RecoveryCost | Chi phí phục hồi và thay thế | Đồng/sự kiện | Phân bố hoặc khoảng |
| SecondaryLoss | Tổn thất thứ cấp được mô hình hóa | Đồng/sự kiện | Kịch bản hoặc phân bố riêng |

### 11.1. Kiểm tra đơn vị và công thức

Đơn vị phải nhất quán. Nếu tần suất là sự kiện/năm và mức tổn thất là đồng/sự kiện, tích của chúng có đơn vị đồng/năm. Nếu dùng xác suất có ít nhất một sự kiện/năm thay cho số sự kiện kỳ vọng, cần công thức phù hợp với mô hình xác suất đó.

Trước khi chạy mô hình, nên kiểm tra bằng các giá trị đơn giản để xác nhận công thức, phạm vi và đơn vị. Ví dụ, nếu thời gian gián đoạn bằng 0 thì thành phần doanh thu mất do gián đoạn cần bằng 0 theo công thức tương ứng; nếu tần suất bằng 0 thì tổn thất kỳ vọng từ kịch bản đó bằng 0 trong mô hình đang xét.

### 11.2. Kiểm tra hợp lý đầu vào

Các kiểm tra cơ bản:

- Tần suất không âm và dùng đúng kỳ thời gian.
- Xác suất nằm trong khoảng 0 đến 1.
- Chi phí và thời gian có đơn vị xác định.
- Phân bố không sinh ra giá trị bất khả thi nếu biến bị giới hạn.
- Tổng thành phần không cộng trùng.
- Phạm vi dữ liệu phù hợp với phạm vi kịch bản.
- Các tham số có nguồn hoặc lý do ước lượng.
- Kết quả không mâu thuẫn với dữ liệu quan sát mà chưa có giải thích.

Nếu mô hình tạo ra kết quả rất khác dữ liệu lịch sử, cần kiểm tra xem đó là do kịch bản mới, thay đổi mức phơi nhiễm, dữ liệu thiếu hay lỗi mô hình.

## 12. Quản trị dữ liệu đầu vào và bằng chứng

Dữ liệu định lượng có thể chứa thông tin nhạy cảm như chi phí sự cố, thông tin khách hàng, lỗ hổng và chi tiết cấu hình. Tổ chức cần quản trị dữ liệu theo phân loại và mục đích sử dụng.

### 12.1. Hồ sơ đầu vào nên có gì?

Một data input register có thể gồm:

| Trường | Nội dung |
| --- | --- |
| Input ID | Mã tham chiếu duy nhất |
| Tên và định nghĩa | Mô tả chính xác biến hoặc tập dữ liệu |
| Risk/scenario ID | Kịch bản sử dụng đầu vào |
| Giá trị/phân bố | Tham số, khoảng hoặc phân bố được dùng |
| Đơn vị và kỳ | Đồng, giờ, sự kiện/năm, tỷ lệ và kỳ quan sát |
| Nguồn | Hệ thống, báo cáo, hợp đồng hoặc chuyên gia |
| Phương pháp xử lý | Lọc, chuẩn hóa, gộp, quy đổi và ước lượng |
| Phạm vi | Tài sản, đơn vị, khu vực và khoảng thời gian |
| Chất lượng/tin cậy | Đánh giá theo tiêu chí được quy định |
| Giả định/giới hạn | Điều kiện và điểm chưa chắc chắn |
| Chủ sở hữu | Người chịu trách nhiệm xác nhận dữ liệu |
| Ngày cập nhật/phiên bản | Theo dõi tính mới và thay đổi |
| Bằng chứng | Liên kết đến nguồn và hồ sơ xử lý |

### 12.2. Bảo vệ và quyền sử dụng dữ liệu

- Chỉ thu thập dữ liệu cần thiết cho mục đích phân tích đã xác định.
- Giới hạn quyền truy cập theo vai trò và nhu cầu công việc.
- Che hoặc giả danh hóa thông tin cá nhân khi không cần định danh.
- Bảo vệ dữ liệu chi phí, sự cố và lỗ hổng theo mức phân loại.
- Tuân thủ điều khoản và quyền sử dụng đối với dữ liệu bên ngoài.
- Lưu trữ và hủy dữ liệu theo lịch và nghĩa vụ áp dụng.
- Ghi nhận người truy cập, thay đổi hoặc xuất dữ liệu khi phù hợp.

### 12.3. Quản lý phiên bản mô hình và dữ liệu

Khi dữ liệu hoặc giả định thay đổi, kết quả định lượng có thể thay đổi. Cần lưu phiên bản:

- Bộ dữ liệu đầu vào và ngày trích xuất.
- Quy tắc làm sạch và chuẩn hóa.
- Tham số và phân bố sử dụng.
- Phiên bản mô hình, công thức và mã tính toán nếu có.
- Giả định, người rà soát và người phê duyệt.
- Kết quả trước/sau khi thay đổi và lý do.

Lưu lịch sử giúp người đánh giá tái tạo kết quả và giải thích vì sao ước lượng giữa hai kỳ khác nhau. Không nên chỉ giữ bảng kết quả cuối cùng mà bỏ dữ liệu nguồn và phương pháp biến đổi.

## 13. Vai trò và trách nhiệm đối với dữ liệu đầu vào

| Vai trò | Trách nhiệm |
| --- | --- |
| Chủ sở hữu rủi ro | Xác nhận kịch bản, phạm vi và việc sử dụng kết quả cho quyết định |
| Chuyên gia phân tích rủi ro | Xác định tham số, phương pháp, xử lý dữ liệu và giải thích giới hạn |
| Chủ sở hữu dữ liệu nguồn | Xác nhận định nghĩa, phạm vi, chất lượng và quyền sử dụng |
| Nhóm vận hành/SOC/ITSM | Cung cấp dữ liệu sự kiện, tài sản, thời gian và kiểm soát |
| Tài chính | Xác nhận dữ liệu chi phí, doanh thu và phương pháp quy đổi |
| BIA/BCP và chủ sở hữu dịch vụ | Cung cấp dữ liệu về mức quan trọng, gián đoạn và phục hồi |
| Pháp chế/tuân thủ/quyền riêng tư | Tư vấn nghĩa vụ và giới hạn sử dụng dữ liệu |
| CISO/chức năng GRC | Thiết lập phương pháp, tiêu chuẩn và giám sát chất lượng |
| Người phê duyệt | Xem xét giả định, độ tin cậy, kết quả và mức rủi ro còn lại |
| Kiểm toán/chức năng bảo đảm độc lập | Đánh giá khả năng truy xuất và kiểm soát dữ liệu/mô hình theo phạm vi |

Người phân tích không nên tự xác nhận dữ liệu nguồn mà mình không có thẩm quyền. Chủ sở hữu dữ liệu cần xác nhận ý nghĩa và phạm vi; chuyên gia mô hình chịu trách nhiệm giải thích cách dữ liệu được chuyển thành tham số.

## 14. Những sai lầm thường gặp khi chọn dữ liệu đầu vào

- **Thu thập dữ liệu trước khi xác định câu hỏi.** Dữ liệu nhiều nhưng không phục vụ quyết định hoặc không liên quan đến kịch bản.
- **Đếm cảnh báo như sự cố.** Tần suất bị phóng đại do không phân biệt nỗ lực, cảnh báo, sự kiện và sự cố gây tổn thất.
- **Bỏ qua mức phơi nhiễm.** Số sự kiện tuyệt đối không được đặt trong bối cảnh số tài khoản, thiết bị, giao dịch hoặc giờ vận hành.
- **Coi không có dữ liệu là không có rủi ro.** Sự kiện có thể không được phát hiện, báo cáo hoặc hạch toán.
- **Dùng dữ liệu ngoài mà không hiệu chỉnh.** Khác biệt ngành, quy mô, công nghệ và kiểm soát làm dữ liệu không đại diện.
- **Dùng trung bình để mô tả mọi tổn thất.** Phân bố lệch phải có thể chứa sự kiện hiếm nhưng rất lớn.
- **Cộng trùng chi phí.** Một khoản doanh thu mất hoặc chi phí xử lý xuất hiện ở nhiều trường.
- **Trộn số liệu và giả định.** Người đọc không biết giá trị nào đã quan sát, giá trị nào do chuyên gia ước lượng.
- **Chọn phân bố theo tiện ích phần mềm.** Mô hình không phản ánh dữ liệu hoặc giả định thực tế.
- **Bỏ qua tương quan.** Nhiều hệ thống có thể cùng phụ thuộc một nhà cung cấp hoặc thành phần chung.
- **Không ghi đơn vị và kỳ thời gian.** Tham số không thể so sánh hoặc công thức sai đơn vị.
- **Loại bỏ ngoại lệ không có lý do.** Dữ liệu tổn thất lớn có thể chính là phần quan trọng của rủi ro đuôi.
- **Dùng kiểm soát trên giấy để giảm tham số.** Cần bằng chứng về độ bao phủ và hiệu lực thực tế.
- **Không quản lý phiên bản.** Không thể tái tạo hoặc giải thích kết quả đã báo cáo.

## 15. Tự kiểm tra bộ dữ liệu đầu vào

Trước khi dùng dữ liệu trong một phân tích rủi ro định lượng, hãy tự hỏi:

1. Câu hỏi ra quyết định và kịch bản rủi ro đã được xác định rõ chưa?
2. Đơn vị phân tích và kỳ thời gian có thống nhất không?
3. Dữ liệu tần suất có phân biệt cảnh báo, nỗ lực, sự kiện và sự cố gây tổn thất không?
4. Mức phơi nhiễm và mẫu số có phù hợp với tử số không?
5. Dữ liệu mức độ tổn thất có bao gồm các khoản trực tiếp và thứ cấp cần thiết không?
6. Chi phí có bị cộng trùng hoặc bỏ sót không?
7. Hiệu lực kiểm soát có bằng chứng và phạm vi bao phủ không?
8. Dữ liệu có được chuẩn hóa đơn vị, tiền tệ, thời gian và định nghĩa không?
9. Giá trị thiếu, ngoại lệ và sai lệch báo cáo có được xử lý minh bạch không?
10. Nguồn bên ngoài có tương đồng và được hiệu chỉnh phù hợp không?
11. Ý kiến chuyên gia có khoảng ước lượng, căn cứ và mức tin cậy không?
12. Phân bố, tương quan và độ không chắc chắn có được xem xét không?
13. Mỗi tham số có chủ sở hữu, nguồn, phiên bản và bằng chứng truy xuất không?
14. Kết quả có được kiểm tra độ nhạy và đối chiếu với dữ liệu quan sát không?

Nếu chưa thể trả lời rõ, cần ghi nhận giới hạn và bổ sung dữ liệu hoặc phương pháp trước khi dùng kết quả cho quyết định quan trọng.

## Kết luận

Dữ liệu đầu vào định lượng là nền tảng để ước lượng tần suất và mức độ tổn thất của một kịch bản rủi ro. Các nhóm đầu vào thường gồm dữ liệu sự kiện, mức phơi nhiễm, khả năng dẫn đến tổn thất, mức độ tổn thất, hiệu lực kiểm soát, thời gian phục hồi, bối cảnh kinh doanh, dữ liệu bên ngoài và ý kiến chuyên gia.

Để kết quả đáng tin, tổ chức cần bắt đầu từ câu hỏi và kịch bản cụ thể, chuẩn hóa định nghĩa và đơn vị, xử lý bản ghi trùng và dữ liệu thiếu, đánh giá chất lượng, biểu diễn độ không chắc chắn và kiểm tra giả định. Mỗi tham số cần có nguồn, chủ sở hữu, kỳ thời gian, phương pháp xử lý và bằng chứng. Khi dữ liệu được quản trị tốt và liên kết với tài sản, khẩu vị rủi ro, kiểm soát và rủi ro còn lại, phân tích định lượng có thể hỗ trợ quyết định đầu tư và ứng phó một cách minh bạch, có thể giải trình và kiểm toán.
