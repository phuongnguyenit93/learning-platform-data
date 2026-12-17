# So sánh số tiền hiển thị trong giỏ với số tiền cuối cùng lúc chốt đơn

> **Trọng tâm:** Đối chiếu tiền trong giỏ với tiền lúc chốt theo đúng dòng mua, ngữ cảnh và mức chắc chắn, không chỉ trừ hai tổng. **Nguyên tắc cốt lõi:** Chỉ nhận và yêu cầu thu theo bộ tiền hợp lệ mà khách đã xác nhận; sau nhận đơn phải bảo toàn phân bổ lịch sử để xử lý gửi lại và hoàn từng phần.

## Mục tiêu học tập

- Phân biệt tiền tạm tính, báo giá đủ dữ kiện, đề nghị chờ xác nhận và nghĩa vụ của đơn đã nhận.
- Lập bảng chênh theo biến thể, chào bán, lượng, ưu đãi, thuế, phí và nguồn thanh toán để giải thích một tổng thay đổi hoặc không đổi.
- Thiết kế điều kiện làm mới và xác nhận lại khi quyền mua hoặc bộ tiền đổi, kể cả phản hồi cũ đến sau.
- Kiểm chứng tranh chiếc cuối và yêu cầu gửi lại không tạo thêm đơn, giữ tồn, lượt mã hoặc khoản thu.
- Tính khoản hoàn của một phần đơn từ thực trả phân bổ lịch sử và đối chiếu tổng hoàn cộng phần giữ với tiền đã thu.

## 1. Hai màn hình giống nhau về tiền chưa chắc nói cùng một điều

Khách nhìn thấy 900.000đ trong giỏ, nhập địa chỉ rồi gặp 910.000đ ở bước xác nhận. Chênh 10.000đ có thể là phí giao ròng vừa được xác định, không phải lỗi tính tiền. Ngược lại, giỏ và bước chốt cùng hiện 910.000đ vẫn có thể sai nếu ưu đãi bị phân bổ nhầm sang dòng hàng khác, nhà bán bị đổi hoặc khoản tiền ấy không phải tổng khách thực sự được yêu cầu trả.

Mục tiêu của việc đối chiếu không phải buộc hai màn hình luôn hiện cùng một con số. Mục tiêu là giải thích được **hai con số đang đại diện cho phạm vi nào, dùng dữ kiện nào, khác nhau ở đâu và khách đã chấp nhận bộ tiền nào**. Từ đó, người phân tích đặt điều kiện để hệ thống chỉ nhận đơn và yêu cầu thanh toán theo kết quả hợp lệ, không âm thầm biến một ước tính thành cam kết.

Trong bài này, “chốt đơn” được hiểu là hành động khách xác nhận một đề nghị mua cụ thể và hệ thống kiểm tra để chấp nhận hoặc từ chối đề nghị đó. Một số cửa hàng tạo đơn chờ thanh toán trước khi tiền được thu; cửa hàng khác chỉ nhận đơn sau điều kiện thanh toán nhất định. Đặc tả thực tế phải chỉ rõ mô hình đã chọn. Không dùng chữ “cuối cùng” để mặc định rằng đã thu tiền, đã giữ đủ hàng hoặc không thể có nghiệp vụ điều chỉnh về sau.

Đầu ra phân tích cần có:

- Hợp đồng ý nghĩa cho số tiền ở từng bước: tạm tính, ước tính đủ thành phần, đề nghị chờ xác nhận hay tiền của đơn đã nhận.
- Bảng đối chiếu theo dòng và thành phần tiền, không chỉ phép trừ hai tổng.
- Quy tắc làm mới và xin xác nhận khi giá, quyền ưu đãi, địa chỉ, phí hoặc lượng thay đổi.
- Tiêu chí chứng minh yêu cầu gửi lại, tranh chiếc cuối và kết quả đến muộn không làm sai tiền đã chấp nhận.
- Căn cứ để xử lý một phần đơn bằng phân bổ lịch sử, thay vì lấy giỏ hiện tại tính lại.

Đây là bài phân tích nghiệp vụ thương mại điện tử. Các tỷ lệ, chương trình và quy tắc hoàn trong ví dụ là giả định học tập được nêu tại từng ca, không phải chính sách mặc định của một nền tảng hoặc kết luận về pháp luật thuế, bảo vệ người tiêu dùng.

## 2. Chốt phạm vi trước khi so sánh

### 2.1. Phân biệt bốn loại kết quả tiền

Một nhãn “Tổng cộng” dùng chung cho mọi giai đoạn làm mất thông tin quan trọng. Có thể mô hình hóa bốn loại kết quả sau:

| Kết quả | Dữ kiện đã có | Điều được phép khẳng định | Điều chưa được hứa |
|---|---|---|---|
| Tạm tính giỏ | Lựa chọn hàng và lượng hiện có; có thể còn thiếu địa chỉ hoặc quyền khách | Tiền của phần đã biết, cùng khoản còn chưa xác định | Tổng đầy đủ hoặc quyền chắc chắn dùng mã |
| Báo giá đủ dữ kiện | Có ngữ cảnh cần thiết để tính hàng, ưu đãi, thuế, phí theo chính sách | Tổng tính cho đúng phiên bản và điều kiện được nêu | Giữ giá, giữ tồn hoặc giữ lượt mã nếu chưa có quyền tương ứng |
| Đề nghị chờ xác nhận | Khách thấy đầy đủ bộ tiền và lựa chọn mua cụ thể | Bộ tiền mà thao tác xác nhận sẽ đề nghị hệ thống chấp nhận | Thành công giao dịch khi kiểm tra có thẩm quyền chưa xong |
| Tiền của đơn đã nhận | Hệ thống đã chấp nhận đúng phạm vi và lưu căn cứ | Tổng nghĩa vụ cùng phân bổ của giao dịch đã nhận | Đã thu tiền hoặc đã hoàn nếu chưa có bằng chứng kết quả |

Không cần bắt buộc giao diện có bốn trang riêng. Một trang có thể chuyển qua nhiều trạng thái, nhưng nhãn và hành động phải phản ánh đúng trạng thái hiện tại.

### 2.2. Cùng đối tượng mua mới so được đơn giá

Dòng hàng phải xác định đủ sản phẩm/biến thể, chào bán hoặc nhà bán, đơn vị bán, số lượng và điều kiện có ảnh hưởng đến giá. “Áo đen cỡ M, một chiếc của S1” khác “áo đen cỡ M, một lốc hai chiếc của S2”. Cùng ảnh sản phẩm hoặc tên hiển thị không chứng minh hai dòng tương đương.

Các thành phần còn có thể khác phạm vi:

- Một giỏ có nhiều dòng nhưng khách chỉ chọn một phần để thanh toán.
- Tổng tạm tính bao gồm hàng chưa mua được; tổng được phép chốt chỉ bao gồm phần khách đã chọn lại và xác nhận.
- Mỗi nhóm giao có phí riêng; tổng một nhóm không phải tổng cả giỏ.
- Một khoản giá đã gồm thuế không được so trực tiếp với giá chưa gồm thuế như thể chỉ có chênh lệch đơn giá.
- Số còn trả bằng thẻ sau khi dùng số dư không phải toàn bộ nghĩa vụ của đơn.
- Hai đồng tiền khác nhau không được đem trừ trực tiếp, dù ký hiệu hiển thị có vẻ quen thuộc.

Nếu phạm vi thay đổi, bảng so sánh phải nói rõ đây là thay đổi lựa chọn mua, không chỉ là “giá cập nhật”.

### 2.3. Đặt tên khoản chưa biết, không thay bằng số không

Giỏ chưa có địa chỉ có thể biết 900.000đ tiền hàng sau ưu đãi nhưng chưa biết phí giao. Cách diễn đạt phù hợp là “Tiền hàng tạm tính 900.000đ; phí giao sẽ được xác định sau khi chọn nơi nhận”. Hiển thị “Phí giao 0đ” rồi cộng 30.000đ ở bước sau sẽ khiến khách hiểu rằng cửa hàng thu thêm một khoản đã được thông báo miễn phí.

Tương tự, “chưa xác minh thành viên” khác “không phải thành viên”, “chưa tính được thuế” khác “thuế bằng không”, và “đang kiểm tra mã” khác “đã được giảm”. Trạng thái thiếu dữ kiện phải đi cùng hành động cần thiết, không được tự chuyển thành phương án có tổng thấp nhất để hiển thị.

## 3. Hợp đồng dữ liệu của một lần hiển thị tiền

### 3.1. Chụp cùng một bộ dữ kiện

Một lần tính tiền cần gắn với một phiên bản ngữ cảnh đủ để diễn giải hoặc tái hiện quyết định. Không nhất thiết công bố toàn bộ dữ liệu nội bộ cho khách, nhưng nhóm phát triển và kiểm thử phải biết những dữ kiện nào làm một kết quả hết hiệu lực.

| Nhóm dữ liệu | Nội dung cần xác định | Vì sao cần khi đối chiếu |
|---|---|---|
| Phạm vi mua | Mã giỏ, phiên bản, tập dòng được chọn, biến thể/chào bán, lượng, đơn vị | Phát hiện đổi lượng hoặc đổi nhà bán dù tên hàng không đổi |
| Quyền khách | Tài khoản hoặc nhóm đã xác minh, kênh, quyền áp chương trình | Phân biệt ước tính với giá khách thực sự được dùng |
| Giá và chương trình | Nguồn giá, phiên bản, mốc xét, mã ưu đãi, thứ tự áp dụng, căn cứ ngưỡng | Giải thích tại sao tổng đổi khi qua thời hạn hoặc ngưỡng |
| Đáp ứng | Nơi nhận đủ mức cần thiết, phương án giao, các nhóm giao | Giải thích phí, khả năng giao và quyền ưu đãi giao hàng |
| Cơ sở tiền | Đồng tiền, giá gồm/chưa gồm thuế, quy tắc làm tròn | Tránh so những con số khác ý nghĩa |
| Kết quả | Các lớp tiền ở từng dòng và toàn giỏ; khoản chưa xác định | Chỉ ra khoản chênh thực sự phát sinh ở đâu |
| Hiệu lực | Thời điểm tính, hạn đề nghị, quyền giữ giá/tồn/lượt mã nếu có | Không biến dữ liệu cũ thành quyền tiếp tục mua |
| Xác nhận | Bộ tiền đã hiển thị, phiên bản khách xác nhận, kết quả nhận đơn | Chứng minh số tiền yêu cầu thu thuộc đúng lựa chọn đã chấp nhận |

Địa chỉ chỉ cần lưu ở mức phục vụ đúng quyết định và chính sách lưu trữ. Bằng chứng so sánh không phải lý do sao chép tràn lan địa chỉ đầy đủ hoặc thông tin thẻ vào nhật ký.

### 3.2. Không ghép kết quả của nhiều phiên bản

Giả sử khách tăng A từ một lên hai chiếc và đổi địa chỉ từ Z1 sang Z2. Phản hồi giá mới về trước, phản hồi phí cũ về sau. Nếu giao diện lấy tiền hàng của lượng hai và phí Z1, con số tổng có thể hợp lệ về phép cộng nhưng không hợp lệ cho bất kỳ đề nghị mua nào khách đang xem.

Một kết quả được hiển thị như bộ tiền đầy đủ phải thuộc cùng phiên bản hoặc một bộ phiên bản tương thích đã được kiểm chứng. Phản hồi cũ không được ghi đè ngữ cảnh mới. Nếu thành phần còn đang tính, cần giữ trạng thái đang cập nhật và chặn việc xác nhận một tổng bị pha trộn, thay vì lấy khoản cũ làm như đã được xác nhận lại.

### 3.3. Tách hạn báo giá khỏi các quyền khác

Báo giá còn hạn không tự đồng nghĩa còn tồn. Giữ tồn còn hạn không tự đồng nghĩa mã ưu đãi còn lượt. Đã tạo đơn chờ trả không tự đồng nghĩa tiền đã thu. Đặc tả phải cho biết các quyền nào đã được bảo đảm và tại mốc nào.

Trong bảng đối chiếu có thể có kết luận “giá không thay đổi nhưng đề nghị không còn thực hiện được”. Ví dụ chiếc cuối vừa được người khác nhận trước. Hệ thống phải xử lý quyền mua và cho khách lựa chọn mới; không nên hiển thị tổng cũ kèm một nút xác nhận vẫn có thể thu tiền mà không đủ cam kết hàng.

## 4. Xây bảng chênh lệch theo từng lớp tiền

### 4.1. Công thức cho một cơ sở tiền đã chọn

Với ví dụ giá chưa gồm thuế, không có khoản tiền được tính hai lần, một mô hình minh họa là:

```text
Tiền hàng nền = tổng tiền của lượng được chọn theo giá áp dụng
Tiền hàng sau giảm = tiền hàng nền - giảm dòng - giảm giỏ phân bổ
Tổng nghĩa vụ = tiền hàng sau giảm + thuế cần cộng + phí - giảm phí
Còn phải thanh toán = tổng nghĩa vụ - khoản thanh toán đã được ghi nhận hợp lệ
```

Với giá đã gồm thuế, thành phần thuế được tách để giải thích có thể nằm sẵn trong tiền hàng. Không cộng khoản ấy lần hai. Việc dùng số dư, thẻ quà tặng hay một nguồn thanh toán khác không tự làm tăng “tiền được giảm”. Phải định nghĩa rõ số dư đang ở trạng thái đề nghị sử dụng, giữ quyền, hay đã được ghi nhận thanh toán.

Công thức thực tế cần khớp chính sách thuế, phí và ưu đãi đã chọn. Không lấy mô hình minh họa làm một thứ tự áp dụng bắt buộc cho mọi thị trường.

### 4.2. Bảng đối chiếu tối thiểu

| Thành phần | Trong giỏ | Lúc chuẩn bị chốt | Chênh lệch và căn cứ |
|---|---|---|---|
| Lượng và chào bán từng dòng | Giá trị của phiên bản cũ | Giá trị của phiên bản mới | Có thật là cùng món, cùng người bán và cùng đơn vị không? |
| Tiền hàng nền | Đã biết hoặc tạm tính | Giá hợp lệ theo ngữ cảnh chốt | Đổi giá, đổi lượng hay đổi quyền nhóm? |
| Giảm dòng | Kết quả riêng từng dòng | Kết quả được xác minh | Điều kiện lượng, thời gian hoặc kết hợp có đổi không? |
| Giảm giỏ | Đề nghị hoặc được xác nhận | Giá trị và phân bổ đủ căn cứ | Mã có đạt ngưỡng và còn quyền áp dụng không? |
| Thuế | Đã gồm, cần cộng, hoặc chưa xác định | Cơ sở đầy đủ | Đổi thị trường hay trước đó thiếu thông tin? |
| Phí và giảm phí | Khoản biết/chưa biết theo nhóm giao | Phí theo phương án khách chọn | Có thêm nhóm giao, đổi dịch vụ hoặc mất miễn phí? |
| Tổng nghĩa vụ | Tạm tính hay đủ thành phần | Tổng của đề nghị đang xác nhận | Chênh được giải thích từ thành phần nào? |
| Nguồn thanh toán | Đề nghị sử dụng | Nguồn được chấp nhận và phần còn phải trả | Không nhầm thay nguồn với đổi giá |

Tổng chênh phải bằng tổng chênh của các thành phần theo đúng dấu. Nếu không khớp, chưa thể nói “do giá thay đổi” rồi cho qua.

### 4.3. Tổng bằng nhau vẫn phải kiểm phân bổ

Đơn có A thực trả 540.000đ, B thực trả 360.000đ và phí ròng 10.000đ thì tổng là 910.000đ. Một kết quả khác ghi A 530.000đ, B 370.000đ và phí ròng vẫn 10.000đ cũng cho tổng 910.000đ. Nếu chính sách phải phân bổ mã theo tỷ lệ 60/40, kết quả thứ hai sai dù tổng đúng.

Sai phân bổ sẽ lộ khi khách trả một trong hai A: căn cứ đúng là 270.000đ cho một chiếc, còn căn cứ sai cho ra 265.000đ. Vì vậy, đối chiếu bao gồm mã dòng, lượng, từng lớp tiền và phân bổ, không chỉ tổng hiển thị lớn nhất.

## 5. Phân loại nguyên nhân trước khi quyết định có cho chốt hay không

### 5.1. Chênh lệch có giải thích không tự đồng nghĩa được phép thu

Có thể chia các tình huống thành bốn nhóm:

1. **Hoàn thiện dữ kiện đã báo trước:** phí giao được xác định sau khi khách nhập nơi nhận. Cần hiển thị bộ tiền đầy đủ để khách xác nhận, không gọi đây là giá đã được giữ từ lúc xem giỏ.
2. **Đầu vào mua thay đổi:** tăng lượng, đổi biến thể, đổi nhà bán, bỏ dòng hoặc đổi phương án giao. Phải tính lại phần phụ thuộc và trình bày hậu quả lên ưu đãi/phí.
3. **Điều kiện bên bán thay đổi:** bảng giá mới, chương trình hết hạn, lượt mã không còn hoặc lệnh ngừng nhận đơn. Phải xét quyền đã cam kết; chưa được tự ghi đè giá của đơn đã nhận.
4. **Kết quả không nhất quán:** sai công thức, đọc dữ liệu cũ, thiếu thành phần, sai phân bổ hoặc lỗi dịch vụ. Không dùng việc xin khách chấp thuận để hợp thức hóa phép tính sai.

Một khoản tăng nhỏ vẫn cần được xử lý theo hợp đồng xác nhận của cửa hàng. Không tự đặt quy tắc “dưới 1% thì thu luôn”. Một khoản giảm cũng có thể đi kèm đổi người bán hoặc mất quyền khác, nên không mặc định mọi thay đổi có tổng thấp hơn đều được áp mà không xét phạm vi xác nhận.

### 5.2. Khóa quy tắc thay vì chọn lý do tiện nhất

Nếu khách vừa mất quyền thành viên vừa qua mốc giá mới, cả hai yếu tố phải được xét trong cùng ngữ cảnh mới. Giao diện có thể tóm tắt lý do chính, nhưng bảng tiền phải phản ánh đủ kết quả. Không cộng riêng hai “khoản tăng” đã bao gồm nhau để giải thích chênh lệch bị tính hai lần.

Nếu chưa xác định được quyền thành viên do lỗi kiểm tra, không được kết luận khách chắc chắn không đủ điều kiện rồi áp giá thường như một quyết định cuối cùng, trừ khi chính sách đã quy định rõ phương án tạm thời và khách được lựa chọn theo đúng quy trình đó.

### 5.3. Quyết định theo trạng thái cam kết

| Trạng thái hiện tại | Khi phát hiện tiền khác | Cách xử lý cần đặc tả |
|---|---|---|
| Chỉ xem giỏ, chưa xác nhận | Có ngữ cảnh mới đầy đủ | Làm mới và giải thích; giữ các lựa chọn chưa thay đổi của khách |
| Đang xác nhận đề nghị cũ | Kiểm tra cuối cho bộ tiền mới | Không nhận/thu theo số mới thay cho số khách vừa xác nhận; trả kết quả cần xác nhận lại |
| Đơn đã nhận theo căn cứ cũ | Giá hiện hành thay đổi | Giữ căn cứ lịch sử; điều chỉnh sau mua là nghiệp vụ riêng |
| Tiền đến sau khi đề nghị/đơn đã kết thúc | Không còn quyền thực hiện | Ghi tiền thực nhận, đối soát và xử lý nghĩa vụ; không tự khôi phục hàng hay giá |
| Khoản hoàn đang xử lý | Giỏ hiện tại có tổng mới | Không dùng giỏ hiện tại để lập khoản hoàn thứ hai cho cùng nghĩa vụ |

## 6. Sản phẩm mẫu: từ giỏ 900.000đ tới đơn 910.000đ

### 6.1. Dữ kiện cố định

Cửa hàng bán hai chào bán của nhà bán S1, đồng tiền VND, đơn vị bán là chiếc:

| Dòng | Lượng | Đơn giá | Tiền hàng |
|---|---:|---:|---:|
| A — Áo đen cỡ M của S1 | 2 | 300.000đ | 600.000đ |
| B — Túi vải của S1 | 1 | 400.000đ | 400.000đ |
| Tổng | | | 1.000.000đ |

Các chính sách giả định của ca:

- Không có giảm trực tiếp từng dòng. Mã V100 giảm 100.000đ khi tiền hàng đủ điều kiện của S1 từ 900.000đ; khách phải có quyền thành viên đã được xác minh. Cả A và B thuộc tập hưởng; khoản giảm phân bổ theo tiền hàng nền.
- Địa chỉ Z1 có phí giao 30.000đ cho nhóm S1. Ưu đãi giao giảm 20.000đ khi tiền hàng sau V100 từ 900.000đ. Không giảm vượt phí thực tế.
- Không có khoản thuế cần cộng thêm, phụ phí thanh toán hoặc nguồn thanh toán khác trong ca chính. Đây là giả định dữ liệu, không phải tuyên bố miễn thuế của hàng ngoài thực tế.
- Giỏ không tự giữ giá, giữ tồn hoặc giữ lượt V100. Hệ thống chỉ nhận toàn bộ tập dòng khách đang xác nhận khi kiểm tra có thẩm quyền thành công; nếu một dòng không đủ lượng thì đề nghị này bị từ chối, không âm thầm nhận phần còn lại.
- Báo giá chuẩn bị chốt có hạn được nêu cho khách nhưng không bảo đảm tồn/lượt mã nếu chưa được giữ. Tại điểm nhận đơn, hệ thống xác minh bộ tiền và các quyền liên quan cùng phạm vi. Đơn đã nhận bảo toàn giá và phân bổ đó.
- Khi trả hàng sau giao được chấp thuận, ví dụ bảo lưu ưu đãi phần giữ lại và hoàn tiền hàng theo thực trả phân bổ lịch sử. Phí giao ròng không hoàn trong ca trả tự nguyện này. Các quyền trả và chính sách áp dụng đã được coi là đầu vào của bài.

### 6.2. Giỏ khi còn thiếu dữ kiện

Ở phiên bản G10, khách chưa cung cấp địa chỉ; giao diện đang kiểm tra quyền thành viên. Có thể hiển thị hai mức khác vai trò:

- Tiền hàng theo giá hiện có: 1.000.000đ.
- Dự kiến sau V100 nếu đủ điều kiện: 900.000đ; cần xác minh quyền.
- Phí giao: chưa xác định; tổng đầy đủ chưa được chốt.

Không được vừa gọi 900.000đ là “Tổng thanh toán” không điều kiện, vừa giấu việc mã chưa được xác minh. Nếu thiết kế chỉ muốn có một tổng chính, có thể dùng tiền hàng chắc chắn hiện có và trình bày ưu đãi dự kiến riêng. Điều quan trọng là mức chắc chắn của nhãn khớp dữ liệu, không phải bắt buộc dùng một cách bố trí duy nhất.

### 6.3. Kết quả đủ dữ kiện ở G11

Khách xác minh thành viên thành công, V100 còn quyền áp dụng, chọn Z1 và phương án giao tiêu chuẩn. Lúc này:

```text
Tiền hàng A = 600.000
Tiền hàng B = 400.000
Cơ sở V100 = 1.000.000 >= 900.000: đạt
V100 phân bổ A = 100.000 × 600.000 / 1.000.000 = 60.000
V100 phân bổ B = 100.000 × 400.000 / 1.000.000 = 40.000
A sau giảm = 540.000
B sau giảm = 360.000
Tiền hàng sau giảm = 900.000
Ưu đãi giao: 900.000 >= 900.000: đạt
Phí giao ròng = 30.000 - 20.000 = 10.000
Tổng nghĩa vụ = 540.000 + 360.000 + 10.000 = 910.000
```

Bảng giải thích cho khách từ mức dự kiến 900.000đ đến mức đầy đủ 910.000đ:

| Thành phần | Mức dự kiến ở G10 | Đủ dữ kiện ở G11 | Giải thích |
|---|---:|---:|---|
| Tiền hàng sau V100 | 900.000đ nếu đủ quyền | 900.000đ, đã xác minh | Số không đổi, mức chắc chắn đổi |
| Phí giao | Chưa xác định | 30.000đ | Có Z1 và phương án giao |
| Giảm phí giao | Chưa xác định | 20.000đ | Cơ sở sau V100 đúng tại ngưỡng |
| Tổng đầy đủ | Chưa xác định | 910.000đ | Không gọi là tăng 10.000đ của một tổng đã cam kết |

Khách phải nhìn thấy 910.000đ cùng các dòng và phương án giao trước khi xác nhận. Khi hệ thống nhận đúng G11, lưu đơn D1 với phân bổ A 540.000đ, B 360.000đ, phí ròng 10.000đ. Một yêu cầu thu tiền cho D1, nếu đến bước được phép thu, phải tham chiếu đúng nghĩa vụ này.

### 6.4. Bỏ một A trước khi nhận đơn

Đây là nhánh độc lập từ G11 chưa được chấp nhận thành D1. Khách giảm A xuống một chiếc:

```text
Tiền hàng mới = 300.000 + 400.000 = 700.000
Cơ sở V100 = 700.000: không đạt 900.000
V100 = 0
Cơ sở ưu đãi giao = 700.000: không đạt 900.000
Phí giao ròng = 30.000
Tổng mới = 730.000
```

Không lấy 910.000đ trừ 270.000đ để ra 640.000đ như một phép hoàn. Trước cam kết, đây là giỏ mới cần xét lại mã và phí; không phải trả hàng của một giao dịch lịch sử. Giao diện phải nêu hai hậu quả: không còn V100 và không còn giảm phí giao. Chỉ nhận đơn nếu khách xác nhận bộ tiền 730.000đ của phiên bản mới.

### 6.5. Trả một A sau khi D1 đã thu và giao đủ

Nhánh này dùng D1 gốc 910.000đ, không dùng nhánh giỏ 730.000đ ở trên. D1 đã được thu đủ và giao đủ; khách được chấp thuận trả một A theo chính sách mẫu, chưa có khoản hoàn nào trước đó.

- Thực trả cho hai A: 540.000đ, nên thực trả cho lượng trả một A là 270.000đ.
- Một nghĩa vụ hoàn tiền hàng: 270.000đ, gắn với D1, dòng A và lượng một.
- B vẫn giữ 360.000đ; một A giữ lại có căn cứ 270.000đ; phí giao giữ lại 10.000đ.
- Sau khi hoàn thành công: thu ròng 640.000đ = 270.000đ + 360.000đ + 10.000đ.

Không đánh giá lại V100 theo tiền hàng còn giữ 700.000đ rồi truy thu 100.000đ và 20.000đ tiền giảm giao. Chính sách mẫu đã bảo lưu quyền lịch sử. Mới tạo yêu cầu hoàn thì chỉ ghi nghĩa vụ hoặc đang xử lý; chỉ ghi “đã hoàn 270.000đ” khi có bằng chứng thành công. Kết quả gửi lặp không tăng khoản hoàn hoặc lượng trả.

### 6.6. Sản phẩm bàn giao: hợp đồng đối chiếu và bằng chứng đầu-cuối

Bộ dưới đây sử dụng đúng dữ kiện mục 6.1. Nhánh chính đi từ G10 đến G11, nhận D1, thu/giao đủ rồi hoàn một A; nhánh bỏ hàng ở mục 6.4 là ca độc lập, không cộng vào D1. Mã yêu cầu R11 gắn với nội dung G11, địa chỉ Z1 và bộ tiền 910.000đ; RF1 là một nghĩa vụ hoàn riêng cho một A của D1.

| Quy tắc | Cho trước — Khi | Thì và bằng chứng cần quan sát |
|---|---|---|
| DC-01 — Đủ căn cứ hiển thị | G10 thiếu địa chỉ/quyền; khi nhận đủ xác minh và Z1 | Hiển thị G11: A 540.000đ, B 360.000đ, phí ròng 10.000đ, tổng 910.000đ. Lưu mức 900.000đ trước đó là dự kiến có điều kiện, không tạo bằng chứng khách đã đồng ý 910.000đ chỉ từ việc mở trang |
| DC-02 — Nhận đúng đề nghị | Khách xác nhận G11 bằng R11; khi kiểm tra có thẩm quyền thấy tiền, hàng và lượt mã đều hợp lệ | Nhận đúng một D1, lượng A hai/B một, phân bổ V100 60.000đ/40.000đ, một lần sử dụng quyền mã. Gắn bộ tiền đã hiển thị với quyết định nhận; không có đơn nếu chỉ cập nhật giao diện |
| DC-03 — Thu theo nghĩa vụ | D1 đã nhận; khi đến bước thu được phép và có kết quả thành công | Ghi nhận một khoản thu 910.000đ với tham chiếu của D1. Trước bằng chứng thành công chỉ hiển thị trạng thái tương ứng; không coi quyết định nhận đơn là đã thu |
| DC-04 — Gửi lại đúng ý định | D1 đã tồn tại nhưng phản hồi mất; khi nhận lại R11 cùng nội dung, hoặc R11 đổi địa chỉ | Cùng nội dung nối về D1, bộ tiền gốc và trạng thái hiện tại, không giữ/thu/dùng mã thêm. Đổi địa chỉ với R11 bị nhận diện xung đột, không sửa D1; lưu kết quả quyết định để kiểm thử phân biệt hai nhánh |
| DC-05 — Quyền hoàn một lượng | D1 đã thu/giao đủ; khi chấp thuận trả một A, chưa có hoàn trước | Tạo RF1 đúng dòng/lượng một, nghĩa vụ tiền hàng 270.000đ. Giá mới và giỏ còn lại không thay căn cứ; phí 10.000đ được giữ theo chính sách ca |
| DC-06 — Kết quả hoàn và bảo toàn | RF1 đang xử lý; khi nhận xác nhận hoàn thành công rồi nhận lại cùng kết quả | Một kết quả hoàn 270.000đ, thu ròng 640.000đ; 270.000đ hoàn + 270.000đ A còn giữ + 360.000đ B + 10.000đ phí = 910.000đ. Kết quả lặp không tăng lượng trả hoặc hoàn lũy kế |

**Bốn quyết định thiết kế và lý do:**

1. **Đặt mức chắc chắn cạnh số tiền:** G10 không có một tổng đầy đủ để so ngang G11. Cách này giải thích phần thông tin vừa hoàn thiện mà không biến mức dự kiến thành một giá đã hứa.
2. **Đối chiếu theo định danh và thành phần:** Một tổng 910.000đ không chứng minh phân bổ đúng. Lưu đúng dòng A/B và 60/40 giúp kiểm lại quyền hoàn 270.000đ cho một A, thay vì phát hiện sai khi đã trả tiền.
3. **Tách xác nhận, nhận đơn và thu tiền:** Khách có thể xác nhận dữ liệu vừa cũ hoặc cổng thanh toán chưa có kết quả. Mỗi mốc cần bằng chứng riêng để không nhận/thu một đề nghị khác hoặc báo đã trả sớm.
4. **Một ý định có định danh, lịch sử không bị giỏ mới viết lại:** R11 bảo vệ lần nhận/thu, RF1 bảo vệ lần hoàn. Hai mã phục vụ hai nghĩa vụ khác nhau, cùng nối về D1 và lượng gốc để không mất giới hạn tiền khi có sự kiện lặp.

### 6.7. Ngoại lệ: số tiền dự kiến đúng nhưng quyền mã chưa xác định

Ca độc lập, chưa có D1: khách vẫn chọn hai A và một B ở Z1 nhưng kiểm tra quyền/lượt V100 đang lỗi. Kết quả cũ 910.000đ không đủ làm căn cứ nhận R11 mới. Giao diện giữ lựa chọn của khách, nêu khoản ưu đãi đang kiểm tra và chưa cho xác nhận một tổng được gọi là chắc chắn; không âm thầm bỏ V100 rồi yêu cầu thu 1.010.000đ như thể khách đã đồng ý. Theo dữ kiện ca, nếu khách chủ động chọn mua không V100 thì tiền hàng 1.000.000đ vẫn đạt ngưỡng giảm phí giao 900.000đ, phí ròng 10.000đ, tổng mới 1.010.000đ. Phương án ấy phải được tính trong ngữ cảnh mới, hiển thị và xác nhận riêng trước kiểm tra nhận đơn, không phải đường rơi mặc định để vượt lỗi. Trong một nhánh khác, nếu tra cứu phát hiện D1 hợp lệ đã được nhận từ lần trước, phải nối đúng kết quả R11; không áp cách xử lý giỏ chưa nhận lên đơn lịch sử.

## 7. Những chênh lệch có thể làm khách mua nhầm

### 7.1. Đơn giá thấp hơn nhưng tổng cao hơn

Nhánh độc lập: trước nhận đơn, khách tự chọn đổi B của S1 sang một chào bán B tương đương của S2 giá 380.000đ. Hai A của S1 vẫn có tiền hàng 600.000đ. Theo chính sách nhánh này, V100 và ưu đãi giao chỉ áp khi S1 đạt các ngưỡng đã nêu; không gộp tiền S2. S1 có phí 30.000đ, S2 có phí 25.000đ, không có ưu đãi phí khác.

```text
Tiền hàng mới = 600.000 + 380.000 = 980.000
Cơ sở V100 của S1 = 600.000: không đạt
Tổng phí = 30.000 + 25.000 = 55.000
Tổng mới = 1.035.000
```

B rẻ hơn 20.000đ nhưng tổng mới cao hơn 125.000đ so với G11 là 910.000đ. Bảng chênh giải thích: tiền hàng nền giảm 20.000đ, mất V100 tăng 100.000đ, phí ròng tăng từ 10.000đ lên 55.000đ tức thêm 45.000đ; tổng chênh = -20.000 + 100.000 + 45.000 = 125.000đ.

Không được tự đổi nhà bán chỉ vì muốn tránh hết hàng hoặc làm giá hàng trông tốt hơn. Nếu đề xuất thay thế, phải giữ nó là đề xuất, trình bày tác động toàn đơn và đợi khách lựa chọn.

### 7.2. Giá thay tại mốc nhận đơn

Nhánh độc lập từ giỏ gốc chưa nhận: A đổi thành 320.000đ/chiếc trước điểm chấp nhận, không có quyền giữ giá cũ. B vẫn 400.000đ. Các quyền V100 và phí như G11 còn hợp lệ:

- Tiền hàng nền mới: 1.040.000đ.
- Sau V100: 940.000đ; phí ròng 10.000đ; tổng mới 950.000đ.
- Phân bổ V100 theo tỷ lệ có phần lẻ: A nhận 61.538đ, B nhận 38.462đ theo quy tắc phân bổ đã chọn, tổng đúng 100.000đ.
- Thực trả A 578.462đ, B 361.538đ; cộng phí 10.000đ được 950.000đ.

Nếu khách vừa xác nhận G11 910.000đ, hệ thống không được âm thầm nhận đơn 950.000đ. Cần kết quả “bộ tiền đã thay đổi”, không phát sinh thu mới theo số khác; hiển thị lại và yêu cầu xác nhận bộ tiền 950.000đ. Nếu một đơn đã được nhận trước mốc đổi giá theo 910.000đ, giá mới không tự sửa đơn đó.

### 7.3. Khác thuế hoặc tiền tệ

Ca thuế riêng, không cộng vào ca D1: tiền hàng nền chưa thuế 1.000.000đ, giảm hợp lệ 100.000đ trước thuế, thuế giả định 10% trên tiền hàng sau giảm, phí giao 30.000đ không thuộc cơ sở thuế của ca. Tổng đầy đủ là 900.000 + 90.000 + 30.000 = 1.020.000đ. Nếu giỏ mới biết 900.000đ tiền hàng chưa thuế, phải gọi đúng tên; không ghi “đã gồm mọi khoản”.

Nếu chính 900.000đ là giá đã gồm thuế theo một ca khác, không cộng 90.000đ lần nữa. Muốn so sánh hai cơ sở phải chuẩn hóa ý nghĩa trước, không lấy sự khác tổng làm bằng chứng chắc chắn hệ thống tính sai.

Khi khách đổi đồng thu, cần tạo bộ tiền và tỷ giá có hiệu lực theo chính sách, hiển thị đúng đồng tiền sẽ bị thu. Hai nhãn đều dùng dấu “$” nhưng khác mã tiền không được coi là cùng đồng. Tiền quyết toán nhà bán và quy đổi của bên phát hành thẻ không tự thay căn cứ hoàn nguyên tệ của giao dịch.

### 7.4. Khác số phải trả bằng thẻ nhưng không khác giá

Ca độc lập: nghĩa vụ D1 910.000đ, khách đề nghị dùng 100.000đ số dư được chấp nhận hợp lệ; còn 810.000đ qua cổng thanh toán. Tổng giá trị nghĩa vụ vẫn 910.000đ, không phải “được giảm thêm 100.000đ”. Nếu số dư không thể sử dụng, không tự thu 910.000đ qua thẻ thay cho mức 810.000đ khách đang xác nhận. Cần cập nhật cách trả tiền, giải thích phần nguồn bị thiếu và lấy xác nhận phù hợp trước khi tiếp tục.

## 8. Luồng làm mới, đối chiếu và xác nhận

```mermaid
flowchart TD
    A["Khách xem bộ tiền của một phiên bản giỏ"] --> B["Bổ sung hoặc đổi dữ kiện mua"]
    B --> C["Tính lại phần phụ thuộc theo cùng ngữ cảnh"]
    C --> D{"Đủ dữ kiện và kết quả nhất quán?"}
    D -->|"Không"| E["Nêu khoản chưa xác định; chưa cho xác nhận tổng đầy đủ"]
    D -->|"Có"| F["Đối chiếu dòng, thành phần và tổng; hiển thị đề nghị"]
    F --> G["Khách xác nhận đúng phiên bản và bộ tiền"]
    G --> H["Kiểm tra có thẩm quyền về tiền và quyền thực hiện"]
    H --> I{"Đủ quyền và khớp đề nghị đã xác nhận?"}
    I -->|"Tiền hoặc lựa chọn đã đổi"| F
    I -->|"Không đủ quyền mua"| J["Không nhận đề nghị; giải thích và chờ lựa chọn mới"]
    I -->|"Khớp và hợp lệ"| K["Nhận đơn; lưu phân bổ lịch sử và mã yêu cầu"]
    K --> L["Theo dõi thu tiền theo đúng nghĩa vụ đã nhận"]
    L --> M["Hủy hoặc trả từng phần bằng lịch sử của đơn"]
```

Đường quay lại F không tự có nghĩa thử nhận lại liên tục. Hệ thống phải cho khách thấy kết quả mới và đợi một xác nhận hợp lệ. Nếu không thể hoàn thành kiểm tra vì lỗi dịch vụ, không được lựa nhánh “khớp” bằng cách dùng kết quả cũ không còn căn cứ.

Ở bước H, kiểm tra tiền và tạo các cam kết phải có một kết quả nghiệp vụ nhất quán. Nếu giữ tạm một phần rồi không thể nhận toàn bộ đề nghị theo chính sách mẫu, cần kết thúc phần giữ tạm đúng cách, không để treo rồi thử thu tiền cho đề nghị thất bại. Đây là yêu cầu kết quả; cách triển khai kỹ thuật có thể khác nhau.

Giao diện nên giữ dữ kiện khách đã nhập khi phải xác nhận lại, chỉ yêu cầu sửa phần thực sự thiếu hoặc đổi. Không để việc làm mới giá trở thành thao tác làm mất giỏ hoặc tự chọn lại phương án giao đắt hơn.

## 9. Tranh chiếc cuối, gửi lại và kết quả không rõ

### 9.1. Hai khách thấy cùng tổng, chỉ một người còn được nhận

Giả sử một chào bán còn một đơn vị; hai khách cùng nhìn thấy đủ hàng và cùng tổng. Thông tin hiển thị không phải quyền giữ riêng. Tại điểm quyết định có thẩm quyền, tổng lượng chấp nhận không vượt một. Người không được nhận cần thấy kết quả phù hợp và lựa chọn sửa giỏ, không bị thu cho một cam kết hàng mới thất bại.

Nếu tiền đã thực sự đến do luồng bất đồng bộ ngoài thời điểm nhận, phải ghi nhận và đối soát khoản đó. Không thể xóa bằng chứng tiền rồi nói “không tạo đơn nên không có gì xảy ra”. Nghĩa vụ xử lý khoản tiền phát sinh độc lập với việc đề nghị mua bị từ chối.

### 9.2. Cùng ý định gửi lại không được chọn một giá mới

Khách xác nhận G11, hệ thống nhận D1 nhưng phản hồi bị mất. Khách gửi lại cùng mã yêu cầu và cùng nội dung. Kết quả cần nối về D1, bộ tiền lịch sử 910.000đ và trạng thái hiện tại phù hợp; không tính đơn mới theo giá đang bán, không giữ thêm hàng, dùng thêm lượt mã hoặc thu lần hai.

Nếu khách đổi lượng, địa chỉ hoặc bộ tiền mà vẫn dùng mã cũ, đó là xung đột nội dung chứ không phải lần gửi lại tương đương. Cần phát hiện và hướng tới một ý định mới theo quy tắc của hệ thống, không âm thầm cập nhật D1 đã nhận.

“Trả kết quả cũ” cũng không đồng nghĩa che việc D1 đã hủy hoặc khoản thu đang xử lý. Phải bảo toàn định danh/quyết định gốc và phản ánh đúng trạng thái hiện thời được phép hiển thị.

### 9.3. Thu hoặc hoàn chưa rõ kết quả

Một màn hình báo lỗi không đủ chứng minh bên thanh toán chưa thu. Nếu khách bị hướng về giỏ và hệ thống tạo một lần thu khác trước khi xác định lần trước, đối chiếu giỏ với checkout sẽ bỏ sót lỗi nghiêm trọng nhất: tổng từng lần đúng nhưng tổng tiền khách bị trừ gấp đôi.

Cần có mã tham chiếu, trạng thái chưa rõ, đường đối soát và quy tắc tiếp tục. Cùng một nghĩa vụ không sinh giao dịch tiền mới chỉ vì timeout. Với hoàn từng phần, phần tiền đang được xử lý cần được tính vào quyền đã dành cho nghĩa vụ, tránh vừa hoàn bù vừa hoàn trả hàng trên cùng lượng mà vượt thực trả.

### 9.4. Tiền đến muộn không phục hồi đề nghị đã hết hiệu lực

Nếu đơn chờ trả đã kết thúc theo chính sách và quyền giữ hàng được giải phóng, một khoản tiền đến sau không tự khôi phục giá cũ, giữ lại chiếc đã bán cho người khác hoặc tạo đơn mới không có lựa chọn của khách. Ghi nhận tiền thật, nêu trạng thái chờ xử lý và đi tới kết quả theo chính sách đã xác định. Không gọi nghĩa vụ hoàn đang chờ là tiền đã về cho khách.

## 10. Ma trận nghiệm thu và bằng chứng cần thu

Các ca dưới đây độc lập trừ khi nêu rõ dùng lại D1. Mỗi ca cần ghi dữ kiện đầu vào, phiên bản được hiển thị, thao tác xác nhận, kết quả nhận đơn và dấu vết tiền nếu có.

| Mã | Cho trước và hành động | Kết quả kiểm chứng được |
|---|---|---|
| SS-01 | G10 chưa có địa chỉ, quyền V100 chưa xác minh | 900.000đ không được gọi là tổng thanh toán đầy đủ; khoản phí chưa biết không hiện là miễn phí |
| SS-02 | G11 đủ quyền, Z1, lượng gốc | A 540.000đ, B 360.000đ, phí ròng 10.000đ, tổng 910.000đ; có căn cứ từng thành phần |
| SS-03 | Cùng G11 và chính sách, không đổi đầu vào, tính lại | Kết quả dòng, phân bổ và tổng ổn định; không có “phí cập nhật” vô căn cứ |
| SS-04 | G11 chưa nhận, khách bớt một A | Hiện tổng mới 730.000đ, nêu mất V100 và giảm phí; cần xác nhận phiên bản mới |
| SS-05 | Khách đổi B sang S2 theo ca mục 7.1 | Tổng 1.035.000đ và hai nhóm phí; không gộp B của S2 vào ngưỡng S1 |
| SS-06 | A tăng giá trước điểm nhận, không có quyền giữ cũ; khách vừa xác nhận 910.000đ | Không nhận/thu 950.000đ thay khách; hiển thị lại bộ tiền mới và chờ xác nhận |
| SS-07 | Đơn D1 đã được nhận trước mốc tăng giá | Xem đơn vẫn có căn cứ 910.000đ; giá hiện hành không sửa phân bổ D1 |
| SS-08 | Tổng cùng 910.000đ nhưng A bị ghi 530.000đ, B 370.000đ | Ca thất bại vì phân bổ trái chính sách 60/40; không chỉ so tổng để kết luận đạt |
| SS-09 | Địa chỉ mới đã áp, phản hồi phí địa chỉ cũ đến sau | Phí cũ không ghi đè ngữ cảnh mới; không xác nhận bộ tiền pha trộn |
| SS-10 | Chưa biết địa chỉ đủ mức tính thuế/phí hoặc dịch vụ kiểm tra lỗi | Phân biệt thiếu dữ kiện/lỗi với giá trị bằng không; chưa nhận một tổng được gọi là đầy đủ |
| SS-11 | Ca giá đã gồm thuế được hiển thị ở giỏ và checkout | Không cộng lại thuế đã nằm trong giá; cơ sở hiển thị được giữ nhất quán |
| SS-12 | Nghĩa vụ 910.000đ, số dư 100.000đ không dùng được khi đang đề nghị thẻ 810.000đ | Không gọi số dư là giảm giá hoặc tự tăng khoản thẻ; cập nhật nguồn trả và xác nhận phù hợp |
| SS-13 | Hai khách cùng mua đơn vị cuối từ dữ liệu giỏ cũ | Tổng lượng được chấp nhận tối đa một; đề nghị thua không tạo cam kết hàng hoặc khoản thu mới cho một đơn nhận sai |
| SS-14 | D1 đã nhận, phản hồi mất; gửi lại cùng mã và nội dung | Trả về đúng D1 và bộ tiền gốc, không nhân đôi giữ, lượt mã hoặc khoản thu |
| SS-15 | Dùng mã đã nhận D1 nhưng đổi lượng hoặc số tiền | Phát hiện xung đột; không sửa đơn đã nhận hoặc coi phần tăng là yêu cầu đã thành công trước đó |
| SS-16 | D1 thu/giao đủ, chấp thuận trả một A, chưa hoàn trước đó | Nghĩa vụ tiền hàng 270.000đ; sau hoàn thành công thu ròng 640.000đ; không xét lại ngưỡng giỏ mới |
| SS-17 | Khoản hoàn SS-16 đang chờ rồi nhận thành công hai lần | Trước bằng chứng không báo đã hoàn; sau đó lũy kế thành công chỉ 270.000đ, lượng trả chỉ một |
| SS-18 | Đơn chờ trả đã kết thúc, tiền đến sau | Ghi đúng tiền thực đến; không tự sống lại đơn/giá/quyền tồn; có theo dõi nghĩa vụ tới kết quả |

Bằng chứng tối thiểu gồm ảnh hoặc dữ liệu hiển thị của hai bước, thành phần tiền cùng phiên bản, mã đề nghị/mã đơn, kết quả kiểm tra có thẩm quyền và tham chiếu tiền được phép xem. Chỉ ảnh chụp cuối cùng không chứng minh khách đã xác nhận đúng phiên bản trước đó. Chỉ nhật ký phép tính cũng không chứng minh giao diện đã diễn đạt đúng khoản chưa biết.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Hướng sửa đặc tả |
|---|---|---|
| Bắt mọi số tiền ở giỏ bằng số cuối checkout | Hoặc giấu phí từ đầu, hoặc coi hoàn thiện địa chỉ là lỗi | Đặt tên đúng phạm vi và mức chắc chắn của từng kết quả |
| Chỉ so tổng, không so dòng và phân bổ | Hai lỗi bù nhau; hoàn một phần sai tiền | So định danh mua, lượng và từng lớp tiền |
| Khoản chưa biết được lưu/hiện như 0 | Khách hiểu đã miễn phí hoặc không có thuế | Phân biệt chưa xác định, không áp dụng và giá trị bằng không |
| Giá hàng thấp hơn luôn được tự áp | Mất ưu đãi, đổi nhà bán hoặc tăng phí mà khách không biết | So tổng và quyền lợi của lựa chọn thay thế trước khi khách chọn |
| “Cập nhật giá” là lý do đủ cho mọi chênh | Che lỗi ngưỡng, sai phí hoặc dữ liệu trộn phiên bản | Chứng minh chênh ở từng thành phần và đầu vào gây đổi |
| Tổng giảm nên không cần xét lại xác nhận | Có thể đổi món, số lượng, đơn vị hoặc quyền trả | Xác nhận theo phạm vi lựa chọn và chính sách, không chỉ dấu tăng/giảm |
| Báo giá còn hạn nghĩa là đã giữ hàng | Vẫn chốt/thu khi chiếc cuối đã hết | Tách quyền giá, tồn và lượt chương trình |
| Dùng giá hiện hành sửa đơn đã nhận | Lịch sử tiền không còn khớp, hoàn thiếu/thừa | Giữ căn cứ giao dịch; điều chỉnh sau mua là quyết định riêng |
| Dùng tiền còn trả thẻ như tổng giá trị đơn | Ưu đãi bị thổi phồng, mất căn cứ hoàn nguồn | Tách nghĩa vụ, nguồn trả và phần còn cần thanh toán |
| Timeout nghĩa là chưa thu hoặc hoàn thất bại | Gửi lệnh tiền mới làm trùng nghĩa vụ | Có trạng thái chưa rõ, tham chiếu và đối soát |
| Cứ gửi lại thì tính theo giỏ mới nhất | Đổi giá của ý định cũ, nhân đơn và giữ tồn | Nối mã với nội dung/quyết định gốc; phát hiện xung đột |
| Lấy giỏ hiện tại trừ đi tiền hàng trả | Tính lại ưu đãi lịch sử ngoài chính sách | Hoàn theo dòng/lượng, phân bổ và quyền của giao dịch đã nhận |

## Bài thực hành

### Bài 1. Phân biệt số biết chắc với tổng đầy đủ

Giỏ có hai A giá 300.000đ/chiếc và một B giá 400.000đ, cùng S1, đồng tiền VND. Mã V100 giảm 100.000đ khi tiền hàng nền đủ điều kiện từ 900.000đ và quyền khách đã xác minh; cả A và B cùng góp ngưỡng/cùng được hưởng, phân bổ giảm theo tỷ trọng tiền hàng nền. Khi xem giỏ, chưa xác minh quyền, chưa biết địa chỉ. Sau đó khách đủ quyền, chọn Z1: phí 30.000đ, giảm phí 20.000đ nếu tiền hàng sau V100 từ 900.000đ. Không có khoản thuế cộng thêm, phụ phí hoặc nguồn tiền khác.

1. Viết nhãn thích hợp cho 900.000đ ở bước chưa đủ dữ kiện và cho biết hai điều chưa được hứa.
2. Tính phân bổ V100, phí ròng và tổng nghĩa vụ khi đủ dữ kiện.
3. Viết điều kiện để hệ thống được nhận đề nghị khách xác nhận, nếu báo giá không giữ tồn và không giữ lượt mã.
4. Nêu một kiểm tra mà chỉ so tổng sẽ không phát hiện.

<details>
<summary>Hướng tự đối chiếu bài 1</summary>

1. Có thể ghi “Tiền hàng dự kiến 900.000đ sau V100 nếu đủ điều kiện; phí giao chưa xác định”. Chưa hứa chắc quyền V100, chưa hứa tổng thanh toán đầy đủ hoặc phí bằng không. Không dùng nhãn “đã chốt”.
2. Tiền hàng nền 1.000.000đ; A nhận giảm 60.000đ, B 40.000đ; thực trả tiền hàng A 540.000đ, B 360.000đ. Phí ròng 10.000đ; tổng 910.000đ.
3. Cần kiểm tra có thẩm quyền đúng lựa chọn, lượng, ngữ cảnh và bộ tiền vừa xác nhận, đồng thời đủ quyền thực hiện theo chính sách. Nếu bộ tiền đổi, hiển thị lại để xác nhận; nếu thiếu hàng/lượt, không tự nhận một giao dịch khác. Không coi hạn báo giá là giữ tồn.
4. Kiểm phân bổ 60.000đ/40.000đ hoặc định danh chào bán. A 530.000đ và B 370.000đ cộng phí 10.000đ vẫn bằng 910.000đ nhưng sai phân bổ và làm sai hoàn một chiếc A.

</details>

### Bài 2. Cùng bỏ một chiếc nhưng khác thời điểm

Dữ kiện độc lập: hai A giá 300.000đ/chiếc và một B 400.000đ, cùng nhà bán S1, VND. V100 giảm 100.000đ khi tiền hàng nền S1 từ 900.000đ, phân bổ theo tỷ trọng tiền hàng; khách đã đủ quyền. Z1 có phí 30.000đ, giảm phí 20.000đ khi tiền hàng sau V100 từ 900.000đ. Không có thuế cộng thêm, phụ phí hoặc nguồn thanh toán khác. Nhánh X: trước khi có đơn, khách bớt một A và vẫn giao Z1. Nhánh Y độc lập: D1 gốc đã được nhận 910.000đ, thu đủ và giao đủ; khách được chấp thuận trả một A, bảo lưu ưu đãi của phần giữ lại, phí giao ròng không hoàn, chưa có hoàn trước đó.

1. Tính tổng mới ở nhánh X và giải thích vì sao không lấy 910.000đ trừ 270.000đ.
2. Tính nghĩa vụ hoàn, phần giá trị giữ lại và thu ròng sau hoàn thành công ở Y.
3. Ở Y, yêu cầu hoàn bị timeout rồi nhận cùng kết quả thành công hai lần. Nêu trạng thái và giới hạn tiền cần bảo vệ.
4. Giá A hiện tại tăng thành 320.000đ. Dữ kiện ấy có làm đổi khoản hoàn ở Y không?

<details>
<summary>Hướng tự đối chiếu bài 2</summary>

1. X có tiền hàng 700.000đ, không đạt V100 và không đạt giảm phí; tổng 730.000đ. Chưa có cam kết lịch sử nên phải xét lại ngưỡng trên giỏ mới. 270.000đ là thực trả phân bổ của một A trong D1, không phải giá chắc chắn của một A ở mọi giỏ.
2. Y có một nghĩa vụ 270.000đ cho một A. Giữ một A 270.000đ, B 360.000đ, phí ròng 10.000đ; sau hoàn thành công thu ròng 640.000đ. Tổng hoàn 270.000đ cộng phần giữ 640.000đ bằng tiền đã thu 910.000đ.
3. Timeout là chưa rõ kết quả, không phải quyền tạo một khoản hoàn mới. Giữ liên kết nghĩa vụ và tham chiếu, đối soát. Chỉ ghi đã hoàn khi có bằng chứng; nhận lặp không làm tăng lũy kế trên 270.000đ hoặc lượng trả trên một.
4. Không. Y dùng giá và phân bổ lịch sử của D1. Giá mới chỉ là đầu vào có thể liên quan giao dịch mua mới, không thay quyền hoàn đã xét theo chính sách mẫu.

</details>

### Bài 3. Thiết kế kết quả cho giá đổi, chiếc cuối và phản hồi cũ

Giỏ G20 có một chào bán C giá 500.000đ, lượng một, không mã, không khoản thuế cộng thêm, phí giao Z1 là 20.000đ. Giá trong bộ tiền khách vừa xác nhận là 520.000đ; chưa có quyền giữ giá hoặc giữ tồn. Trước điểm chấp nhận, C tăng lên 550.000đ. Tồn khả dụng chỉ còn một C; hai khách cùng gửi đề nghị. Một phản hồi phí Z1 có thể đến muộn sau khi khách đã chuyển sang Z2, nơi phí 40.000đ. Giả sử chính sách chỉ nhận đề nghị khi bộ tiền và ngữ cảnh khớp, không tự thay thế lựa chọn khách.

1. Nếu kiểm tra cuối phát hiện giá mới trong ngữ cảnh Z1, bộ tiền mới là bao nhiêu và điều gì không được tự làm?
2. Nếu sau đó khách chọn Z2, tổng đầy đủ mới là bao nhiêu? Phản hồi phí Z1 đến muộn phải được xử lý thế nào?
3. Viết kết quả mong đợi cho hai khách cùng tranh C sau khi đã xác nhận hợp lệ bộ tiền của mình.
4. Một yêu cầu đã được nhận thành D20 nhưng phản hồi mất; gửi lại cùng mã/cùng nội dung, hoặc cùng mã/khác địa chỉ, cần phân biệt ra sao?
5. Nêu bằng chứng giúp kiểm thử biết hệ thống không chỉ “hiện đúng” mà còn “nhận và thu đúng”.

<details>
<summary>Hướng tự đối chiếu bài 3</summary>

1. Z1 theo giá mới là 550.000đ + 20.000đ = 570.000đ. Không nhận hoặc tự yêu cầu thu 570.000đ thay cho 520.000đ khách vừa xác nhận. Cần hiển thị bộ tiền mới và đợi xác nhận phù hợp, không tạo cam kết tiền mới cho đề nghị cũ.
2. Z2 là 550.000đ + 40.000đ = 590.000đ. Phí cũ thuộc ngữ cảnh Z1 không được ghi đè Z2; không nhận một kết quả pha giá mới, địa chỉ Z2 và phí Z1. Khi chưa tính xong phải thể hiện đang cập nhật.
3. Với tồn một, tổng lượng chấp nhận không vượt một. Bên không được nhận không có cam kết hàng hoặc khoản thu mới cho một đơn được nhận sai. Nếu đã có tiền bất đồng bộ đến thật, phải ghi và đối soát, không xóa dấu tiền hoặc tự giữ lại hàng của người thắng.
4. Cùng nội dung cần nối đúng D20 và bộ tiền gốc, không tạo đơn/giữ/thu khác, đồng thời hiển thị trạng thái hiện tại. Đổi địa chỉ với mã cũ là xung đột nội dung; không sửa D20 hoặc giả vờ đây là lần lặp tương đương.
5. Cần phiên bản giỏ/ngữ cảnh, bộ tiền khách thấy và xác nhận, quyết định nhận đơn cùng phân bổ, kết quả giữ/từ chối hàng và tham chiếu nghĩa vụ/thu tiền. Chỉ ảnh tổng cuối không chứng minh không thu lặp hoặc không nhận phiên bản khác.

</details>

### Bài 4. Thiết kế đối chiếu khi tổng không đổi nhưng lựa chọn mua đã khác

Dữ kiện độc lập, VND, không thuế cộng thêm, không giảm dòng hay nguồn thanh toán khác:

- G40 có hai X của S1 giá 200.000đ/chiếc và một Y của S2 giá 300.000đ. V40 giảm 40.000đ khi tiền hàng nền S1 từ 400.000đ; chỉ dòng X được hưởng, giảm chia đều hai X. Khách đủ quyền, mã còn lượt. Phí S1 là 20.000đ, phí S2 là 30.000đ, không giảm phí.
- G41 được tạo trước nhận đơn khi khách xem đề xuất Y của S1 giá 310.000đ thay Y của S2. Hai X không đổi. G41 chỉ có một nhóm giao S1, phí nhóm 40.000đ. Quy tắc V40 vẫn như trên: mọi hàng S1 góp ngưỡng nhưng chỉ X hưởng. Việc xem đề xuất chưa phải đồng ý thay nhà bán.
- Không giữ giá/tồn ở giỏ. Cửa hàng chỉ nhận đề nghị có đúng lựa chọn, bộ tiền và quyền thực hiện; một xác nhận cho G40 không được dùng để nhận G41. Sau khi khách chọn và xác nhận hợp lệ G41, giả sử nhận D40, thu/giao đủ; chấp thuận trả một X, bảo lưu ưu đãi phần giữ lại và không hoàn phí. Chưa có hoàn trước đó. Giá X hiện tại sau mua là 230.000đ/chiếc.

1. Lập bảng chênh G40/G41 gồm tiền hàng nền, giảm V40, tiền hàng X/Y, phí và tổng; giải thích vì sao so hai tổng là chưa đủ.
2. Thiết kế điều kiện nhận G41 và thông điệp xác nhận ngắn có nêu người bán/phí thay đổi; cho biết phản hồi phí S2 từ G40 đến muộn có được ghép vào G41 không.
3. Viết hai tiêu chí Given–When–Then cho gửi lại cùng mã/cùng nội dung và cùng mã/đổi nhà bán sau khi đã có D40.
4. Tính nghĩa vụ hoàn một X của D40 và giá trị giữ lại sau hoàn thành công; nêu cách xử lý khi yêu cầu hoàn chưa rõ kết quả và giá X hiện tại khác giá gốc.
5. Chọn bộ bằng chứng tối thiểu để một người kiểm thử khác phân biệt lỗi trình bày, lỗi nhận sai đề nghị và lỗi hoàn tiền.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Bảng đối chiếu đúng là:

   | Thành phần | G40 | G41 | Chênh G41 trừ G40 |
   |---|---:|---:|---:|
   | Tiền hàng nền | 700.000đ | 710.000đ | +10.000đ |
   | Giảm V40 | 40.000đ | 40.000đ | 0đ |
   | Tiền hàng X sau giảm | 360.000đ | 360.000đ | 0đ |
   | Tiền hàng Y | 300.000đ, S2 | 310.000đ, S1 | +10.000đ và đổi chủ thể bán |
   | Phí ròng | 50.000đ, hai nhóm | 40.000đ, một nhóm | -10.000đ |
   | Tổng nghĩa vụ | 710.000đ | 710.000đ | 0đ |

   V40 ở cả hai giỏ đều đạt ngưỡng, nhưng tập hưởng chỉ có X nên Y không nhận giảm. Tổng bằng nhau do hai chênh lệch bù nhau; không chứng minh cùng lựa chọn hoặc cùng dịch vụ.
2. Có thể thông báo: “Y chuyển từ S2 sang S1, giá 310.000đ; phí giao đổi từ hai nhóm 50.000đ thành một nhóm 40.000đ. Tổng vẫn 710.000đ. Bạn có chọn phương án này không?” Sau lựa chọn cần hiển thị đề nghị G41 đầy đủ, xác nhận đúng phiên bản, kiểm lại tiền và quyền trước nhận. Phí cũ S2 thuộc G40 không được ghép vào G41 vì hai phạm vi không tương thích; khi phí mới chưa rõ phải nêu đang cập nhật, không ghi 0đ.
3. **Cho** D40 đã nhận mã R40 với G41, **khi** nhận R40 cùng nội dung, **thì** nối đúng D40 và 710.000đ lịch sử/trạng thái hiện tại, không tạo giữ, lượt mã hoặc thu mới. **Cho** R40 đã gắn D40, **khi** yêu cầu dùng R40 nhưng chuyển Y về S2, **thì** trả xung đột nội dung, không đổi D40; một lần mua mới phải có ý định/xác nhận phù hợp. Cùng tổng không làm hai nội dung tương đương.
4. X sau giảm là 360.000đ cho hai chiếc nên một X có quyền hoàn tiền hàng 180.000đ. Giá trị giữ lại 180.000đ X + 310.000đ Y + 40.000đ phí = 530.000đ; 180.000đ hoàn + 530.000đ giữ = 710.000đ đã thu. Giá X 230.000đ hiện tại không thay căn cứ. Khi hoàn chưa rõ, giữ cùng nghĩa vụ/tham chiếu và đối soát, không lập hoàn mới cho cùng lượng; chỉ ghi thành công khi có bằng chứng, kết quả lặp không tăng 180.000đ.
5. Cần ảnh/dữ liệu G40 và G41 kèm nhãn, định danh X/Y/chào bán và nhóm giao; bảng thành phần/căn cứ ngưỡng/phân bổ V40; lựa chọn và bộ tiền khách thực sự xác nhận; quyết định nhận D40/R40, lượng giữ và tham chiếu thu; hồ sơ trả một X cùng phân bổ lịch sử, nghĩa vụ/tham chiếu và kết quả hoàn. Dùng quyền xem tối thiểu, không sao chép thông tin thẻ hay địa chỉ đầy đủ vào bằng chứng nếu không cần. Tách từng lớp giúp biết màn hình đúng nhưng nhận sai, hay nhận đúng mà hoàn sai.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào 900.000đ tiền hàng ở giỏ và 910.000đ lúc chốt có thể cùng đúng?
2. Tại sao hai tổng bằng nhau không đủ để quyết định không cần xác nhận lại?
3. Báo giá còn hạn có chứng minh còn hàng và còn lượt mã không?
4. Nếu quyền thành viên chưa xác minh do lỗi, có được kết luận ngay khách không đủ quyền rồi thu giá thường không?
5. Kết quả cũ trả về cho yêu cầu gửi lại cần bảo toàn điều gì, và có phải luôn hiển thị trạng thái đơn tại thời điểm gốc không?
6. Vì sao khoản hoàn của đơn cũ không được lấy từ tổng giỏ tính lại hôm nay, ngay cả khi khách chỉ trả một chiếc?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Khi 900.000đ được ghi đúng là tiền hàng dự kiến/có điều kiện hoặc tiền hàng chưa gồm phí, còn 910.000đ là bộ tiền đủ dữ kiện có phí ròng 10.000đ. Phải giải thích phạm vi và xác nhận tổng đầy đủ, không biến sự chưa biết thành phí 0đ đã hứa.
2. Tổng có thể che đổi người bán, lượng, đơn vị, nhóm giao hoặc phân bổ. Cần so đúng phạm vi và quyền lợi; thay đổi đó có thể cần lựa chọn/xác nhận mới dù không tăng tổng.
3. Không. Hạn báo giá, giữ tồn và quyền chương trình là các cam kết khác nhau; chỉ quyền thực sự được bảo đảm mới được coi là đã giữ. Vẫn phải kiểm những quyền chưa được bảo đảm ở đúng điểm nhận đơn.
4. Không được đồng nhất lỗi/chưa xác định với kết luận không đạt. Cần chỉ rõ dữ kiện chưa biết, đường kiểm lại hoặc phương án khác do chính sách cho phép; bộ tiền của phương án khác phải được khách lựa chọn/xác nhận phù hợp.
5. Bảo toàn định danh ý định, nội dung, quyết định gốc và bộ tiền lịch sử; không tạo tác động mới. Đồng thời phải phản ánh trạng thái hiện thời được phép xem, ví dụ đã hủy hoặc thu đang xử lý, thay vì che sự thay đổi bằng ảnh trạng thái cũ.
6. Giỏ mới có thể mất ngưỡng, đổi giá/phí hoặc dùng quyền khác; đó không phải giao dịch đã trả. Khoản hoàn cần dòng/lượng, thực trả phân bổ, chính sách sau mua và lũy kế/đang xử lý để không hoàn thiếu, thừa hoặc trùng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số tiền có nhãn phạm vi, đồng tiền, cơ sở thuế và mức chắc chắn; khoản chưa biết không bị hiển thị thành miễn phí.
- [ ] Bảng đối chiếu xác định cùng biến thể/chào bán, lượng, đơn vị, nhóm giao và tập dòng được chọn trước khi so tiền.
- [ ] Mỗi chênh lệch có thành phần và đầu vào giải thích được; tổng chênh khớp đúng dấu, không tính lý do trùng nhau.
- [ ] Kiểm thử tổng bằng nhau nhưng sai phân bổ hoặc đổi nhà bán để chứng minh không chỉ so tổng.
- [ ] Ngưỡng và phân bổ ưu đãi có đúng tập góp/tập hưởng; phí giao được tính từ đúng địa chỉ/phương án/nhóm.
- [ ] Quy tắc xác nhận lại bao phủ tăng, giảm và không đổi tổng nhưng đổi lựa chọn; không dùng đồng ý của khách để hợp thức hóa tính toán sai.
- [ ] Kết quả giá, ưu đãi, thuế và phí thuộc cùng ngữ cảnh tương thích; phản hồi cũ không ghi đè phiên bản mới.
- [ ] Giữ giá, tồn và lượt mã được tách riêng; tranh chiếc cuối không nhận/thu cho một cam kết hàng thất bại.
- [ ] Cùng mã/cùng nội dung nối đúng đơn lịch sử; cùng mã/khác nội dung phát hiện xung đột, không giữ hoặc thu lặp.
- [ ] Nghĩa vụ đơn, nguồn thanh toán và phần còn phải trả tách biệt; thiếu số dư không tự tăng tiền thẻ chưa được xác nhận.
- [ ] Thu/hoàn chưa rõ có tham chiếu và đường đối soát; tiền đến muộn không tự khôi phục đơn đã kết thúc.
- [ ] Hoàn từng phần bám đúng dòng/lượng và thực trả lịch sử; kết quả lặp không tăng hoàn, tổng hoàn cộng phần giữ đối chiếu được với tiền thu.

## Kết luận và gói bàn giao

Số tiền ở giỏ và lúc chốt chỉ đối chiếu được khi đã gọi đúng phạm vi, mức chắc chắn và thời điểm cam kết. Một kết quả tốt không cố giữ hai tổng bằng nhau bằng mọi giá; nó chỉ ra thành phần thay đổi, bảo vệ quyền lựa chọn của khách và giữ một lịch sử tiền nhất quán sau khi nhận đơn.

Gói bàn giao cần đủ năm phần: từ điển nhãn tiền theo bước; dữ liệu của từng phiên bản; bảng chênh theo dòng và thành phần; quy tắc làm mới/xác nhận/nhận đơn; bộ ca có bằng chứng cho giá đổi, tranh tồn, gửi lại và trả một phần. Khi một người khác dùng đúng đầu vào có thể giải thích lại cùng kết quả và cùng giới hạn tiền, việc so sánh mới phục vụ nghiệm thu thực sự.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu cách diễn đạt, dữ liệu và kiểm tra thực tế; không biến các quy tắc giả định V100, thời điểm nhận đơn hay chính sách hoàn trong bài thành mặc định của nền tảng.

1. [Shopify Storefront API — CartCost](https://shopify.dev/docs/api/storefront/latest/objects/CartCost)
   Tra ý nghĩa chi phí ước tính, cờ đánh dấu ước tính và việc chi phí có thể thay đổi khi chuyển sang checkout theo ngữ cảnh người mua.
2. [Shopify Admin GraphQL — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation)
   Tra phân bổ giảm thực tế theo dòng hàng/dòng giao và liên kết với chương trình gốc, giúp phân biệt quy tắc ưu đãi với kết quả tiền đã phân bổ.
3. [Shopify Help Center — Troubleshooting and testing shipping rates](https://help.shopify.com/en/manual/fulfillment/setup/shipping-rates/troubleshooting)
   Tra các yếu tố làm phí checkout khác dự kiến như địa chỉ, nhóm vận chuyển và giá trị giỏ sau giảm; dùng làm gợi ý chọn dữ liệu nghiệm thu, không áp máy móc cấu hình Shopify cho mọi cửa hàng.
4. [W3C WAI — Understanding SC 3.3.4: Error Prevention](https://www.w3.org/WAI/WCAG21/Understanding/error-prevention-legal-financial-data.html)
   Tra cách cho người dùng rà soát, sửa hoặc xác nhận thông tin trước giao dịch quan trọng; đối chiếu thiết kế bước kiểm tra đơn thay vì chỉ đặt một nhãn tổng.
