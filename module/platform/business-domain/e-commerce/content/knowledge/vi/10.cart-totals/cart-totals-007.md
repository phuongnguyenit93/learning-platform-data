# Xác định tiền phải trả cho hàng bán theo trọng lượng hoặc số lượng thực nhận

> **Trọng tâm:** Đặc tả số tiền của từng dòng bán cân hoặc giao theo lượng thực tế, từ lượng đề nghị đến bảng kê cuối và phần được hoàn. **Nguyên tắc cốt lõi:** Lượng tịnh, dung sai, thành phần và trần tiền phải cùng hợp lệ; quyền hoàn sau mua bám lượng và thực trả lịch sử, không bám giỏ dự tính hay giá mới.

## Mục tiêu học tập

- Phân biệt bán cân, gói cân sẵn, gói giá cố định và hàng bán theo chiếc để chọn đúng lượng làm căn cứ tiền.
- Thiết kế hợp đồng điều chỉnh gồm đơn vị, khoảng lượng, quyền thiếu/thay, trần tiền và điểm chấp nhận có thẩm quyền.
- Tính bảng kê cuối khi lượng đổi làm thay ngưỡng, phân bổ ưu đãi hoặc chênh lệch thanh toán.
- Kiểm chứng cuộc đua giữ lượng cuối, yêu cầu gửi lại và kết quả cân đến sai thứ tự mà không nhân đôi hàng hoặc tiền.
- Tính quyền hoàn lũy kế theo lượng gốc, bảo toàn phần dư và phân biệt nghĩa vụ hoàn với khoản hoàn thành công.

## 1. Bài toán: khách đồng ý mua gì khi lượng giao chưa được biết?

Khách đặt khoảng một kilôgam thịt, hai khay trái cây hoặc năm món trong một đơn thực phẩm. Khi soạn, miếng thịt có thể nặng 1,10 kg; một khay có thể không còn; một sản phẩm có thể được giao thành hai phần. Nếu hệ thống lấy lượng khách nhập làm lượng chắc chắn sẽ giao, số tiền trên giỏ, số thu và quyền hoàn có thể không còn giải thích được với nhau. Ngược lại, ghi “tính theo thực tế” không đủ để cửa hàng tự quyết định mọi mức thu.

Người phân tích nghiệp vụ cần làm rõ ba quyết định khác nhau:

- **Đề nghị mua:** Khách muốn lượng nào, cho phép chênh bao nhiêu, có đồng ý thiếu một phần hoặc thay thế không?
- **Kết quả thực hiện:** Cửa hàng đã cân, đóng gói, bàn giao và được xác nhận nhận bao nhiêu theo đơn vị nào?
- **Quyền thu và hoàn:** Lượng nào được dùng làm căn cứ tiền, đơn giá nào đã cam kết, tổng nào khách đã đồng ý và phần nào đã thực thu?

Bài học tập trung vào công thức và hợp đồng tiền của từng dòng mua. Cách thiết kế cảm biến cân, tối ưu đường đi kho hay lập trình cổng thanh toán không thuộc phạm vi. Các con số, hạn giữ và chính sách trong ví dụ là giả định học tập của một cửa hàng, không phải chính sách mặc định của ngành hay quy định pháp luật.

Đầu ra mong muốn là một bộ quy tắc đủ để nhóm sản phẩm, kho, chăm sóc khách hàng và kiểm thử cùng trả lời: **vì sao dòng này có lượng và số tiền đó; khách đã cho phép thay đổi nào; khi giao thiếu, gửi lại yêu cầu hoặc trả một phần thì giữ, thu và hoàn đúng bao nhiêu?**

## 2. Chọn đúng mô hình bán trước khi chọn công thức

### 2.1. Bốn mô hình dễ bị gộp thành “tính tiền thực tế”

| Mô hình | Khách chọn | Đơn vị định giá | Lượng làm căn cứ tiền | Điều không được suy ra |
|---|---|---|---|---|
| Bán cân, lượng còn biến động | Khoảng 1 kg thịt | Đồng/kg | Khối lượng tịnh được chấp nhận | Số gói hoặc số miếng không thay khối lượng |
| Gói cân sẵn có nhãn trọng lượng riêng | Một gói thuộc khoảng 0,9–1,1 kg | Đồng/kg | Trọng lượng tịnh của chính gói đã chọn/giao | Không lấy trung bình của cả lô để thu |
| Gói có giá cố định | Hai khay, mỗi khay 160.000đ | Đồng/khay | Số khay được chấp nhận | Khay nặng hơn không tự phát sinh phụ thu |
| Bán theo chiếc, có thể giao thiếu | Năm chai, chỉ giao được bốn theo lựa chọn đã được đồng ý | Đồng/chai | Số chai được chấp nhận | Một sự kiện báo giao lặp không tạo chai thứ năm |

Một đơn có thể chứa cả bốn mô hình. Trường “số lượng” duy nhất không đủ để diễn đạt chúng. Một dòng cần biết đơn vị khách nhập, đơn vị giữ tồn, đơn vị định giá và đơn vị được dùng để xử lý trả/hoàn. Chúng có thể liên hệ với nhau nhưng không được đánh đồng.

### 2.2. Sản phẩm, biến thể, chào bán và lượng

Một ki-lôgam thịt của nhà bán S1 không tự tương đương một ki-lôgam của S2. Cùng sản phẩm cha có thể có biến thể cắt lát, nguyên miếng hoặc khay cố định. Khi đổi biến thể hay nhà bán, cần đánh giá lại đơn giá, điều kiện ưu đãi, khả năng giữ tồn và quyền chấp nhận thay thế.

Định danh dòng tối thiểu phải gắn được với:

- Biến thể và chào bán đã chọn, gồm nhà bán hoặc nguồn đáp ứng khi có ảnh hưởng đến giá.
- Mô hình bán và đơn vị đo có mã rõ ràng, không chỉ một nhãn tự do.
- Lượng đề nghị, khoảng được phép, lượng phân bổ và lượng chấp nhận tính tiền.
- Phiên bản đơn giá và chính sách điều chỉnh đã dùng.

Nếu cùng SKU được thêm từ hai chương trình có quyền khác nhau, không gộp hai dòng chỉ vì tên hàng giống nhau. Nếu được phép gộp, quy tắc gộp phải bảo toàn quyền giá, lượng và phần tiền đã phân bổ.

## 3. Định nghĩa các loại lượng và mốc có thẩm quyền

### 3.1. Không ghi đè lượng khách đặt bằng lượng kho cân

| Loại lượng | Ý nghĩa | Ví dụ dòng A | Tác dụng chính |
|---|---|---:|---|
| Lượng đề nghị | Ý định ban đầu của khách | 1,000 kg | Dự tính tiền và chọn khoảng chấp nhận |
| Khoảng được phép | Giới hạn khách cho phép cửa hàng thực hiện | 0,900–1,150 kg | Kiểm tra quyền điều chỉnh |
| Lượng đang giữ | Quyền tạm dành từ tồn có thể bán | 1,150 kg | Tránh nhiều người cùng mua vượt lượng cuối |
| Lượng tịnh soạn được | Kết quả cân của phần hàng cụ thể | 1,100 kg | Đầu vào của đề nghị hoàn tất |
| Lượng bàn giao | Lượng giao khỏi kho theo chứng từ | 1,100 kg | Theo dõi thực hiện và tranh chấp |
| Lượng được chấp nhận tính tiền | Lượng qua đúng điểm xác nhận theo hợp đồng | 1,100 kg | Căn cứ của giá trị tiền cuối |
| Lượng được chấp thuận hoàn | Phần lượng của giao dịch gốc đủ điều kiện hoàn | 0,250 kg | Tính nghĩa vụ hoàn từng phần |

“Lượng thực nhận” phải có định nghĩa vận hành. Có cửa hàng chốt tiền theo cân tại lúc đóng gói, gửi bảng kê cho khách trước thu. Có mô hình chờ khách xác nhận lượng tại bàn giao. Hai mô hình này có điểm chốt khác nhau; không thể vừa thu như đã chốt ở kho vừa quảng cáo rằng chỉ tính theo xác nhận của khách lúc nhận mà không có đường xử lý sai lệch.

Trong bài này, giả định cửa hàng xác nhận lượng tịnh ở bước hoàn tất soạn hàng, kiểm tra phạm vi khách đã đồng ý rồi tạo bảng kê tiền cuối trước thu. Khách có quyền báo sai lệch khi nhận; báo sai lệch mở hồ sơ điều chỉnh hoặc trả hàng riêng, không âm thầm sửa lại bảng kê đã thu. Nếu hợp đồng của cửa hàng chọn chốt tại bàn giao, phải di chuyển điểm quyết định tiền tương ứng.

### 3.2. Khối lượng tịnh, bao bì và chuyển đổi đơn vị

Công thức cơ bản:

```text
Khối lượng tịnh = Khối lượng cả bì − Khối lượng bao bì hợp lệ
Tiền hàng nền = Khối lượng tịnh được chấp nhận × Đơn giá trên cùng đơn vị
```

Ví dụ: cả bì 1.126 g, bao bì 26 g, tịnh 1.100 g = 1,100 kg. Với giá bán nền 180.000đ/kg, tiền hàng nền là 198.000đ. Không lấy 1.126 g để thu tiền nếu chào bán là giá theo khối lượng tịnh. Nếu sản phẩm được bán theo một định nghĩa trọng lượng khác, phải công bố và lưu căn cứ khác đó rõ ràng, không dùng hai cách trong cùng một giao dịch.

Hợp đồng lượng cần nêu:

- Độ phân giải lượng được chấp nhận, chẳng hạn 1 g, và quy tắc nhập khi cân trả nhiều chữ số hơn.
- Đơn vị nguồn, đơn vị chuẩn và hệ số đổi, ví dụ 1 kg = 1.000 g.
- Nguồn bao bì: cân riêng, định mức loại bao bì hay giá trị trên nhãn; trường hợp không xác định được phải chờ xử lý, không coi là bao bì bằng không.
- Điều kiện từ chối dữ liệu âm, bằng không, tịnh lớn hơn cả bì hoặc vượt khả năng hợp lý của gói.
- Mã lần cân/gói và phiên bản xác nhận để sự kiện sửa cân không bị hiểu là giao thêm hàng.

Độ chính xác đo và làm tròn tiền là hai chính sách độc lập. Không làm tròn 1,104 kg lên 1,11 kg chỉ để tiền tròn đẹp, trừ khi cách quy đổi lượng đó thực sự là một phần công bố được chấp nhận của chào bán.

## 4. Hợp đồng điều chỉnh: dung sai lượng không phải quyền thu vô hạn

### 4.1. Chốt bốn giới hạn riêng

Một lựa chọn như “cho phép tăng giảm 15%” vẫn thiếu câu trả lời về tiền và thay thế. Nên đặc tả riêng:

1. **Khoảng lượng của từng dòng:** Cận dưới/cận trên, có gồm dấu bằng, tính bằng lượng tuyệt đối hay tỷ lệ trên lượng đề nghị.
2. **Trần tiền được phép:** Tổng tối đa của đơn hoặc của một phạm vi xác định, đã gồm những khoản nào.
3. **Quyền thay đổi thành phần:** Có chấp nhận thiếu dòng, giảm số chiếc, thay biến thể, thay nhà bán hoặc chia gói không.
4. **Mốc hết hiệu lực:** Khi nào báo giá, quyền giữ và chấp thuận điều chỉnh không còn dùng được.

Khách cho phép thịt nặng hơn không có nghĩa đồng ý đổi thịt sang hàng đắt hơn. Tổng mới thấp hơn trần cũng không làm một thay thế chưa được phép trở thành hợp lệ. Ngược lại, lượng từng dòng đều nằm trong dung sai nhưng nhiều dòng cùng tăng có thể đẩy tổng vượt trần; cần kiểm tra cả cấp dòng lẫn cấp đơn.

### 4.2. Đường xử lý khi vượt quyền

| Tình huống | Kết quả được phép | Điều không được làm |
|---|---|---|
| Lượng trong khoảng, thành phần đúng, tổng trong trần, các quyền khác còn hiệu lực | Chốt bảng kê theo cơ chế đã đồng ý | Không tự tạo đơn mới chỉ vì lượng khác đề nghị |
| Lượng vượt cận trên nhưng tổng vẫn thấp | Xin lựa chọn mới, hoặc soạn lại trong khoảng nếu có thể | Không coi “rẻ hơn dự kiến” là đủ quyền giao thêm |
| Lượng hợp lệ nhưng tổng vượt trần | Dừng tăng thu; đề nghị tổng/giỏ mới | Không thu tới trần rồi để một phần tiền không được giải thích |
| Không còn một dòng hoặc chỉ còn một phần số chiếc | Theo quyền giao thiếu đã chốt, hoặc hỏi lựa chọn mới | Không tự bỏ dòng rồi dùng một tổng khác không được xác nhận |
| Cân/nguồn lượng chưa có bằng chứng | Chờ kiểm tra và giữ thông điệp tạm tính | Không lấy lượng đề nghị gắn nhãn thực nhận |
| Thay đổi làm mất quyền mã giảm | Trình bày rõ lý do và tổng mới trước quyết định cần xác nhận | Không chỉ sửa tổng ở bước thu |

Nếu khách không phản hồi, dùng đúng chính sách đã công bố: tiếp tục chờ trong hạn, loại phần được phép theo lựa chọn từ trước, hoặc kết thúc đề nghị. Không tự sáng tạo việc thay mặt khách xác nhận. Kết thúc đề nghị phải xử lý quyền giữ và tiền theo trạng thái thực tế.

## 5. Từ tiền dự tính đến bảng kê cuối

### 5.1. Công thức cần có tên và phiên bản

Với dòng bán cân có giá tuyến tính trong ví dụ:

```text
B_i = Q_i × P_i
H_i = B_i − DòngGiảm_i
D_i = PhầnGiảmGiỏPhânBổ_i
N_i = H_i − D_i
TổngPhảiTrả = Tổng N_i + PhíĐượcTính − GiảmPhíĐượcÁp + ThuếChưaNằmTrongCácKhoảnTrên
```

Trong đó `Q_i` là lượng làm căn cứ của đúng lần tính. Ở bản dự tính, đó là lượng đề nghị. Ở bảng kê cuối, đó là lượng được chấp nhận. `P_i` là đơn giá được quyền áp dụng theo hợp đồng, không mặc nhiên là giá đang hiện trên danh sách lúc người soạn cân hàng.

Tên gọi “dự tính” và “cuối” phải hiện ở đúng phạm vi. Tiền hàng đã xác định nhưng phí giao chưa biết không được gọi là tổng cuối. Nếu cửa hàng giữ đơn giá tại lúc nhận đơn, lượng thực tế có thể đổi tiền dòng nhưng không tự mở quyền thay đơn giá. Nếu chọn chính sách giá theo thời điểm khác, người mua cần được biết và phạm vi chấp thuận phải đủ để áp dụng.

### 5.2. Bậc lượng và đơn vị gói

Với đơn giá theo bậc, phải nói rõ bậc xét trên lượng đề nghị hay lượng thực tế, áp toàn bộ lượng hay lũy tiến, có được gộp nhiều gói không. Ví dụ giả định giá 200.000đ/kg dưới 1 kg, 190.000đ/kg từ 1 kg cho toàn bộ lượng:

- Lượng thực tế 0,990 kg cho tiền 198.000đ.
- Lượng thực tế 1,000 kg cho tiền 190.000đ.

Sự giảm tổng khi tăng lượng qua bậc không tự là lỗi. Nhưng nếu bậc xét theo đề nghị 1 kg mà thực tế chỉ 0,990 kg, không được tùy lúc đổi cách hiểu. Chính sách giữ bậc hay xét lại phải được ghi và nghiệm thu.

Đơn vị gói cũng cần rõ. “Hai khay, mỗi khay 160.000đ” là 320.000đ khi hai khay được chấp nhận. Không nhân thêm khối lượng khay nếu giá đã theo khay. Với gói cân sẵn có giá theo kg, phải cộng khối lượng tịnh các gói thực tế hoặc tính từng gói theo quy tắc đã chọn, không lấy số gói nhân đơn giá/kg.

### 5.3. Ngưỡng, phân bổ và làm tròn

Thay lượng có thể làm thay đổi đồng thời tiền dòng, ngưỡng voucher, phần giảm phân bổ và phí. Hợp đồng cần chốt ngưỡng trên cơ sở tiền nào và xét ở giai đoạn nào. Không mặc định cứ nhận đơn tạm tính là ưu đãi đã được bảo đảm vĩnh viễn; cũng không tự thu hồi ưu đãi đã được cam kết khi xử lý trả hàng sau mua.

Với bảng kê cuối mới được chấp nhận, tính lại các thành phần được phép theo chính sách và lưu một phiên bản nhất quán. Đối với giao dịch cuối đã chấp nhận, khoản trả sau mua dùng phân bổ lịch sử, không chạy lại điều kiện giỏ mới.

Tiền làm tròn đến đơn vị nhỏ nhất được thu theo hợp đồng tiền tệ. Phân bổ một khoản giảm cố định cần bảo toàn tổng. Nếu chia tỷ lệ tạo phần lẻ, có thể dùng phần nguyên trước rồi chia các đơn vị dư theo phần lẻ lớn nhất, đồng hạng theo thứ tự dòng ổn định. Đây là một lựa chọn của ví dụ, không phải quy tắc bắt buộc cho mọi cửa hàng.

## 6. Sản phẩm mẫu: một dòng bán cân và một dòng bán theo khay

### 6.1. Dữ kiện và quyền đã được chấp nhận

Cửa hàng Mộc nhận đơn O1 gồm:

| Dòng | Mô hình bán | Lượng đề nghị | Đơn giá trước giảm dòng | Giảm dòng | Tiền hàng sau giảm dòng dự tính |
|---|---|---:|---:|---:|---:|
| A: thịt cắt miếng của S1 | Bán theo kg | 1,000 kg | 200.000đ/kg | 10% trên tiền hàng nền | 180.000đ |
| B: khay trái cây của S1 | Giá cố định theo khay | 2 khay | 160.000đ/khay | Không | 320.000đ |

Chính sách giả định cho ca này:

- Khách cho phép A từ 0,900 đến 1,150 kg, gồm cả hai cận. B phải đủ hai khay; không tự thay hàng và không tự bỏ một khay.
- Trần tổng cho cơ chế điều chỉnh đã đồng ý là 510.000đ, gồm tiền hàng cuối và phí giao. Trần không thay thế quyền thay đổi thành phần.
- Đơn giá A 200.000đ/kg, giảm dòng 10% và đơn giá B được giữ từ lúc chấp nhận O1 đến lúc hoàn tất soạn đúng hạn.
- Mã V50 giảm 50.000đ nếu tổng tiền hàng **sau giảm dòng, trước giảm giỏ** từ 400.000đ; hai dòng đều đóng góp và được phân bổ. Điều kiện này được xét trên bảng kê cuối khi lượng được xác định. Nếu thay đổi ngoài phạm vi đã đồng ý, cần khách chọn lại trước chốt.
- Phí giao cố định 30.000đ trong địa bàn của ca. Các giá đã gồm thuế theo giả định; không cộng thuế riêng, không có phí hoặc nguồn tiền khác.
- Tiền làm tròn đến 1đ. Giảm giỏ phân bổ theo tỷ trọng sau giảm dòng, dùng phần lẻ lớn nhất và thứ tự dòng A rồi B khi đồng hạng.
- Hàng trả sau mua được chấp thuận theo lượng gốc, giữ nguyên ưu đãi phân bổ của phần còn lại. Phí giao không hoàn trong ca trả một phần này.
- Đơn giữ 1,150 kg A và hai khay B để bảo vệ phạm vi đã cam kết. Mọi ví dụ nhánh ở dưới độc lập nếu không nói rõ tiếp nối O1.

### 6.2. Bảng dự tính khách thấy trước khi soạn

Tổng sau giảm dòng: 180.000 + 320.000 = 500.000đ, đủ V50. Phân bổ giảm:

```text
A: 50.000 × 180.000 / 500.000 = 18.000đ
B: 50.000 × 320.000 / 500.000 = 32.000đ
A sau mọi giảm = 162.000đ
B sau mọi giảm = 288.000đ
Tổng dự tính = 162.000 + 288.000 + 30.000 = 480.000đ
```

Thông điệp phù hợp là “Tạm tính 480.000đ; thịt tính theo khối lượng tịnh trong khoảng đã chọn; tổng tối đa theo quyền điều chỉnh 510.000đ”. Không gắn nhãn “đã thanh toán 480.000đ” khi chưa có bằng chứng tiền, và không gọi 480.000đ là tổng cố định nếu hợp đồng cho phép điều chỉnh lượng.

### 6.3. Soạn đủ thành phần, A thực tế 1,100 kg

Cân ghi cả bì 1.126 g, bao bì 26 g, tịnh 1.100 g. B đủ hai khay. Kiểm tra A nằm trong khoảng và các quyền còn hiệu lực, rồi tính bảng kê cuối:

| Thành phần | A | B | Tổng |
|---|---:|---:|---:|
| Tiền hàng trước giảm dòng | 220.000đ | 320.000đ | 540.000đ |
| Giảm dòng | 22.000đ | 0đ | 22.000đ |
| Tiền sau giảm dòng | 198.000đ | 320.000đ | 518.000đ |
| Phân bổ V50 | 19.112đ | 30.888đ | 50.000đ |
| Tiền hàng cuối của dòng | 178.888đ | 289.112đ | 468.000đ |

Phần giảm chính xác chưa làm tròn của A là 19.111,969…đ, của B là 30.888,030…đ. Hai phần nguyên cộng thành 49.999đ; 1đ dư giao cho A vì phần lẻ lớn hơn. Tổng cuối 468.000 + 30.000 = **498.000đ**, tăng 18.000đ so với dự tính nhưng không vượt 510.000đ. Thành phần, dung sai và quyền giá đều hợp lệ, nên có thể chốt theo cơ chế khách đã đồng ý và gửi bảng kê trước thu.

Không chỉ cộng chênh 0,100 kg × 180.000đ/kg vào dòng A đã giảm 162.000đ rồi giữ nguyên phân bổ V50. Cách đó có thể vẫn ra tổng 498.000đ nhưng để A/B mang phân bổ sai. Sai sót chỉ lộ khi trả một phần: tiền của từng dòng phải được xác định từ cùng bảng kê cuối.

Sau xác nhận lượng, ghi tiêu thụ 1,100 kg theo quá trình thực hiện và kết thúc phần giữ dư 0,050 kg đúng một lần. Phần giữ không được vừa trừ lại như một lần bán mới vừa tiếp tục tồn tại. Nếu hàng chưa đủ điều kiện bán lại, kết thúc giữ cũng không đồng nghĩa toàn bộ phần dư trở thành tồn bán được ngay.

### 6.4. Hai nhánh phải dừng thay vì tự điều chỉnh

**Nhánh thiếu B:** A vẫn 1,100 kg nhưng chỉ soạn được một khay B. Tiền sau giảm dòng là 198.000 + 160.000 = 358.000đ, không đủ V50. Với chính sách xét cuối đã nêu, tổng đề nghị mới là 358.000 + 30.000 = **388.000đ**. Dù thấp hơn dự tính và trần, khách chưa cho phép thiếu B. Cửa hàng cần trình bày một khay thiếu, V50 không còn đủ điều kiện và tổng mới để khách chọn; không tự thu 388.000đ rồi báo đơn đủ.

**Nhánh A quá nặng:** Soạn được 1,300 kg A và đủ B. Sau giảm dòng, A 234.000đ, B 320.000đ; đủ V50, tổng là 234.000 + 320.000 − 50.000 + 30.000 = **534.000đ**. Nhánh này vừa vượt 1,150 kg vừa vượt trần 510.000đ. Không thu 510.000đ như một cách “giới hạn tiền” trong khi vẫn giao 1,300 kg; cần soạn lại hoặc chấp thuận mới phù hợp. Cửa hàng chỉ được thay đổi hàng theo lựa chọn thực tế, không sửa số trên bảng kê để che sai lệch.

### 6.5. Sản phẩm bàn giao: bảng chuyển quyết định và bằng chứng

Bộ quy tắc dưới đây dùng **cùng dữ kiện O1**, không cộng các nhánh tiền độc lập ở mục 7 vào một khoản thu. Nhánh chính chọn thu đủ 498.000đ sau bảng kê cuối; sau đó giao đủ rồi xử lý lần trả đầu ở mục 8. Kết quả trong bảng là điều phải nghiệm thu, không phải bằng chứng hệ thống đã thực hiện.

| Quy tắc | Given — dữ kiện trước quyết định | When — sự kiện | Then — đầu ra và bằng chứng cần có |
|---|---|---|---|
| TL-01 — Nhận đúng quyền | Giỏ có A 1,000 kg, B hai khay; khách đã chấp thuận khoảng, thành phần và trần 510.000đ; có đủ tồn hợp lệ | Chấp nhận O1 trong hạn | Lưu đơn giá/giảm dòng đã giữ, bản chấp thuận, một mã giữ 1,150 kg A và hai khay B; ghi tạm tính 480.000đ, chưa ghi đã thu |
| TL-02 — Chốt lượng và tiền | O1 còn quyền; W1 ghi cả bì 1.126 g, bì 26 g; B đủ hai khay | Xác nhận tịnh 1,100 kg và tính bảng kê V2 | Lưu nguồn cân, đơn vị và V2; A/B sau giảm dòng 198.000/320.000đ, V50 19.112/30.888đ, tiền hàng cuối 178.888/289.112đ, phí 30.000đ, tổng 498.000đ; gửi bảng kê trước thu |
| TL-03 — Không nhân lượng | W1 và V2 đã được chấp nhận; 0,050 kg dư đã kết thúc giữ | W1 hoặc yêu cầu đặt cùng mã/cùng nội dung đến lại | Trả cùng O1 và kết quả hiện hành; lượng tính tiền vẫn 1,100 kg, không giữ thêm, không trừ bán lại và không giải phóng thêm phần dư |
| TL-04 — Tiền thật riêng với bảng kê | V2 hợp lệ, chưa có khoản thu thành công trong nhánh chính | Nhận xác nhận thu thành công 498.000đ | Ghi đúng tham chiếu thu cho O1/V2; chuyển trạng thái tiền phù hợp và thực hiện giao theo điều kiện đã chọn. Nếu kết quả chưa rõ, không ghi đã thu đủ và không phát khoản thu thứ hai cho cùng nghĩa vụ |
| TL-05 — Hoàn đúng lượng gốc | Nhánh chính đã thu 498.000đ, giao đủ; hồ sơ RT1 chấp thuận trả 0,250 kg A, chưa có nghĩa vụ khác trên phần đó | Ghi nhận RT1 và lập RF1 | Giữ quyền lượng 0,250 kg cho RT1; lập một nghĩa vụ 40.656đ từ 178.888đ/1,100 kg, liên kết O1/A/gói gốc; B và phí không bị tính lại |
| TL-06 — Kết quả hoàn và đối chiếu | RF1 đang xử lý đúng nghĩa vụ 40.656đ | Xác nhận RF1 thành công rồi nhận lại cùng kết quả | Chỉ một khoản hoàn thành công 40.656đ; A giữ 138.232đ, B 289.112đ, phí 30.000đ; tổng giữ cộng hoàn bằng 498.000đ. Hoàn bổ sung về sau chỉ dùng quyền lũy kế trừ phần đã ghi nhận, kể cả phần đang chờ |

Hồ sơ bàn giao cho phát triển và kiểm thử gồm bảng dữ kiện 6.1, hai bảng tiền dự tính/cuối, TL-01–TL-06, các nhánh từ chối 6.4 và liên kết đo–giữ–bảng kê–thu–trả–hoàn ở mục 10. Khi chạy thử, nhóm kiểm thử ghi mã/phiên bản và số lượng bản ghi thực tế của từng bước; không chỉ chụp tổng cuối vì phân bổ sai có thể bị che bởi tổng đúng.

### 6.6. Vì sao chọn thiết kế này?

1. **Giữ lịch sử ý định và lượng thực hiện riêng:** 1,000 kg giải thích điều khách yêu cầu, 1,150 kg giải thích nghĩa vụ giữ và 1,100 kg giải thích tiền cuối. Ghi đè cả ba bằng một trường sẽ làm mất căn cứ đánh giá dung sai, tồn dư và lượng đủ quyền trả.
2. **Chốt cả phân bổ, không chỉ tổng:** Tổng tăng 18.000đ vẫn đúng nếu chỉ cộng chênh lượng vào A, nhưng V50 của A/B khi ấy sai. Tạo cùng phiên bản V2 cho lượng, ngưỡng và phân bổ bảo vệ được khoản 40.656đ khi trả 0,250 kg A.
3. **Tách quyền lượng, quyền tiền và kết quả tiền:** Khoảng 0,900–1,150 kg không cho quyền thu quá 510.000đ hoặc giao thiếu B. Bảng kê 498.000đ cũng không chứng minh đã thực thu. Mỗi lớp cần điều kiện và dấu vết riêng để không phát sinh thu ngoài chấp thuận.
4. **Giữ quyền hoàn theo lượng lũy kế:** Chia nhiều hồ sơ trả không được tạo thêm phần dư tiền. Liên kết nghĩa vụ đang chờ với lượng gốc vừa chống hoàn hai lần vừa cho phép giải thích vì sao lần cuối nhận đúng phần còn lại.

### 6.7. Ngoại lệ: bằng chứng cân chưa đủ trước khi chốt

Trong nhánh độc lập, W1 chỉ gửi cả bì 1.126 g nhưng chưa xác định được bì. Chưa được suy tịnh bằng 1.126 g, dùng lượng đề nghị thay tạm rồi gắn nhãn cuối, hoặc coi bì bằng không. Giữ trạng thái lượng/tiền chưa xác định, giao việc kiểm tra cho người phụ trách và theo dõi hạn giữ hiện có; thiếu bằng chứng không tự gia hạn quyền tồn hay quyền thu. Sau khi có bì 26 g hợp lệ trong hạn, tạo phiên bản đề nghị mới và chạy lại đầy đủ kiểm tra trước khi chốt. Nếu quyền đã hết hạn, xử lý theo nhánh kết thúc/đề nghị mới; tiền đến muộn không tự cấp lại hàng. Ngoại lệ này khác hai nhánh 6.4: ở đó đã biết lượng nhưng **không đủ quyền**, còn ở đây **chưa đủ dữ kiện** để kết luận.

## 7. Từ bảng kê cuối đến thu tiền, không trộn các trạng thái

### 7.1. Những số tiền cần tách

| Số tiền | Với O1 | Ý nghĩa |
|---|---:|---|
| Dự tính | 480.000đ | Hỗ trợ khách quyết định khi lượng chưa chốt |
| Trần quyền điều chỉnh | 510.000đ | Giới hạn đã đồng ý, không phải khoản chắc chắn thu |
| Bảng kê cuối được chấp nhận | 498.000đ | Nghĩa vụ phải trả cho lượng cuối trong ca |
| Đã ủy quyền, nếu có | Theo bằng chứng riêng | Khả năng giữ quyền thu, không tự là đã thu |
| Đã thực thu | Theo kết quả thanh toán | Căn cứ đối soát tiền thật và giới hạn hoàn |
| Phải hoàn/đang hoàn/đã hoàn | Theo từng nghĩa vụ và kết quả | Không đồng nhất với số tiền giỏ giảm đi |

Nếu chỉ mới giữ quyền thu 510.000đ rồi thực thu 498.000đ, 12.000đ không sử dụng không tự được gọi là một khoản hoàn đã thành công. Việc giải tỏa phần quyền giữ tùy phương thức cần được theo dõi với bằng chứng tương ứng.

Nếu đã thực thu trước 480.000đ, bảng kê 498.000đ tạo chênh phải xử lý 18.000đ, không làm khoản cũ biến thành 498.000đ. Phải có quyền và cách thu thêm phù hợp; nếu thu thêm thất bại, hiển thị đúng còn thiếu và áp chính sách thực hiện đã chốt. Không cố thu thêm từ một nguồn khác khách chưa cho phép.

Nếu đã thực thu 510.000đ trong một nhánh được phép, bảng kê cuối 498.000đ tạo nghĩa vụ hoàn 12.000đ. Chỉ sau kết quả thành công mới ghi đã hoàn; gửi lại yêu cầu không tạo nghĩa vụ thứ hai. Các nhánh phương thức tiền ở đây độc lập, không cộng tiền của chúng vào cùng O1.

### 7.2. Giao từng đợt và COD

Nếu đơn giao nhiều đợt, cần biết lượng lũy kế đã chấp nhận, phần đang chờ và tổng tiền cuối của mỗi phạm vi. Một lần báo giao đợt hai không được tính lại lượng đợt một như hàng mới. Nếu mã giảm phụ thuộc tổng thực hiện cả đơn, cửa hàng phải có chính sách phân bổ trước và điều chỉnh được chấp nhận, tránh hứa giảm ở kiện đầu rồi âm thầm truy thu khi kiện sau thiếu.

Với thu hộ khi giao, bảng kê phải khớp khoản người giao được yêu cầu thu. Khách nhận thiếu tại cửa không cho phép người giao tự lấy đơn giá niêm yết nhân lượng thiếu rồi trừ tùy ý nếu còn giảm giỏ, thuế hoặc phí liên quan. Cần tạo kết quả tiền hợp lệ và yêu cầu thu hộ cập nhật theo quy trình. Số đã yêu cầu thu hộ, đã thu từ khách và đã được chuyển về là các trạng thái khác nhau.

## 8. Trả một phần theo lượng: dùng giao dịch cuối, không dùng giỏ dự tính

### 8.1. Quyền hoàn của dòng A trong O1

O1 đã thu thành công 498.000đ và giao đủ. Dòng A được chấp nhận tính tiền 1,100 kg, thực trả tiền hàng 178.888đ. Sau kiểm tra, cửa hàng chấp thuận hoàn cho 0,250 kg thuộc chính dòng và gói gốc; không hoàn phí giao. Phần lượng chấp thuận là kết quả của hồ sơ trả, không mặc nhiên bằng mọi con số khách tự nhập hoặc toàn bộ trọng lượng bao bì khi gửi lại.

Công thức của ví dụ:

```text
Quyền hoàn lũy kế theo lượng = LàmTròn(Tiền hàng thực trả gốc × Lượng được chấp thuận hoàn lũy kế / Lượng tính tiền gốc)
Nghĩa vụ bổ sung = Quyền hoàn lũy kế mới − Quyền đã được ghi nhận cho các phần lượng trước
```

Với 0,250 kg: 178.888 × 0,250 / 1,100 = 40.656,363…đ, làm tròn thành **40.656đ**. Không dùng 0,250 × 200.000 = 50.000đ; cũng không dùng giá sau giảm dòng 180.000đ/kg mà bỏ phần V50. Sau hoàn thành công, giữ lại tiền hàng A 138.232đ, B 289.112đ, phí giao 30.000đ. Đối chiếu:

```text
40.656 + 138.232 + 289.112 + 30.000 = 498.000đ
```

Giá bán mới của A, lượng đang còn trong giỏ của khách hoặc việc phần giữ lại không đủ ngưỡng V50 không viết lại phân bổ O1, vì ca này đã chốt bảo lưu ưu đãi khi trả sau mua.

### 8.2. Nhiều lần trả và phần dư

Nếu sau lần đầu khách được chấp thuận thêm 0,350 kg, lượng lũy kế là 0,600 kg. Quyền lũy kế bằng làm tròn 178.888 × 0,600 / 1,100 = **97.575đ**. Nghĩa vụ bổ sung là 97.575 − 40.656 = **56.919đ**. Nếu cuối cùng chấp thuận nốt 0,500 kg, phần bổ sung cuối là 178.888 − 97.575 = **81.313đ**. Ba phần cộng đúng 178.888đ.

Không làm tròn từng yêu cầu độc lập rồi bỏ phần dư. Cần lưu lượng lũy kế, phần đã chấp thuận, đang xử lý và kết quả tiền, bảo đảm một phần lượng không được dùng cho hai hồ sơ cùng lúc. Yêu cầu hoàn đang chờ không được xem là quyền trống để lập thêm toàn bộ cùng số tiền. Nếu có điều chỉnh sai cân, bù chênh hoặc khoản hoàn trước khác tác động cùng dòng, phải đối chiếu các nghĩa vụ liên quan trước khi cấp thêm quyền hoàn.

Trả đủ tiền không tự trả lại tồn bán được. Hàng bán cân đã mở gói hoặc cần kiểm tra có vòng đời chất lượng riêng. Việc này chỉ ảnh hưởng tới tính tiền khi một chính sách được xác định rõ, không phải cớ tự sửa lượng giao dịch lịch sử.

## 9. Tranh lượng cuối, gửi lại và phản hồi cân đến muộn

### 9.1. Bảo vệ lượng giữ có cùng đơn vị

Giả sử kho chỉ còn 1,200 kg A bán được và hai khách cùng đặt 1,000 kg với khoảng tới 1,150 kg. Nếu mỗi đơn đều được hứa có thể giao 1,150 kg, không được cấp cả hai quyền giữ như thể còn 2,300 kg. Cửa hàng cần bảo vệ lượng tại điểm chấp nhận có thẩm quyền; bên không được cấp đủ có kết quả không nhận hoặc đề nghị mới theo chính sách, không giữ tiền như đã bảo đảm đủ hàng.

Nếu chọn chỉ giữ lượng đề nghị thay vì cận trên, phải nói rõ phần tăng chưa được bảo đảm và phải xét tồn trước khi chốt lượng cuối. Đó là hợp đồng khác với O1. Không trộn cách giữ của hai hợp đồng để vừa hứa tối đa vừa chỉ dành lượng thấp hơn mà không giải thích.

### 9.2. Gửi lại cùng ý định không tạo thêm lượng và tiền

- Gửi lại yêu cầu đặt O1 cùng mã và cùng nội dung: trả kết quả của O1, không giữ thêm 1,150 kg hoặc tạo một lần thu mới.
- Cùng mã nhưng đổi lượng đề nghị từ 1,000 lên 1,200 kg: nhận diện xung đột nội dung hoặc yêu cầu thay đổi có phiên bản riêng, không coi phần tăng là quyền cũ.
- Kết quả cân gói W1 được gửi lại: vẫn một lần xác nhận 1,100 kg; không cộng thành 2,200 kg.
- Phiên bản cân W1-v2 sửa W1-v1: thay kết quả đề nghị theo quyền sửa có căn cứ, không cộng hai phiên bản. Nếu bảng kê đã chốt/đã thu, dùng đường điều chỉnh riêng thay vì ghi đè lịch sử.
- Kết quả hoàn RF1 đến lặp: không tăng lượng trả hay tổng hoàn thành công lần hai.

### 9.3. Phiên bản mới nhất không chỉ là tin đến sau cùng

Nhân viên có thể sửa lượng từ 1,100 xuống 1,050 kg trước chốt, nhưng thông điệp cũ đến trễ. Trình tự nghiệp vụ và phiên bản được chấp nhận phải quyết định trạng thái, không dùng thời gian nhận tin như bằng chứng duy nhất. Tương tự, phản hồi tổng của giỏ cũ không được hiện thành tổng của giỏ sau khi khách bỏ B.

Tiền đến sau khi quyền giữ đã kết thúc phải được ghi nhận theo thực tế. Không tự sống lại O1, tái giữ lượng đã bán cho người khác hoặc áp một bảng kê mới khách chưa chọn. Theo dõi khoản tiền chưa gắn được với thực hiện hợp lệ và nghĩa vụ xử lý riêng đến kết quả cuối.

## 10. Luồng và hồ sơ bàn giao

```mermaid
flowchart TD
    A["Khách chọn dòng, lượng và quyền điều chỉnh"] --> B["Tính tiền dự tính và trần được phép"]
    B --> C["Chấp nhận yêu cầu và cấp quyền giữ hợp lệ"]
    C --> D["Soạn hàng, ghi gói và lượng tịnh có căn cứ"]
    D --> E{"Lượng và thành phần trong quyền?"}
    E -- "Không" --> F["Đề nghị lựa chọn mới hoặc kết thúc đúng chính sách"]
    E -- "Có" --> G["Tính bảng kê cuối: giá, ngưỡng, phân bổ, phí"]
    G --> H{"Tổng và quyền tiền còn hợp lệ?"}
    H -- "Không" --> F
    H -- "Có" --> I["Chốt một phiên bản bảng kê cuối"]
    I --> J["Thu, thu thêm hoặc hoàn chênh theo bằng chứng"]
    J --> K["Bàn giao và tiếp nhận sai lệch nếu có"]
    K --> L{"Có phần trả được chấp thuận?"}
    L -- "Có" --> M["Tính quyền hoàn từ lượng và tiền gốc"]
    M --> N["Theo dõi kết quả và đối chiếu hoàn lũy kế"]
    L -- "Không" --> O["Kết thúc khi hàng và tiền đã rõ"]
    N --> O
```

Sơ đồ không mặc định mọi phương thức phải thu sau soạn. Nếu thu trước, bước J là đối chiếu với số đã thu và xử lý chênh theo quyền đã có. Không được dùng sơ đồ để bỏ qua điều kiện tiền của phương thức thực tế.

Hồ sơ cần đủ liên kết, không nhất thiết nằm trong một bản ghi duy nhất:

| Nhóm dữ liệu | Nội dung cần lưu | Câu hỏi cần trả lời |
|---|---|---|
| Ý định và chấp thuận | Dòng/chào bán, lượng đề nghị, dung sai, quyền thiếu/thay, trần, phạm vi và thời điểm đồng ý | Khách đã cho phép gì? |
| Quyền giữ | Đơn vị, lượng, mã giữ, hạn và trạng thái kết thúc | Có hứa vượt tồn hoặc giải phóng hai lần không? |
| Đo và soạn | Gói/lô, cả bì, bao bì, tịnh, đơn vị, phiên bản và căn cứ xác nhận | Vì sao dùng lượng cuối này? |
| Giá và bảng kê | Đơn giá/phiên bản, lượng tính tiền, ngưỡng, phân bổ, thuế/phí, tổng cuối và phiên bản giỏ | Tái hiện được tiền từng dòng không? |
| Thanh toán | Nghĩa vụ, nguồn, quyền giữ tiền, lần xử lý và kết quả thực tế | Đã thu thật bao nhiêu, còn xử lý gì? |
| Trả và điều chỉnh | Dòng/gói gốc, lượng đã chấp thuận, tiền lịch sử, nghĩa vụ đang chờ và hoàn lũy kế | Một phần lượng có bị tính hoàn hai lần không? |

Không cần lưu dữ liệu cá nhân hoặc bản chụp thừa chỉ để “đủ log”. Chọn bằng chứng đủ truy nguyên quyết định và được phép truy cập trong vận hành.

## 11. Tiêu chí nghiệm thu có thể quan sát

1. **Gọi đúng đơn vị:** Với hai khay B giá cố định, xác nhận hai khay tạo 320.000đ trước giảm giỏ, không nhân thêm khối lượng hoặc lấy đơn giá/kg của A.
2. **Tịnh khác cả bì:** Với cả bì 1.126 g và bao bì 26 g, dùng 1,100 kg để tính A; bảng kê truy được hai số nguồn.
3. **Cận lượng:** Kiểm thử 0,899; 0,900; 1,150; 1,151 kg cho khoảng của O1. Chỉ hai giá trị ở trong/gồm cận được đi tiếp mà không cần quyền lượng mới.
4. **Tổng cấp đơn:** Các dòng nằm trong dung sai nhưng tổng vượt trần phải dừng tăng thu; không coi kiểm tra từng dòng là đủ.
5. **Phân bổ cuối:** Với O1 thực tế 1,100 kg và đủ B, V50 chia 19.112/30.888đ; tiền hàng 178.888/289.112đ; tổng cuối 498.000đ.
6. **Đúng trạng thái:** Trước xác định lượng, giao diện ghi tạm tính 480.000đ; sau bảng kê được chấp nhận ghi tổng cuối 498.000đ; nhãn đã trả chỉ xuất hiện khi có kết quả tiền phù hợp.
7. **Thiếu thành phần:** Chỉ có một khay B tạo đề nghị 388.000đ và yêu cầu lựa chọn mới theo quyền O1, không tự xác nhận vì tổng thấp hơn trần.
8. **Vượt quyền:** A 1,300 kg và đủ B cho đề nghị 534.000đ; không thu 510.000đ rồi coi hợp lệ, không sửa lượng hiển thị thành 1,150 kg khi hàng thực tế khác.
9. **Giá được giữ:** Bảng giá mới sau nhận O1 không đổi đơn giá đã cam kết của O1; đơn mua mới có thể dùng giá hiện hành theo chính sách riêng.
10. **Giữ tồn cuối:** Hai khách cùng đòi giữ tới 1,150 kg từ tồn 1,200 kg không cùng được bảo đảm đủ phạm vi. Tổng quyền giữ hợp lệ không vượt lượng bán được.
11. **Kết thúc phần dư:** O1 dùng 1,100 kg từ giữ 1,150 kg chỉ giải phóng dư 0,050 kg một lần; gửi lại kết quả soạn không trừ bán hoặc giải phóng thêm.
12. **Gửi lại đặt hàng:** Cùng mã/cùng nội dung nhận lại O1; cùng mã/khác lượng bị nhận diện, không tự cấp thêm quyền.
13. **Phiên bản cân:** W1-v1 đến sau W1-v2 không ghi đè lượng đã được chấp nhận mới hơn; sau chốt dùng hồ sơ điều chỉnh thay vì sửa lịch sử im lặng.
14. **Đối chiếu tiền:** Trong nhánh đã thu trước 480.000đ, bảng kê 498.000đ thể hiện chênh 18.000đ cần xử lý riêng; khi chưa thu thêm không ghi đã thu đủ 498.000đ.
15. **Hoàn theo dòng gốc:** O1 đã thu 498.000đ, chấp thuận trả 0,250 kg A tạo nghĩa vụ 40.656đ, không phải 45.000đ hoặc 50.000đ. B và phí giữ đúng căn cứ ca.
16. **Hoàn lũy kế:** Các phần lượng 0,250; 0,350; 0,500 kg nối tiếp của A cho nghĩa vụ bổ sung 40.656; 56.919; 81.313đ, tổng đúng 178.888đ; phần đang chờ không được cấp trùng cho hồ sơ khác.
17. **Kết quả lặp:** Kết quả hoàn thành công đến hai lần chỉ ghi một khoản thành công; lượng trả và hoàn lũy kế không tăng lần hai.
18. **Tiền đến muộn:** Tiền đến sau kết thúc quyền giữ được ghi nhận và xử lý đến kết quả; không tự phục hồi đơn hoặc lấy lại hàng đã cam kết cho khách khác.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách đặc tả lại |
|---|---|---|
| Dùng lượng đề nghị làm lượng thực nhận | Thu sai khi cân hoặc giao thiếu | Giữ riêng ý định, lượng soạn và lượng được chấp nhận tính tiền |
| Lấy cả bì nhân đơn giá tịnh | Khách trả tiền bao bì ngoài chào bán | Lưu cơ sở cân, trừ bì có căn cứ, kiểm tra đơn vị |
| Gói cố định cũng phải điều chỉnh theo cân | Thêm tiền trái hợp đồng bán | Chọn mô hình định giá trước công thức |
| Dung sai 15% áp cho cả giá và hàng thay thế | Cửa hàng tự đổi thành phần hoặc nguồn bán | Tách dung sai lượng, trần tiền và quyền thay thế |
| Tổng thấp hơn trần thì mọi thay đổi đều được phép | Giao thiếu hoặc mất voucher không được khách chọn | Kiểm tra cả cấp dòng, thành phần và cấp tổng |
| Giữ phân bổ voucher dự tính sau khi lượng đã đổi | Tổng vẫn đúng nhưng hoàn từng dòng sai | Tạo bảng kê cuối nhất quán và lưu phân bổ cuối |
| Tính lại bảng giá lúc nhận kết quả cân | Giá tăng sau nhận đơn bị áp cho giao dịch cũ | Bám thời điểm và phạm vi giữ giá đã công bố |
| Giữ lượng tối đa nhưng trừ tồn lại khi cân | Bán một lần, mất tồn hai lần | Chuyển quyền giữ sang thực hiện và xử lý phần dư đúng một lần |
| Mỗi kết quả cân đến là một lần giao | Lượng, thu tiền hoặc hạn mức bị nhân đôi | Định danh gói/lần cân, dùng phiên bản và chống lặp |
| Hoàn lượng trả nhân giá niêm yết hiện tại | Hoàn vượt hoặc thiếu so với thực trả | Dùng dòng gốc, lượng gốc và phân bổ lịch sử |
| Làm tròn độc lập mỗi lần trả | Trả hết vẫn còn dư hoặc hoàn quá | Tính quyền lũy kế và phần bổ sung, chốt xử lý phần dư |
| Gửi lệnh hoàn là đã hoàn | Khách nhận thông tin sai và có thể phát sinh hoàn trùng | Tách nghĩa vụ, lần xử lý, trạng thái chưa rõ và bằng chứng thành công |

## Bài thực hành

### Bài 1. Chốt bảng kê khi lượng và ngưỡng cùng thay đổi

Một đơn độc lập gồm cá C đặt 0,800 kg, giá đã giữ 250.000đ/kg, không có giảm dòng; hai hộp D giá cố định 150.000đ/hộp. Mã V40 giảm 40.000đ khi tiền hàng từ 480.000đ, xét theo lượng cuối, phân bổ theo tiền hàng. Phí 20.000đ, giá đã gồm thuế theo giả định, không có khoản khác. Khách cho phép cá 0,700–0,900 kg, không đổi thành phần, trần tổng 510.000đ. Tiền làm tròn đến 1đ, chia dư theo phần lẻ lớn nhất.

1. Tính tổng dự tính với cá 0,800 kg.
2. Khi cá tịnh 0,900 kg và đủ hai D, tính phân bổ V40, tiền cuối từng dòng và tổng; kết quả có trong quyền không?
3. Trong nhánh độc lập, cá tịnh 0,700 kg và đủ D. Mã còn đủ điều kiện không, tổng là bao nhiêu? Có thể tiếp tục theo quyền đã nêu không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. C 200.000đ, D 300.000đ, tổng cơ sở 500.000đ; đủ V40, tổng dự tính 500.000 − 40.000 + 20.000 = 480.000đ.
2. C 225.000đ, D 300.000đ, cơ sở 525.000đ. Phân bổ chính xác C 17.142,857…đ, D 22.857,142…đ. Sau chia dư: C 17.143đ, D 22.857đ; tiền cuối C 207.857đ, D 277.143đ. Tổng 505.000đ. Lượng nằm tại cận trên được phép, thành phần đủ và tổng không vượt 510.000đ, nên đủ các điều kiện đã nêu để tiếp tục theo cơ chế đồng ý từ trước.
3. C 175.000đ, D 300.000đ, cơ sở 475.000đ dưới 480.000đ; không đủ V40, tổng 495.000đ. Dù cá nhẹ hơn, tổng cao hơn dự tính do mất mã. Trong dữ kiện này khách đã đồng ý xét mã trên lượng cuối và khoảng lượng, trần, thành phần đều hợp lệ, nên có thể tiếp tục theo cơ chế đó, nhưng bảng kê phải thể hiện rõ không đủ ngưỡng và tổng cuối. Nếu giao diện hứa giữ V40 hoặc không có chấp thuận xét cuối như đề, không được dùng lời giải này để tự thu 495.000đ.

</details>

### Bài 2. Trả nhiều phần của cùng dòng bán cân

Dòng E đã giao và được chấp nhận 0,750 kg, tiền hàng thực trả sau mọi ưu đãi là 101.000đ. Cả đơn đã thu đủ; phí không hoàn trong bài. Chính sách bảo lưu ưu đãi lịch sử và tính quyền hoàn lũy kế theo tỷ lệ lượng, làm tròn gần nhất đến 1đ. Chưa có bù chênh hay hoàn khác. Ba phần lượng được chấp thuận trả nối tiếp là 0,200; 0,250; 0,300 kg.

1. Tính nghĩa vụ bổ sung của từng lần và tổng.
2. Giá hiện hành E tăng lên 160.000đ/kg trước lần trả thứ hai có tác động gì?
3. Kết quả tiền lần một chưa rõ mà cùng hồ sơ được gửi lại thì có tạo một quyền hoàn mới không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Lần một: làm tròn 101.000 × 0,200 / 0,750 = 26.933đ. Lũy kế sau lần hai 0,450 kg cho đúng 60.600đ, nên phần bổ sung 33.667đ. Lần cuối hoàn phần còn lại 101.000 − 60.600 = 40.400đ. Tổng 26.933 + 33.667 + 40.400 = 101.000đ, lượng đúng 0,750 kg.
2. Không đổi quyền hoàn của E đã giao. Lời giải dùng lượng gốc 0,750 kg và tiền thực trả gốc 101.000đ, không giá hiện hành hay đơn giá trước ưu đãi.
3. Không. Nghĩa vụ và phần lượng đã được ghi nhận đang chiếm quyền của hồ sơ đó. Tra cứu/đối soát lần xử lý hiện có; chỉ ghi đã hoàn sau kết quả phù hợp. Không phát một khoản hoàn khác chỉ vì phản hồi cũ chưa rõ.

</details>

### Bài 3. Thiết kế bằng chứng cho lượng cuối và yêu cầu lặp

Kho chỉ còn 1,250 kg F bán được. Hai khách K1, K2 cùng đề nghị 1,000 kg, mỗi người cho phép 0,950–1,100 kg. Cửa hàng chọn bảo đảm cận trên bằng giữ 1,100 kg tại chấp nhận. Giá F đã giữ 200.000đ/kg; không giảm, không thuế/phí tách riêng trong bài. K1 được chấp nhận trước, soạn tịnh 1,050 kg; trần tiền khách đồng ý là 220.000đ. K2 chưa có kết quả chấp nhận. Nhân viên gửi cùng kết quả cân W1 hai lần. Trong một nhánh lỗi độc lập, quyền K1 đã kết thúc trước khi nhận tiền nhưng sau đó tiền 210.000đ mới đến.

1. Nêu kết quả tiền của K1 và lượng giữ dư cần kết thúc khi soạn hợp lệ.
2. K2 có thể đồng thời được bảo đảm 1,100 kg không? Sau khi K1 chốt 1,050 kg, số lượng còn lại có đủ bảo đảm khoảng của K2 không?
3. Viết ba tiêu chí Given–When–Then cho gửi lại đặt hàng, gửi lại W1 và tiền đến muộn.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Tiền cuối 1,050 × 200.000 = 210.000đ, trong trần và khoảng lượng. Phần giữ dư 1,100 − 1,050 = 0,050 kg được kết thúc đúng một lần, không gọi đó là một lượng bán hoặc một khoản hoàn tự động.
2. Không. Hai cận trên cần 2,200 kg, vượt tồn 1,250 kg. Sau K1 thực hiện 1,050 kg, chỉ còn 0,200 kg bán được nếu không có thay đổi khác, vẫn dưới cận thấp 0,950 kg và mức bảo đảm 1,100 kg của K2. Không nhận K2 như đủ quyền; chỉ có thể đề nghị một lựa chọn mới nếu phù hợp và được khách chọn.
3. Ví dụ: **Cho** K1 đã nhận mã O-F với nội dung ban đầu, **khi** nhận lại cùng mã/cùng nội dung, **thì** trả đúng O-F và không giữ thêm/thu thêm. **Cho** W1 đã xác nhận 1,050 kg cho O-F, **khi** W1 lặp, **thì** lượng vẫn 1,050 kg, tiền vẫn 210.000đ và phần dư không được giải phóng thêm. **Cho** nhánh quyền K1 đã kết thúc, **khi** xác nhận tiền 210.000đ đến muộn, **thì** ghi một khoản tiền thực tế, không tự phục hồi đơn/giữ tồn và mở nghĩa vụ xử lý tiền theo chính sách; kết quả hoàn chỉ ghi sau bằng chứng, không nhân đôi khi sự kiện lặp.

</details>

### Bài 4. Thiết kế bảng kê khi đủ trần nhưng thiếu quyền lượng

Một đơn độc lập có G là cá bán cân của S1, đề nghị 1,000 kg, đơn giá đã giữ 240.000đ/kg; H là hai hộp giá cố định 200.000đ/hộp. Không có giảm dòng, giá đã gồm thuế giả định. Khách cho phép G 0,900–1,100 kg, gồm cận; H phải đủ hai hộp, không thay hàng. Trần tổng 620.000đ, phí cố định 20.000đ. V60 giảm 60.000đ khi tổng tiền hàng cuối từ 600.000đ, cả hai dòng đóng góp và được phân bổ. Khách đã đồng ý xét mã theo lượng cuối. Phân bổ theo tỷ trọng tiền hàng, phần lẻ lớn nhất, đồng hạng G trước H; tiền làm tròn gần nhất tới 1đ, đúng nửa làm tròn lên. Không có nguồn tiền, phí hoặc khoản điều chỉnh khác.

W2-v2 được chấp nhận trước chốt, ghi cả bì 940 g, bì 40 g, H đủ hai hộp. Sau đó W2-v1 cũ có tịnh 0,950 kg đến trễ. Bảng kê theo W2-v2 đã được chốt, thực thu đủ và giao đủ. Cửa hàng sau đó chấp thuận trả 0,300 kg G thuộc gói gốc; giữ ưu đãi của phần còn lại, không hoàn phí, chưa có nghĩa vụ hoàn trước đó.

1. Tính lượng tịnh hợp lệ, tổng dự tính ban đầu và bảng kê cuối theo W2-v2; nêu phân bổ V60 và tiền cuối từng dòng.
2. Trong nhánh độc lập chưa chốt, G tịnh 0,800 kg và H vẫn đủ. Tính tổng đề nghị, kiểm tra trần và giải thích có được tự thu không.
3. Viết kết quả quan sát khi W2-v1 đến muộn và khi gửi lại W2-v2; nêu dữ kiện cần đối chiếu để không biến lần cân thành giao thêm.
4. Tính nghĩa vụ hoàn 0,300 kg G của nhánh đã giao. Nếu giá mới 260.000đ/kg và kết quả RF-G đang chưa rõ, có được đổi số tiền hoặc phát khoản hoàn mới khi khách gửi lại không?

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Tịnh 940 − 40 = 900 g = 0,900 kg, nằm tại cận dưới. Dự tính: G 240.000đ, H 400.000đ, đủ V60; tổng 640.000 − 60.000 + 20.000 = 600.000đ. Bảng kê cuối: G 216.000đ, H 400.000đ, cơ sở 616.000đ vẫn đủ mã. Hai phần giảm chính xác là 21.038,961…đ và 38.961,038…đ; sau lấy phần nguyên còn 1đ giao G. Giảm G/H 21.039/38.961đ, tiền cuối 194.961/361.039đ; tổng 576.000đ, trong trần và thành phần hợp lệ. Tất cả số cuối phải thuộc cùng phiên bản, không lấy phân bổ của bản dự tính ghép vào.
2. G 192.000đ, H 400.000đ, cơ sở 592.000đ không đủ V60; đề nghị 612.000đ, dưới trần 620.000đ nhưng G dưới cận 0,900 kg. Không tự thu; phải soạn lại hoặc lấy lựa chọn mới hợp lệ. Tổng thấp hơn trần không thay thế chấp thuận về lượng, dù cùng phép tính cho thấy tiền tăng so với nhánh 0,900 kg.
3. W2-v1 không ghi đè v2 đã được chấp nhận; W2-v2 lặp không cộng thêm 0,900 kg, tạo V3 giả hoặc thu lại. Đối chiếu đơn/dòng/chào bán, gói, mã lần cân, quan hệ phiên bản, quyền sửa và mốc chốt; cùng gói có phiên bản khác không phải hai gói giao. Sau chốt, sửa đo có căn cứ cần hồ sơ điều chỉnh riêng thay vì sửa im lặng bảng kê đã thu.
4. Quyền tiền hàng 194.961 × 0,300 / 0,900 = 64.987đ. G giữ 129.974đ, H 361.039đ, phí 20.000đ; 64.987 + 129.974 + 361.039 + 20.000 = 576.000đ. Không dùng 260.000đ/kg hoặc chạy lại ngưỡng vì quyền sau mua bám lịch sử. RF-G chưa rõ vẫn chiếm quyền lượng/tiền của cùng hồ sơ; tra cứu và đối soát tham chiếu hiện có, không cấp thêm nghĩa vụ cho cùng 0,300 kg. Chỉ ghi đã hoàn khi có kết quả thực tế phù hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trường “số lượng” không đủ cho dòng bán cân, dù mọi lượng đều quy về kg?
2. Khối lượng đúng dung sai và tổng dưới trần đã đủ để tự giao một khay thay cho hai khay khách chọn chưa?
3. Tại sao bảng kê cuối phải tính lại phân bổ mã thay vì chỉ cộng tiền chênh lượng vào dòng đã giảm ở bản dự tính?
4. Giữ quyền thu 510.000đ rồi thu 498.000đ khác gì đã thu 510.000đ rồi hoàn 12.000đ?
5. Vì sao sự kiện cân có phiên bản cao hơn vẫn cần kiểm tra quyền sửa và mốc chốt, không chỉ thay số trên đơn?
6. Điều gì ngăn ba lần trả một phần làm hoàn vượt thực trả của dòng, nhất là khi một khoản hoàn đang chưa rõ kết quả?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lượng đề nghị biểu diễn ý định, lượng giữ bảo vệ cam kết, lượng tịnh được chấp nhận tạo tiền và lượng trả tạo quyền hoàn. Cùng đơn vị không làm chúng cùng ý nghĩa; cần bảo toàn từng mốc và mối liên kết để đối chiếu tồn/tiền.
2. Chưa. Quyền thiếu hoặc thay thành phần độc lập với dung sai của dòng khác và giới hạn tổng; phải theo lựa chọn đã được chấp thuận hoặc xin lựa chọn mới. Khách có thể cần đủ hai khay dù giá một khay rẻ hơn.
3. Lượng mới làm đổi tỷ trọng, có thể cả quyền đạt ngưỡng và phí. Tổng đúng không chứng minh tiền của từng dòng đúng; phân bổ cuối nhất quán là căn cứ trả một phần về sau, như V50 của O1 chuyển thành 19.112/30.888đ.
4. Nhánh thứ nhất mới có 498.000đ thực thu; 12.000đ là phần quyền thu không sử dụng cần theo dõi giải tỏa theo phương thức, không phải khoản hoàn đã thu. Nhánh thứ hai có 510.000đ thực thu và một nghĩa vụ hoàn 12.000đ phải theo dõi tới kết quả.
5. Phiên bản giúp xác định quan hệ cập nhật nhưng không tự cấp quyền sửa một bảng kê đã chấp nhận hoặc đã thu. Trước chốt cần nguồn đo hợp lệ và đủ quyền; sau chốt cần hồ sơ điều chỉnh có căn cứ để không viết lại lịch sử tiền.
6. Tính quyền lũy kế từ lượng/tiền gốc rồi trừ mọi phần quyền đã ghi nhận, đồng thời khóa cùng phần lượng cho các hồ sơ đang xử lý. Chống lặp theo nghĩa vụ và kết quả thực tế bảo đảm timeout không trở thành một quyền hoàn mới; lần cuối dùng đúng phần tiền còn lại.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng chốt mô hình định giá, chào bán, đơn vị đề nghị/giữ/đo/tính tiền/trả và hệ số đổi có kiểm thử đối chứng.
- [ ] Khối lượng tịnh truy được cả bì, bì và nguồn xác nhận; dữ kiện thiếu/âm/sai đơn vị không bị âm thầm chấp nhận.
- [ ] Khoảng lượng có dấu bằng, độ phân giải và ca sát cận; kiểm riêng trần tiền, quyền thiếu/thay và thời hạn.
- [ ] Thông điệp tách tạm tính, trần điều chỉnh, bảng kê cuối, đã thu và đang/đã hoàn theo đúng bằng chứng.
- [ ] Giá và bậc lượng xác định đúng mốc đã cam kết; thay lượng không tự áp giá hiện hành ngoài quyền.
- [ ] Bảng kê cuối xét ngưỡng đúng cơ sở, lưu phân bổ tới dòng/lượng, quy tắc phần dư và tổng đối chiếu được.
- [ ] Nhánh thiếu một thành phần, vượt dung sai hoặc vượt trần dừng đúng hành động; tổng thấp không thay chấp thuận mới.
- [ ] Tranh lượng cuối không cấp tổng giữ vượt tồn; chuyển sang thực hiện và kết thúc phần dư đúng một lần.
- [ ] Gửi lại cùng ý định hoặc kết quả cân không tăng lượng/thu; phiên bản cũ không ghi đè bản đã chấp nhận và sửa sau chốt có hồ sơ riêng.
- [ ] Chênh tiền với ủy quyền, thu trước hoặc COD có số nguồn, quyền xử lý và kết quả riêng; tiền đến muộn không tự phục hồi hàng.
- [ ] Trả nối tiếp bảo toàn lượng gốc, thực trả và phần dư; nghĩa vụ đang chờ được trừ khỏi quyền còn cấp để không hoàn trùng.
- [ ] Bộ bằng chứng liên kết giỏ/đơn, chấp thuận, giữ, gói/cân, bảng kê, thu và hoàn; dữ liệu cá nhân thừa không được thu gom chỉ để đủ nhật ký.

## Kết luận

Tiền phải trả cho hàng bán cân hoặc giao theo lượng thực tế không chỉ là thay một ô số lượng rồi nhân giá. Cần một hợp đồng về đơn vị, lượng có thẩm quyền, dung sai, thành phần, trần tiền và thời điểm giá được giữ; một bảng kê cuối có ngưỡng và phân bổ nhất quán; cùng đường xử lý chênh tiền có bằng chứng. Sau mua, quyền hoàn phải quay về đúng dòng, lượng và thực trả lịch sử. Khi những lớp này tách rõ, cửa hàng có thể giải thích sự khác biệt giữa tiền dự tính và tiền cuối mà không bán vượt lượng cuối, thu trùng khi gửi lại hoặc làm sai quyền lợi của một phần đơn.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm và khả năng của nền tảng, không biến các dung sai, mức giữ tồn hay công thức phân bổ giả định trong bài thành mặc định sản phẩm hoặc quy định pháp luật.

1. [Shopify Help Center — Displaying unit prices for products](https://help.shopify.com/en/manual/products/details/product-pricing/unit-pricing). Tra cứu đơn vị đo và giá trên đơn vị; phân biệt thông tin so sánh đơn vị với hợp đồng tính tiền lượng thực tế của bài.
2. [Shopify Help Center — Editing orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders). Đối chiếu thay đổi sản phẩm, lượng và tổng đơn với bước xử lý chênh tiền; sửa đơn không tự chứng minh đã thu thêm hoặc hoàn xong.
3. [Stripe API Reference — Capture a PaymentIntent](https://docs.stripe.com/api/payment_intents/capture?lang=go). Tra cứu số tiền thực thu từ quyền ủy quyền và các giới hạn theo phương thức khi thiết kế nhánh bảng kê cuối khác số dự tính.
4. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Đối chiếu thao tác hoàn toàn bộ hoặc một phần và theo dõi khoản tiền; công thức hoàn theo lượng lũy kế trong bài vẫn là chính sách giả định cần đặc tả riêng.
