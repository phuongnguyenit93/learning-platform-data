# Cặp tiền, chiều mua bán và loại tỷ giá sử dụng

Trong nghiệp vụ ngoại hối, tỷ giá cho biết cần bao nhiêu đơn vị đồng tiền định giá để đổi lấy một đơn vị đồng tiền cơ sở. Muốn chọn đúng tỷ giá, ngân hàng phải xác định cặp tiền, chiều giao dịch theo góc nhìn của ngân hàng, loại giao dịch, kênh thực hiện, thời điểm hiệu lực và ngày giá trị. Cùng một cặp tiền có thể có giá ngân hàng mua và giá ngân hàng bán khác nhau; không được lấy một con số tỷ giá chung cho cả hai chiều.

Ví dụ cặp USD/VND có tỷ giá 25.000 VND cho 1 USD. Nếu khách hàng bán USD cho ngân hàng, ngân hàng đang mua USD và áp dụng giá mua USD của ngân hàng. Nếu khách hàng mua USD từ ngân hàng, ngân hàng đang bán USD và áp dụng giá bán USD của ngân hàng. Hai chiều này thường có mức giá khác nhau để phản ánh chênh lệch mua bán, chi phí và rủi ro ngoại hối.

Một giao dịch ngoại tệ phải xác định được: khách hàng giao đồng tiền nào, nhận đồng tiền nào, số tiền gốc, tỷ giá áp dụng, phí, số tiền ròng được ghi Có hoặc ghi Nợ, ngày giao dịch, ngày giá trị và tài khoản chịu ảnh hưởng. Nếu thiếu một trong các yếu tố đó, ngân hàng có thể ghi đúng một con số nhưng vẫn hạch toán sai chiều hoặc sai số dư.

## 1. Cấu trúc một cặp tiền

Một cặp tiền được viết theo thứ tự hai đồng tiền, ví dụ USD/VND, EUR/USD hoặc USD/JPY. Đồng tiền đứng trước là **đồng tiền cơ sở (base currency)**; đồng tiền đứng sau là **đồng tiền định giá (quote currency)**.

Tỷ giá USD/VND = 25.000 có nghĩa là:

\[
1\ \text{USD} = 25.000\ \text{VND}
\]

Tức là một đơn vị USD được định giá bằng 25.000 đơn vị VND. Số tiền ở đồng tiền cơ sở nhân với tỷ giá sẽ ra số tiền ở đồng tiền định giá:

\[
\text{Số tiền VND} = \text{Số tiền USD} \times \text{Tỷ giá USD/VND}
\]

Ví dụ 1.000 USD × 25.000 = 25.000.000 VND.

### Các thành phần của cặp tiền

| Thành phần | Ví dụ USD/VND | Ý nghĩa |
|---|---|---|
| Đồng tiền cơ sở | USD | Đồng tiền được quy đổi theo một đơn vị |
| Đồng tiền định giá | VND | Đồng tiền dùng để biểu thị giá của một đơn vị cơ sở |
| Tỷ giá | 25.000 | Số VND tương ứng với 1 USD |
| Số tiền cơ sở | 1.000 USD | Số tiền khách hàng giao hoặc nhận ở đồng tiền cơ sở |
| Số tiền định giá | 25.000.000 VND | Giá trị tương ứng theo tỷ giá |

### Đảo chiều cặp tiền

Nếu USD/VND = 25.000 thì tỷ giá nghịch đảo VND/USD xấp xỉ:

\[
\text{VND/USD} = \frac{1}{25.000} = 0,00004
\]

Hai cách biểu diễn mô tả cùng quan hệ quy đổi nhưng chiều tính toán khác nhau. Khi đảo cặp tiền, phải đảo cả cách hiểu đơn vị và chiều mua/bán. Không được giữ nguyên nhãn “mua” hoặc “bán” sau khi đảo cặp mà không xác định lại ngân hàng đang mua đồng tiền cơ sở nào.

### Số chữ số thập phân

Số chữ số hiển thị phụ thuộc cặp tiền, quy ước thị trường, sản phẩm và kênh. Một số cặp có thể được báo giá đến nhiều chữ số thập phân, trong khi số tiền thanh toán cuối được làm tròn theo quy tắc của đồng tiền và hệ thống. Không tự làm tròn tỷ giá trước khi tính tiền nếu quy định yêu cầu giữ độ chính xác cao hơn.

## 2. Chiều mua và chiều bán theo góc nhìn ngân hàng

Từ “mua” và “bán” phải luôn gắn với chủ thể. Trong bảng tỷ giá niêm yết của ngân hàng, mua thường là ngân hàng mua đồng tiền cơ sở từ khách hàng; bán là ngân hàng bán đồng tiền cơ sở cho khách hàng.

| Tình huống | Hành động của khách hàng | Hành động của ngân hàng | Chiều tỷ giá thường áp dụng |
|---|---|---|---|
| Khách hàng bán USD | Giao USD, nhận VND | Ngân hàng mua USD | Giá mua USD của ngân hàng (bid) |
| Khách hàng mua USD | Giao VND, nhận USD | Ngân hàng bán USD | Giá bán USD của ngân hàng (ask/offer) |
| Khách hàng bán EUR | Giao EUR, nhận USD hoặc VND | Ngân hàng mua EUR | Giá mua EUR của ngân hàng cho cặp tương ứng |
| Khách hàng mua EUR | Giao USD hoặc VND, nhận EUR | Ngân hàng bán EUR | Giá bán EUR của ngân hàng cho cặp tương ứng |

Không xác định chiều mua/bán theo việc tài khoản khách hàng bị Nợ hay Có. Chiều phải được xác định theo đồng tiền cơ sở và việc ngân hàng mua hay bán đồng tiền đó.

### Ví dụ USD/VND

Giả sử ngân hàng niêm yết:

- Giá mua USD: 24.900 VND/USD.
- Giá bán USD: 25.100 VND/USD.

Khách hàng có 1.000 USD và muốn đổi sang VND. Khách hàng bán USD, ngân hàng mua USD:

\[
1.000 \times 24.900 = 24.900.000\ \text{VND}
\]

Khách hàng nhận 24.900.000 VND trước phí.

Nếu khách hàng muốn mua 1.000 USD, ngân hàng bán USD:

\[
1.000 \times 25.100 = 25.100.000\ \text{VND}
\]

Khách hàng phải giao 25.100.000 VND trước phí.

### Vì sao giá mua và giá bán khác nhau?

Khoảng cách giữa giá bán và giá mua gọi là chênh lệch mua bán (spread). Spread có thể phản ánh thanh khoản, biến động thị trường, chi phí giao dịch, chi phí vốn, rủi ro tồn kho ngoại tệ, quy mô giao dịch và phân khúc khách hàng. Spread không phải là phí giao dịch; phí có thể được thu riêng theo biểu phí.

Với ví dụ trên:

\[
\text{Spread} = 25.100 - 24.900 = 200\ \text{VND/USD}
\]

Tỷ giá giữa (mid-rate) minh họa là 25.000 VND/USD. Đây chỉ là điểm giữa của giá mua và giá bán, không mặc nhiên là giá ngân hàng cam kết giao dịch với khách hàng.

## 3. Bid, ask và mid-rate

### Bid – giá ngân hàng mua đồng tiền cơ sở

Bid là mức giá ngân hàng sẵn sàng trả bằng đồng tiền định giá để mua một đơn vị đồng tiền cơ sở. Với USD/VND bid = 24.900, ngân hàng mua 1 USD và trả 24.900 VND theo điều kiện báo giá.

### Ask/offer – giá ngân hàng bán đồng tiền cơ sở

Ask hoặc offer là mức giá khách hàng phải trả bằng đồng tiền định giá để mua một đơn vị đồng tiền cơ sở từ ngân hàng. Với USD/VND ask = 25.100, khách hàng trả 25.100 VND để mua 1 USD.

### Mid-rate – tỷ giá giữa

Mid-rate thường là điểm giữa bid và ask hoặc mức tham chiếu tính toán từ thị trường. Mid-rate có thể dùng để tham khảo, định giá nội bộ hoặc tính chênh lệch, tùy chính sách. Chỉ dùng làm tỷ giá giao dịch khi sản phẩm hoặc thỏa thuận ghi rõ.

| Loại giá | Góc nhìn USD/VND | Công dụng điển hình |
|---|---|---|
| Bid | Ngân hàng mua USD | Khách hàng bán USD cho ngân hàng |
| Ask/offer | Ngân hàng bán USD | Khách hàng mua USD từ ngân hàng |
| Mid | Điểm giữa hai chiều | Tham khảo/định giá nội bộ nếu được phép |

### Quy tắc không nhầm chiều

Khi khách hàng giao đồng tiền cơ sở cho ngân hàng, ngân hàng mua đồng tiền đó và thường áp dụng bid. Khi khách hàng nhận đồng tiền cơ sở từ ngân hàng, ngân hàng bán đồng tiền đó và thường áp dụng ask. Nếu giao dịch được báo theo cặp nghịch đảo, phải quy đổi đúng chiều trước khi chọn bid/ask.

## 4. Các loại tỷ giá ngân hàng thường sử dụng

Không có một tỷ giá duy nhất dùng cho mọi giao dịch. Ngân hàng có thể quản lý nhiều bảng giá theo mục đích, kênh, loại tiền, khách hàng và thời điểm.

| Loại tỷ giá | Mục đích | Điểm cần kiểm tra |
|---|---|---|
| Tỷ giá mua chuyển khoản | Ngân hàng mua ngoại tệ được chuyển qua tài khoản | Đồng tiền, chiều mua, kênh chuyển khoản, thời điểm |
| Tỷ giá mua tiền mặt | Ngân hàng mua ngoại tệ dưới dạng tiền mặt | Loại tiền, mệnh giá, tình trạng tiền, chi phí kiểm đếm/vận chuyển |
| Tỷ giá bán chuyển khoản | Ngân hàng bán ngoại tệ và chuyển vào tài khoản người nhận | Nguồn ngoại tệ, tài khoản nhận, phí và ngày giá trị |
| Tỷ giá bán tiền mặt | Ngân hàng giao ngoại tệ tiền mặt cho khách hàng | Tồn quỹ, mệnh giá, hạn mức tiền mặt và phí |
| Tỷ giá giao ngay (spot) | Giao dịch mua bán ngoại tệ với ngày giá trị giao ngay theo quy ước | Ngày giao dịch, lịch làm việc, ngày giá trị |
| Tỷ giá kỳ hạn (forward) | Khóa tỷ giá cho việc mua/bán ngoại tệ vào ngày tương lai | Ngày đáo hạn, số tiền, tỷ giá kỳ hạn và điều kiện giao nhận |
| Tỷ giá hoán đổi (swap) | Kết hợp mua/bán cùng cặp tiền ở hai ngày giá trị khác nhau | Hai chân giao dịch, ngày giá trị và điểm swap |
| Tỷ giá tham chiếu/niêm yết | Cung cấp thông tin thị trường hoặc mức giá công bố | Có phải giá thực hiện hay chỉ để tham khảo |
| Tỷ giá thỏa thuận | Giá riêng được ngân hàng và khách hàng xác nhận | Người có quyền báo giá, phê duyệt biên độ, hiệu lực báo giá |
| Tỷ giá hạch toán/kế toán | Quy đổi số liệu phục vụ ghi sổ, báo cáo hoặc đánh giá lại | Mục đích kế toán, ngày áp dụng, quy tắc đánh giá |

### Tỷ giá mua tiền mặt và chuyển khoản

Ngân hàng có thể niêm yết giá mua tiền mặt khác giá mua chuyển khoản. Tiền mặt có thể phát sinh chi phí xử lý, kiểm đếm, vận chuyển, bảo quản, rủi ro tiền giả hoặc khó thanh khoản theo mệnh giá. Tiền chuyển khoản có thể có đặc điểm thanh toán và chi phí khác.

Không mặc định giá mua tiền mặt luôn cao hơn hoặc thấp hơn giá mua chuyển khoản cho mọi cặp tiền và thời điểm. Phải tra đúng bảng giá được công bố cho loại giao dịch.

### Tỷ giá bán tiền mặt và chuyển khoản

Khi ngân hàng giao ngoại tệ tiền mặt, giá có thể khác giá bán ngoại tệ chuyển khoản. Cần kiểm tra ngân hàng có đủ tiền mặt và mệnh giá hay không; việc báo giá không tự bảo đảm có sẵn tiền để giao. Nếu khách hàng mua ngoại tệ chuyển vào tài khoản hoặc chuyển ra nước ngoài, áp dụng loại giá theo sản phẩm và phương thức thanh toán.

### Tỷ giá giao ngay

Giao dịch spot là giao dịch mua bán ngoại tệ với ngày giá trị được xác định theo quy ước thị trường/sản phẩm. Ngày giá trị không nhất thiết trùng ngày khách hàng đặt lệnh. Lịch ngày làm việc của hai đồng tiền, ngày nghỉ tại các trung tâm thanh toán và giờ cut-off có thể ảnh hưởng ngày giao nhận.

Không tự mặc định mọi giao dịch spot đều thanh toán T+2. Ngày giá trị phải lấy từ quy ước của cặp tiền, sản phẩm và thỏa thuận cụ thể.

### Tỷ giá kỳ hạn

Forward cho phép hai bên thỏa thuận hôm nay về tỷ giá mua/bán ngoại tệ tại ngày giá trị trong tương lai. Tỷ giá kỳ hạn được hình thành từ tỷ giá giao ngay và các yếu tố kỳ hạn như chênh lệch lãi suất/điểm kỳ hạn theo quy ước thị trường. Tỷ giá forward không đơn giản là lấy tỷ giá spot hiện tại áp dụng lại vào ngày đáo hạn.

Khi khách hàng ký hợp đồng forward, ngân hàng phải lưu số tiền, cặp tiền, chiều mua/bán, tỷ giá đã chốt, ngày giá trị, tài khoản giao nhận, điều kiện ký quỹ/tài sản bảo đảm nếu có, quyền sửa/hủy và nghĩa vụ khi đáo hạn.

### Tỷ giá hoán đổi

FX swap gồm hai giao dịch ngược chiều trên cùng cặp tiền nhưng khác ngày giá trị, thường là một chân gần và một chân xa. Cần quản lý riêng số tiền, tỷ giá và ngày giá trị của từng chân. Không chỉ lưu một tỷ giá duy nhất cho cả hợp đồng.

### Tỷ giá tham chiếu và tỷ giá thực hiện

Tỷ giá tham chiếu hoặc tỷ giá niêm yết có thể được cập nhật liên tục và phục vụ tra cứu. Tỷ giá thực hiện là giá mà ngân hàng thực sự chấp nhận cho giao dịch cụ thể. Một báo giá chỉ có giá trị thực hiện khi nêu rõ cặp tiền, chiều, số tiền, thời hạn, ngày giá trị, phí và điều kiện chấp nhận.

### Tỷ giá hạch toán

Tỷ giá hạch toán phục vụ quy đổi giá trị ngoại tệ sang đồng tiền chức năng để ghi sổ hoặc báo cáo theo chính sách kế toán. Tỷ giá này có thể khác tỷ giá khách hàng đã giao dịch. Không dùng tỷ giá hạch toán để tính số tiền khách hàng phải trả hoặc được nhận nếu sản phẩm không quy định.

## 5. Chọn đúng loại tỷ giá cho từng nghiệp vụ

Tỷ giá phải được chọn theo bản chất giao dịch, không chỉ theo cặp tiền.

| Nghiệp vụ | Câu hỏi cần xác định | Tỷ giá cần xem xét |
|---|---|---|
| Khách hàng đổi USD tiền mặt sang VND | Ngân hàng mua USD tiền mặt hay mua chuyển khoản? | Bid tiền mặt hoặc loại giá được niêm yết cho giao dịch |
| Khách hàng bán USD từ tài khoản ngoại tệ để nhận VND | Ngân hàng mua USD qua chuyển khoản? | Bid chuyển khoản |
| Khách hàng mua USD tiền mặt bằng VND | Ngân hàng giao USD tiền mặt? | Ask tiền mặt |
| Khách hàng mua USD chuyển vào tài khoản | Ngân hàng bán USD chuyển khoản? | Ask chuyển khoản |
| Thanh toán quốc tế bằng ngoại tệ | Ngày giá trị, phí, bên chịu phí và nguồn tiền là gì? | Giá giao dịch chuyển khoản/spot theo sản phẩm |
| Hợp đồng mua bán ngoại tệ tương lai | Ngày giao nhận và số tiền đã cam kết? | Giá forward đã thỏa thuận |
| Báo cáo số dư ngoại tệ | Cần quy đổi theo mục đích báo cáo nào? | Tỷ giá kế toán/đánh giá lại theo chính sách |
| Tính giá trị tham khảo | Chưa có giao dịch cam kết? | Mid/reference, ghi rõ không phải giá thực hiện |

### Ví dụ chọn sai loại tỷ giá

Khách hàng mang 2.000 USD tiền mặt đến bán. Nhân viên dùng tỷ giá mua chuyển khoản 24.950 VND/USD trong khi bảng giá mua tiền mặt tại thời điểm đó là 24.900 VND/USD. Nếu áp dụng sai bảng, khách hàng được ghi Có nhiều hơn 100.000 VND:

\[
2.000 \times (24.950 - 24.900) = 100.000\ \text{VND}
\]

Sai lệch không nằm ở phép nhân mà ở việc chọn sai loại tỷ giá. Chứng từ phải lưu loại giá đã áp dụng để có thể kiểm tra.

### Giao dịch có số tiền lớn hoặc khách hàng ưu tiên

Ngân hàng có thể báo giá thỏa thuận cho giao dịch lớn hoặc khách hàng thuộc phân khúc riêng. Giá thỏa thuận cần có người được phép báo giá, biên độ phê duyệt, thời hạn hiệu lực và điều kiện chốt. Nhân viên không được tự thay giá niêm yết bằng mức giá thuận tiện hoặc dùng báo giá đã hết hạn.

## 6. Tính số tiền quy đổi

### Đổi đồng tiền cơ sở sang đồng tiền định giá

Khi tỷ giá được biểu diễn theo số đơn vị đồng tiền định giá cho một đơn vị cơ sở:

\[
\text{Số tiền nhận ở đồng tiền định giá}
= \text{Số tiền cơ sở} \times \text{Tỷ giá}
\]

Ví dụ khách hàng bán 500 EUR theo EUR/VND = 27.000 VND/EUR:

\[
500 \times 27.000 = 13.500.000\ \text{VND}
\]

Nếu khách hàng bán đồng tiền cơ sở cho ngân hàng, phải dùng giá mua của ngân hàng cho cặp tiền đó.

### Đổi đồng tiền định giá sang đồng tiền cơ sở

Khi khách hàng có số tiền ở đồng tiền định giá và muốn mua đồng tiền cơ sở:

\[
\text{Số tiền cơ sở}
= \frac{\text{Số tiền đồng tiền định giá}}{\text{Tỷ giá}}
\]

Ví dụ khách hàng có 25.100.000 VND và mua USD theo USD/VND ask = 25.100:

\[
\frac{25.100.000}{25.100} = 1.000\ \text{USD}
\]

Nếu khách hàng nhập số VND cố định, số USD nhận được phụ thuộc tỷ giá và quy tắc làm tròn.

### Phân biệt số tiền gốc và số tiền ròng

Số tiền quy đổi chưa chắc là số tiền khách hàng thực nhận. Phải xác định phí thu riêng, phí khấu trừ, phí ngân hàng trung gian, phí tiền mặt hoặc các khoản điều chỉnh khác.

Ví dụ khách hàng bán 1.000 USD, tỷ giá mua chuyển khoản là 24.900 VND/USD. Giá trị quy đổi là 24.900.000 VND. Nếu ngân hàng thu phí 20.000 VND từ tài khoản VND:

- Số tiền quy đổi: 24.900.000 VND.
- Phí: 20.000 VND.
- Số tiền ròng ghi Có: 24.880.000 VND.

Chứng từ phải thể hiện riêng ba số liệu này. Không giảm tỷ giá ngầm để thu phí nếu chính sách yêu cầu công khai phí riêng.

### Làm tròn

Quy tắc làm tròn phụ thuộc loại tiền, số chữ số được phép và kênh. Ngân hàng phải xác định làm tròn ở bước nào: tỷ giá, số tiền quy đổi, phí hay số tiền thanh toán cuối. Làm tròn từng khoản rồi cộng có thể khác với cộng trước rồi làm tròn; hệ thống phải áp dụng một quy tắc nhất quán đã được phê duyệt.

Không tự làm tròn USD/EUR hoặc VND theo một quy tắc chung nếu sản phẩm có quy định khác. Lưu cả số tiền tính toán chính xác và số tiền hạch toán/chi trả sau làm tròn nếu cần truy vết.

## 7. Tỷ giá chéo

Tỷ giá chéo được tính từ hai cặp tiền có chung một đồng tiền trung gian khi không có hoặc không sử dụng trực tiếp tỷ giá của cặp khách hàng cần đổi.

Ví dụ:

- EUR/USD = 1,0800 USD cho 1 EUR.
- USD/VND = 25.000 VND cho 1 USD.

Suy ra tỷ giá tham khảo EUR/VND:

\[
1,0800 \times 25.000 = 27.000\ \text{VND/EUR}
\]

Khách hàng bán 100 EUR theo tỷ giá chéo tham khảo này sẽ có giá trị quy đổi 2.700.000 VND trước spread và phí.

### Dùng đúng chiều khi ghép cặp

Trước khi nhân hoặc chia, phải viết rõ đơn vị:

\[
\frac{\text{USD}}{\text{EUR}} \times
\frac{\text{VND}}{\text{USD}}
= \frac{\text{VND}}{\text{EUR}}
\]

Đơn vị USD triệt tiêu, còn VND/EUR. Nếu đơn vị không triệt tiêu đúng, cách ghép tỷ giá đang sai chiều.

### Bid và ask của tỷ giá chéo

Ví dụ trên chỉ minh họa tỷ giá giữa. Khi hai cặp được báo cùng chiều đơn vị EUR/USD và USD/VND, công thức chéo thông thường là:

\[
\text{EUR/VND bid} = \text{EUR/USD bid} \times \text{USD/VND bid}
\]

\[
\text{EUR/VND ask} = \text{EUR/USD ask} \times \text{USD/VND ask}
\]

Đây là công thức khi đơn vị của hai cặp ghép nối đúng như ví dụ. Nếu phải đảo một cặp, chia tỷ giá hoặc đổi phía bid/ask theo quy tắc nghịch đảo trước khi tính. Ngân hàng cần kiểm tra lại đơn vị và phía giá của từng chặng; không áp dụng máy móc công thức nhân cho mọi cách biểu diễn.

Nếu ngân hàng mua EUR từ khách hàng và báo giá EUR/VND, khách hàng bán EUR theo giá bid chéo. Nếu ngân hàng bán EUR cho khách hàng, áp dụng giá ask chéo. Không lấy mid-rate làm giá khách hàng khi chưa có phê duyệt.

### Không có giá trực tiếp hoặc giá chéo hợp lệ

Nếu một cặp không có báo giá trực tiếp và các cặp trung gian không có cùng thời điểm, không đủ thanh khoản hoặc không phù hợp ngày giá trị, ngân hàng phải lấy báo giá mới hoặc chuyển xử lý theo quy trình. Không ghép các mức giá cũ khác thời điểm để tạo một giá giao dịch có vẻ hợp lý.

## 8. Báo giá, thời điểm hiệu lực và ngày giá trị

Tỷ giá thay đổi theo thị trường và chính sách ngân hàng. Một giao dịch phải gắn với mức giá đã được chấp nhận tại thời điểm xác định, không chỉ dựa vào tỷ giá đang hiển thị sau đó.

### Thông tin tối thiểu của báo giá

- Cặp tiền và quy ước base/quote.
- Chiều mua/bán theo góc nhìn ngân hàng.
- Tỷ giá và loại giá: tiền mặt, chuyển khoản, spot, forward hoặc thỏa thuận.
- Số tiền và loại tiền khách hàng giao/nhận.
- Kênh và phân khúc áp dụng.
- Thời điểm phát hành báo giá.
- Thời điểm hết hiệu lực.
- Ngày giá trị và lịch thanh toán.
- Phí, bên chịu phí và số tiền ròng dự kiến.
- Người/đơn vị có quyền phát hành hoặc phê duyệt báo giá.

### Báo giá có thời hạn

Nếu báo giá có hiệu lực đến 10:05, khách hàng xác nhận lúc 10:04 thì ngân hàng áp dụng theo điều kiện đã chấp nhận. Nếu khách hàng xác nhận sau 10:05, cần lấy báo giá mới. Không hồi tố báo giá đã hết hạn chỉ vì màn hình cũ còn hiển thị.

Nếu ngân hàng thay đổi giá trước khi khách hàng xác nhận, phải hiển thị mức mới và cho khách hàng chấp thuận lại. Nếu giao dịch đã được chốt hợp lệ, không tự thay đổi giá chỉ vì tỷ giá thị trường biến động sau đó, trừ điều kiện hợp đồng có quy định rõ.

### Ngày giao dịch và ngày giá trị

Ngày giao dịch là ngày khách hàng và ngân hàng xác lập giao dịch. Ngày giá trị là ngày tiền được giao/nhận hoặc ngày hiệu lực thanh toán theo quy ước. Hai ngày có thể khác do cut-off, ngày nghỉ, loại giao dịch hoặc thỏa thuận forward.

Khi chuyển sang ngày nghiệp vụ tiếp theo, ngân hàng cần kiểm tra báo giá có còn hiệu lực, ngày giá trị có thay đổi và điều kiện thanh toán có cần xác nhận lại không. Retry cùng chỉ thị không tự động tạo giao dịch FX mới hoặc áp dụng tỷ giá mới.

### Khóa tỷ giá

Một số sản phẩm cho phép khóa tỷ giá khi khách hàng xác nhận, sau khi ngân hàng kiểm tra số dư, hạn mức và quyền giao dịch. Nếu giá đã được khóa, lưu mã báo giá và điều kiện khóa. Nếu chỉ hiển thị giá tham khảo mà chưa khóa, cần ghi rõ giá có thể thay đổi đến khi giao dịch được xác nhận.

## 9. Tác động đến tài khoản và số dư khách hàng

Giao dịch đổi tiền giữa hai tài khoản của cùng khách hàng thường làm giảm số dư một loại tiền và tăng số dư loại tiền kia. Không được cộng hai loại tiền thành một số dư danh nghĩa nếu chưa có quy tắc quy đổi.

### Khách hàng bán USD để nhận VND

Giả sử khách hàng có:

- Số dư tài khoản USD: 2.000 USD.
- Số dư tài khoản VND: 5.000.000 VND.
- Bán 1.000 USD cho ngân hàng.
- Tỷ giá mua USD chuyển khoản: 24.900 VND/USD.
- Phí giao dịch: 20.000 VND, thu từ tài khoản VND.

Sau giao dịch:

| Chỉ tiêu | Trước giao dịch | Biến động | Sau giao dịch |
|---|---:|---:|---:|
| Tài khoản USD | 2.000 USD | -1.000 USD | 1.000 USD |
| Giá trị VND quy đổi | — | +24.900.000 VND | — |
| Tài khoản VND | 5.000.000 VND | +24.900.000 - 20.000 | 29.880.000 VND |

Số dư USD giảm đúng 1.000 USD; số dư VND tăng theo giá trị quy đổi trừ phí. Phí phải được thể hiện riêng trong chứng từ.

### Khách hàng mua USD bằng VND

Giả sử khách hàng mua 1.000 USD theo tỷ giá bán USD chuyển khoản 25.100 VND/USD. Số tiền VND cần trích là 25.100.000 VND, chưa tính phí.

| Chỉ tiêu | Trước giao dịch | Biến động | Sau giao dịch |
|---|---:|---:|---:|
| Tài khoản VND | 40.000.000 VND | -25.100.000 VND | 14.900.000 VND |
| Tài khoản USD | 100 USD | +1.000 USD | 1.100 USD |

Nếu số dư VND khả dụng chỉ còn 24.000.000 VND, ngân hàng không được thực hiện toàn bộ giao dịch 25.100.000 VND nếu không có thấu chi hoặc cơ chế tài trợ hợp lệ. Có thể báo thiếu tiền hoặc cho phép giao dịch một phần nếu sản phẩm và khách hàng đã chấp thuận rõ.

### Giữ tiền trước khi hoàn tất

Nếu ngân hàng khóa số tiền VND để bảo đảm giao dịch mua USD:

- Số dư sổ cái VND chưa giảm.
- Số dư khả dụng VND giảm bằng khoản giữ.
- Khi giao dịch FX được hoàn tất, khoản giữ chuyển thành ghi Nợ.
- Tài khoản USD chỉ được ghi Có theo trạng thái thanh toán/ghi sổ được quy định.
- Nếu giao dịch bị hủy trước khi hoàn tất, giải phóng khoản giữ đúng một lần.

Không vừa trừ khoản giữ khỏi số dư khả dụng vừa trừ toàn bộ số tiền ghi Nợ lần nữa. Khi chuyển hold thành debit, phải tất toán hold tương ứng.

## 10. Bút toán kế toán minh họa

Hạch toán ngoại tệ phụ thuộc hệ thống tài khoản, đồng tiền chức năng, quy định kế toán và cấu trúc sản phẩm. Các ví dụ dưới đây mô tả bản chất biến động số dư khách hàng; tài khoản GL thực tế có thể đi qua tài khoản ngoại hối, thanh toán hoặc tài khoản trung gian.

### Khách hàng bán USD, nhận VND

Khách hàng bán 1.000 USD, ngân hàng mua với giá 24.900 VND/USD, giá trị quy đổi 24.900.000 VND. Ở góc nhìn sổ phụ tiền gửi khách hàng, nghĩa vụ tiền gửi USD của ngân hàng giảm và nghĩa vụ tiền gửi VND tăng.

| Tài khoản minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng bằng USD (quy đổi theo tỷ giá giao dịch) | 24.900.000 | |
| Tiền gửi phải trả khách hàng bằng VND | | 24.900.000 |

Sổ phụ đồng tiền phải thể hiện USD giảm 1.000 USD và VND tăng 24.900.000 VND. Số quy đổi trong bảng dùng để minh họa cân đối theo đồng tiền chức năng tại tỷ giá giao dịch; hệ thống kế toán có thể ghi chi tiết thêm theo từng đồng tiền và tài khoản vị thế ngoại tệ.

Nếu thu phí 20.000 VND:

| Tài khoản minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng bằng VND | 20.000 | |
| Thu nhập phí dịch vụ | | 20.000 |

### Khách hàng mua USD bằng VND

Khách hàng mua 1.000 USD, ngân hàng bán theo giá 25.100 VND/USD, tổng tiền VND là 25.100.000 VND:

| Tài khoản minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng bằng VND | 25.100.000 | |
| Tiền gửi phải trả khách hàng bằng USD (quy đổi theo tỷ giá giao dịch) | | 25.100.000 |

Sổ phụ khách hàng thể hiện VND giảm 25.100.000 VND và USD tăng 1.000 USD. Nếu phí thu riêng, hạch toán phí theo đúng bên chịu.

### Phí, spread và kết quả kinh doanh ngoại hối

Phí dịch vụ và chênh lệch mua bán là hai thành phần khác nhau. Phí được thu theo biểu phí/thỏa thuận. Spread phát sinh từ chênh lệch giá mua và bán hoặc từ giá giao dịch so với giá vốn/giá thị trường theo mô hình quản trị của ngân hàng. Không tự ghi toàn bộ spread thành phí khách hàng.

Lãi/lỗ kinh doanh ngoại hối và đánh giá lại vị thế ngoại tệ được hạch toán theo chính sách kế toán riêng. Không cộng trừ khoản đánh giá lại vào số tiền khách hàng nhận nếu giao dịch khách hàng đã được chốt ở một tỷ giá cụ thể.

## 11. Tỷ giá giao dịch khác tỷ giá hạch toán

Một giao dịch khách hàng có thể thực hiện theo tỷ giá bán/mua được xác nhận, trong khi báo cáo kế toán cần quy đổi số dư ngoại tệ theo tỷ giá hạch toán hoặc tỷ giá đánh giá lại tại ngày báo cáo.

Ví dụ khách hàng bán 1.000 USD cho ngân hàng với tỷ giá giao dịch 24.900 VND/USD. Số tiền VND khách hàng được ghi Có theo giao dịch là 24.900.000 VND trước phí. Cuối ngày, tỷ giá kế toán dùng để đánh giá lại vị thế USD của ngân hàng có thể là 25.000 VND/USD. Phần chênh lệch đánh giá lại 100.000 VND tương đương không làm thay đổi số tiền khách hàng đã được ghi Có.

Phải phân biệt:

- Tỷ giá giao dịch: xác định nghĩa vụ thanh toán giữa khách hàng và ngân hàng.
- Tỷ giá hạch toán: quy đổi số liệu theo mục đích kế toán.
- Tỷ giá đánh giá lại: xác định lại giá trị khoản mục ngoại tệ tại ngày đánh giá theo chính sách.
- Tỷ giá tham chiếu: cung cấp thông tin, không nhất thiết là giá cam kết.

Nếu dùng sai tỷ giá, ngân hàng có thể ghi đúng số lượng ngoại tệ nhưng sai giá trị quy đổi, sai thu nhập ngoại hối hoặc sai báo cáo. Chứng từ và sổ phải lưu loại tỷ giá, ngày áp dụng và mục đích.

## 12. Quyền giao dịch và phê duyệt ngoại hối

Giao dịch ngoại tệ có thể chịu hạn mức theo khách hàng, loại tiền, giá trị, kênh, mục đích, người dùng và vị thế ngoại tệ của ngân hàng. Quyền báo giá không nhất thiết đồng nghĩa quyền phê duyệt giao dịch hoặc quyền giải ngân ngoại tệ.

### Kiểm tra phía khách hàng

- Khách hàng và người giao dịch có quyền sử dụng tài khoản.
- Tài khoản nguồn đủ số dư khả dụng và không bị hạn chế.
- Giao dịch phù hợp sản phẩm, mục đích và chứng từ cần thiết.
- Hạn mức giao dịch/ngày/kỳ còn đủ.
- Loại tiền và phương thức giao nhận được phép.
- Giao dịch forward/swap có đủ hợp đồng, thỏa thuận và điều kiện bảo đảm nếu áp dụng.

### Kiểm tra phía ngân hàng

- Nhân viên có quyền báo giá đúng cặp tiền và loại giao dịch.
- Mức giá nằm trong biên độ/khung giá được phép.
- Giao dịch vượt ngưỡng phải được cấp có thẩm quyền duyệt.
- Nguồn ngoại tệ và vị thế giao dịch phù hợp giới hạn nội bộ.
- Ngày giá trị và khả năng thanh toán được xác nhận.
- Giao dịch được ghi nhận đúng desk/đơn vị và mã giao dịch.

### Giao dịch thỏa thuận

Với báo giá riêng, lưu người báo giá, người phê duyệt, mức giá, thời hạn, số tiền và bằng chứng khách hàng chấp nhận. Nếu người báo giá không có quyền phê duyệt mức giá ngoài bảng, không được dùng lời xác nhận miệng thay cho phê duyệt. Mọi sửa đổi sau khi khách hàng chấp thuận phải có căn cứ và lịch sử.

## 13. Hủy, sửa và giao dịch chưa rõ kết quả

### Hủy trước khi chốt tỷ giá

Nếu khách hàng mới xem tỷ giá tham khảo và chưa xác nhận, có thể kết thúc phiên báo giá mà không phát sinh giao dịch. Không ghi Nợ/Có tài khoản khách hàng.

### Hủy sau khi đã chốt nhưng trước thanh toán

Nếu giao dịch đã được xác nhận, việc hủy phải theo điều kiện sản phẩm/hợp đồng. Có thể phát sinh chi phí hủy, khoản bù trừ hoặc nghĩa vụ khác. Không xóa lệnh gốc; lưu yêu cầu hủy, người duyệt, thời điểm và bút toán giải phóng/điều chỉnh.

### Sửa số tiền hoặc chiều giao dịch

Thay đổi số tiền, cặp tiền, chiều mua/bán, ngày giá trị hoặc tỷ giá là thay đổi trọng yếu. Phải xác định cần hủy và lập lệnh mới hay sửa đổi theo hợp đồng. Không đổi từ khách hàng mua USD thành bán USD bằng cách chỉ sửa dấu số tiền.

### Timeout sau khi đã chấp nhận báo giá

Nếu khách hàng đã xác nhận và ngân hàng đã khóa tỷ giá nhưng phản hồi bị mất, tra cứu mã giao dịch/báo giá gốc. Không tạo giao dịch FX mới với tỷ giá mới chỉ vì màn hình timeout. Nếu giao dịch đã ghi Nợ VND nhưng chưa ghi Có USD, theo dõi khoản chờ và hoàn tất/đảo theo kết quả; không ghi Nợ VND lần hai.

### Giao dịch chưa rõ kết quả

Một giao dịch có thể đã ghi Nợ một đồng tiền nhưng chưa ghi Có đồng tiền kia do lỗi kênh hoặc thanh toán. Cần xác định:

- Báo giá đã được khách hàng chấp nhận chưa?
- Tỷ giá đã khóa và còn hiệu lực không?
- Tài khoản nguồn đã ghi Nợ hay chỉ giữ tiền?
- Tài khoản nhận đã ghi Có chưa?
- Có khoản ngoại tệ/VND đang nằm ở tài khoản trung gian không?
- Có thông điệp retry hoặc lệnh độc lập thứ hai không?
- Phí đã thu chưa và có được hoàn không?

Giữ trạng thái chưa rõ kết quả, gắn mã giao dịch, hai đồng tiền, tỷ giá, số tiền, thời điểm và người phụ trách. Không tạo bút toán đối ứng giả để làm cân sổ khi chưa có căn cứ.

## 14. Retry một giao dịch FX và hai giao dịch hợp lệ

Một giao dịch đổi tiền có thể được gửi lại do timeout, mất kết nối hoặc phản hồi chậm. Retry phải tham chiếu cùng chỉ thị và cùng báo giá đã chốt nếu còn hiệu lực. Tuy nhiên, khách hàng có thể thực hiện hai giao dịch đổi tiền riêng có cùng cặp tiền và cùng số tiền.

### Một giao dịch FX bị gửi lại

Khách hàng xác nhận bán 1.000 USD để nhận VND. Ngân hàng đã ghi Nợ 1.000 USD và khóa tỷ giá 24.900 VND/USD, nhưng ứng dụng không nhận được phản hồi. Khách hàng gửi lại yêu cầu giống hệt trên kênh khác.

Ngân hàng tra cứu mã giao dịch FX gốc và trả trạng thái. Nếu giao dịch đã hoàn tất, không ghi Nợ thêm 1.000 USD và không ghi Có thêm 24.900.000 VND. Nếu mới giữ tiền, tiếp tục xử lý trên cùng giao dịch. Nếu chưa rõ kết quả, đưa vào tra soát; không tạo giao dịch thứ hai để thử.

### Hai giao dịch đổi tiền hợp lệ

Khách hàng có 2.000 USD và xác nhận hai giao dịch riêng:

- Giao dịch FX-101: bán 1.000 USD, nhận VND.
- Giao dịch FX-102: bán 1.000 USD, nhận VND.

Hai giao dịch có hai lần xác nhận độc lập, hai mã lệnh riêng và đáp ứng hạn mức. Nếu cùng được thực hiện theo tỷ giá mua 24.900 VND/USD, khách hàng nhận tổng 49.800.000 VND trước phí. Đây là hai giao dịch hợp lệ, không phải retry.

| Dấu hiệu | Retry cùng giao dịch | Hai giao dịch hợp lệ |
|---|---|---|
| Ý chí khách hàng | Một lần xác nhận đổi tiền | Hai lần xác nhận độc lập |
| Mã giao dịch FX | Cùng mã gốc hoặc liên kết retry | Hai mã giao dịch riêng |
| Báo giá | Cùng báo giá gốc nếu còn hiệu lực | Mỗi giao dịch có báo giá/điều kiện riêng |
| Số tiền ghi Nợ | Một lần cho giao dịch gốc | Mỗi giao dịch ghi Nợ một lần |
| Số tiền ghi Có | Một lần theo kết quả gốc | Mỗi giao dịch ghi Có riêng |
| Hạn mức | Không tính retry thành giao dịch mới lần hai | Cộng dồn hai giao dịch theo chính sách |
| Đối soát | Một bộ bút toán, nhiều dấu vết gửi | Hai bộ bút toán và hai mã tham chiếu |

Không kết luận hai giao dịch là trùng chỉ vì cùng cặp tiền, chiều, số tiền và tỷ giá. Cũng không coi mã yêu cầu mới là một giao dịch mới nếu nó tham chiếu cùng báo giá/chỉ thị gốc.

## 15. Tỷ giá trong thanh toán, chuyển tiền và thẻ

Tỷ giá có thể được dùng trong nhiều sản phẩm ngân hàng nhưng không phải lúc nào cũng do cùng một bên báo hoặc cùng một thời điểm xác định.

### Chuyển tiền quốc tế

Khi khách hàng gửi tiền bằng VND nhưng người thụ hưởng nhận ngoại tệ, ngân hàng phải xác định đồng tiền khách hàng trả, đồng tiền chuyển đi, đồng tiền người nhận nhận, tỷ giá, phí và bên chịu phí. Nếu ngân hàng trung gian khấu trừ phí hoặc quy đổi ở ngân hàng nhận, số tiền người thụ hưởng nhận có thể khác số tiền quy đổi ban đầu. Chứng từ phải nêu số tiền ngân hàng cam kết chuyển và các khoản phí có thể phát sinh ở bên khác.

### Thu nợ hoặc thanh toán khoản vay ngoại tệ

Nếu khoản vay được định danh bằng ngoại tệ nhưng khách hàng trả bằng VND, hợp đồng phải quy định tỷ giá, thời điểm xác định, phí và ngày giá trị. Không tự dùng tỷ giá mua ngoại tệ của ngân hàng nếu hợp đồng quy định một loại tỷ giá khác.

### Giao dịch thẻ

Giao dịch thẻ ngoại tệ có thể được quy đổi theo quy tắc của tổ chức thẻ, ngân hàng thanh toán và ngân hàng phát hành. Ngày giao dịch, ngày clearing, ngày ghi sổ và tỷ giá có thể khác nhau. Không mặc định tỷ giá quầy hoặc tỷ giá chuyển khoản tại thời điểm mua hàng là tỷ giá ghi sổ cuối cùng của giao dịch thẻ.

### Kiều hối

Kiều hối có thể được gửi bằng một loại tiền và chi trả bằng loại tiền khác. Cần xác định tỷ giá của đối tác hay ngân hàng nhận, thời điểm chốt, phí và số tiền ròng người thụ hưởng nhận. Không thu thêm phí hoặc đổi tỷ giá ngoài thỏa thuận.

## 16. Đối soát giao dịch ngoại tệ

Đối soát phải liên kết báo giá, xác nhận khách hàng, giao dịch, bút toán từng đồng tiền, phí và kết quả thanh toán. Không chỉ so tổng giá trị quy đổi theo một đồng tiền.

### Dữ liệu cần đối chiếu

- Mã giao dịch và mã báo giá.
- Cặp tiền, chiều mua/bán và loại tỷ giá.
- Tỷ giá bid/ask hoặc giá thỏa thuận đã chốt.
- Thời điểm báo giá, xác nhận và hết hiệu lực.
- Số tiền gốc ở từng đồng tiền.
- Phí, bên chịu phí và số tiền ròng.
- Ngày giao dịch, ngày giá trị và ngày quyết toán.
- Tài khoản khách hàng bị Nợ/Có.
- Tài khoản FX/clearing/nostro hoặc tài khoản trung gian liên quan.
- Trạng thái thanh toán, hủy, hoàn và các lần retry.

### Các sai lệch thường gặp

| Sai lệch | Ví dụ | Hướng xử lý |
|---|---|---|
| Sai chiều mua/bán | Khách bán USD nhưng dùng giá bán USD | Kiểm tra chủ thể mua/bán và tính lại theo giá đúng |
| Sai cặp tiền | Dùng VND/USD thay cho USD/VND mà không đảo | Kiểm tra đơn vị và tính lại |
| Sai loại tỷ giá | Giao dịch tiền mặt dùng giá chuyển khoản | Đối chiếu phương thức giao nhận và bảng giá |
| Báo giá hết hạn | Khách xác nhận sau thời điểm hết hiệu lực | Lấy giá mới hoặc xử lý theo cam kết đã khóa |
| Sai ngày giá trị | Giao dịch bị chuyển phiên nhưng dùng nhầm ngày | Kiểm tra cut-off, lịch làm việc và điều khoản |
| Phí sai | Thu phí hai lần hoặc trừ sai bên | Đối chiếu biểu phí và chứng từ |
| Làm tròn sai | Số tiền ghi Có lệch do làm tròn ở bước khác | Áp dụng quy tắc làm tròn được phê duyệt |
| Ghi Nợ/Có thiếu một chân | VND đã trừ nhưng USD chưa ghi Có | Theo dõi tài khoản chờ và hoàn tất/đảo theo căn cứ |
| Retry trùng | Một chỉ thị bị ghi Nợ hai lần | Tra cứu mã gốc, xử lý điều chỉnh và tra soát |
| Hai giao dịch bị gộp | Hai lần đổi tiền riêng bị coi là một | Đối chiếu hai lần xác nhận và mã giao dịch |

### Đối chiếu theo từng đồng tiền

Đối với từng giao dịch, kiểm tra:

- Số tiền USD/ngoại tệ giảm hoặc tăng đúng.
- Số tiền VND/đồng tiền đối ứng tăng hoặc giảm đúng.
- Phí được hạch toán riêng và đúng bên chịu.
- Tỷ giá nhân với số tiền gốc khớp số tiền quy đổi trước phí/làm tròn.
- Tài khoản trung gian được tất toán hoặc có số dư chờ được giải thích.

Không lấy số quy đổi cuối ngày để thay cho số tiền khách hàng đã được chốt tại thời điểm giao dịch. Không bù chênh lệch giữa hai giao dịch khác nhau để làm khớp tổng.

## 17. Khi tải giao dịch tăng cao

Trong giờ thị trường biến động hoặc thời điểm nhiều khách hàng cùng đổi tiền, ngân hàng cần giữ nhất quán giữa báo giá, xác nhận, kiểm tra số dư và ghi sổ. Tốc độ trả giá không được làm khách hàng nhận một mức giá khác với mức đã xác nhận.

Các yêu cầu nghiệp vụ cần giữ:

- Mỗi báo giá phải gắn với cặp tiền, chiều, loại giá, thời điểm và thời hạn hiệu lực.
- Khách hàng chỉ được chốt giá còn hiệu lực hoặc được ngân hàng xác nhận gia hạn.
- Một giao dịch đã chốt tỷ giá chỉ tạo một lần ghi Nợ và một lần ghi Có cho mỗi đồng tiền.
- Retry cùng mã giao dịch không tạo thêm khoản giữ, phí hoặc bút toán.
- Hai giao dịch FX độc lập phải được kiểm tra số dư và hạn mức riêng, dù có cùng cặp tiền và số tiền.
- Kiểm tra số dư khả dụng đồng thời với các khoản giữ và giao dịch FX đang chờ.
- Kiểm tra hạn mức ngoại tệ, quyền báo giá và phê duyệt theo đúng thời điểm chốt.
- Nếu tỷ giá hết hạn trong lúc khách hàng chưa xác nhận, yêu cầu lấy giá mới và chấp thuận lại.
- Nếu đã chốt giá nhưng timeout, tra cứu giao dịch gốc; không tự dùng giá mới để tạo lệnh khác.
- Giao dịch đã ghi Nợ một đồng tiền nhưng chưa ghi Có đồng tiền kia phải vào danh sách chưa rõ kết quả.
- Đối soát theo mã giao dịch, báo giá và từng đồng tiền; không chỉ theo tổng quy đổi.

Ngân hàng nên đặt mục tiêu độ trễ riêng cho lấy giá, khóa giá, xác nhận, kiểm tra hạn mức, ghi Nợ/Có và tra cứu trạng thái. Theo dõi p95/p99, tỷ lệ báo giá hết hạn, tỷ lệ khách hàng xác nhận, tỷ lệ retry, số giao dịch chưa rõ kết quả, số lần ghi Nợ trùng và tuổi khoản clearing. Trong lúc biến động mạnh, cần ghi nhận chính xác thời điểm giá và thông báo khách hàng khi báo giá thay đổi.

## 18. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau kiểm tra cách đọc cặp tiền, chọn chiều giá, loại tỷ giá, tính số tiền, ghi sổ và xử lý ngoại lệ. Biên độ giá, thời hạn báo giá, ngày giá trị, phí, hạn mức và quy tắc làm tròn phải lấy từ chính sách sản phẩm được ngân hàng phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| FX-01 | Hiển thị cặp USD/VND = 25.000 | Thể hiện rõ 1 USD = 25.000 VND |
| FX-02 | Đảo cặp USD/VND sang VND/USD | Đảo giá trị theo nghịch đảo và đảo đúng đơn vị |
| FX-03 | Khách hàng bán USD cho ngân hàng | Chọn giá mua USD của ngân hàng |
| FX-04 | Khách hàng mua USD từ ngân hàng | Chọn giá bán USD của ngân hàng |
| FX-05 | Khách hàng bán 1.000 USD ở bid 24.900 | Tính giá trị quy đổi 24.900.000 VND trước phí |
| FX-06 | Khách hàng mua 1.000 USD ở ask 25.100 | Tính số VND cần trả là 25.100.000 VND trước phí |
| FX-07 | Hiển thị bid, ask và mid | Phân biệt rõ giá mua, giá bán và giá tham khảo giữa |
| FX-08 | Dùng mid-rate cho giao dịch khách hàng | Chỉ cho phép nếu sản phẩm/thỏa thuận quy định rõ |
| FX-09 | Khách hàng bán tiền mặt | Chọn đúng giá mua tiền mặt |
| FX-10 | Khách hàng bán ngoại tệ qua tài khoản | Chọn đúng giá mua chuyển khoản |
| FX-11 | Khách hàng mua ngoại tệ tiền mặt | Chọn đúng giá bán tiền mặt và kiểm tra tồn quỹ |
| FX-12 | Khách hàng mua ngoại tệ chuyển khoản | Chọn đúng giá bán chuyển khoản theo sản phẩm |
| FX-13 | Giao dịch spot | Xác định ngày giá trị theo quy ước cặp tiền/sản phẩm, không mặc định một kỳ chung |
| FX-14 | Giao dịch forward | Lưu cặp tiền, chiều, tỷ giá kỳ hạn, số tiền và ngày đáo hạn |
| FX-15 | Giao dịch swap | Lưu riêng hai chân giao dịch, hai ngày giá trị và tỷ giá tương ứng |
| FX-16 | Báo giá tham chiếu | Không coi là giá cam kết nếu chưa được chấp nhận/khóa |
| FX-17 | Báo giá thỏa thuận | Có người báo giá, người duyệt, mức giá và thời hạn hợp lệ |
| FX-18 | Báo giá hết hạn trước khi khách hàng xác nhận | Yêu cầu báo giá mới; không dùng lại giá hết hạn |
| FX-19 | Khách hàng xác nhận trong thời hạn báo giá | Gắn giao dịch với đúng mã báo giá và tỷ giá đã chấp nhận |
| FX-20 | Báo giá được cập nhật trước khi khách hàng xác nhận | Hiển thị giá mới và yêu cầu khách hàng chấp thuận |
| FX-21 | Tính tỷ giá chéo EUR/USD và USD/VND | Ghép đúng đơn vị; EUR/VND = tích hai tỷ giá theo chiều minh họa |
| FX-22 | Tính bid/ask chéo | Dùng đúng phía mua/bán của từng cặp theo chiều giao dịch |
| FX-23 | Tính phí giao dịch | Thể hiện riêng giá trị quy đổi, phí và số tiền ròng |
| FX-24 | Khách hàng chịu phí | Trừ phí đúng tài khoản và đúng số tiền đã công bố |
| FX-25 | Bên khác chịu phí | Không trừ phí ngoài thỏa thuận từ tài khoản khách hàng |
| FX-26 | Làm tròn số tiền quy đổi | Áp dụng quy tắc theo đồng tiền/sản phẩm và lưu được số liệu tính |
| FX-27 | Khách hàng bán USD từ tài khoản | Số dư USD giảm đúng; số dư VND tăng theo tỷ giá trừ phí hợp lệ |
| FX-28 | Khách hàng mua USD bằng VND | Số dư VND giảm và số dư USD tăng đúng một lần |
| FX-29 | Số dư khả dụng không đủ | Từ chối hoặc xử lý theo cơ chế được phép; không ghi Nợ vượt quyền |
| FX-30 | Giao dịch có giữ tiền trước | Số dư sổ cái không đổi, khả dụng giảm đúng; khi ghi Nợ không giảm hai lần |
| FX-31 | Giao dịch đã ghi Nợ một đồng tiền nhưng chưa ghi Có đồng tiền kia | Đưa vào trạng thái chờ/clearing, có mã và người phụ trách |
| FX-32 | Tỷ giá kế toán khác tỷ giá giao dịch | Không thay đổi số tiền khách hàng đã chốt; ghi nhận mục đích từng tỷ giá |
| FX-33 | Một giao dịch FX bị gửi lại sau timeout | Tra cứu mã gốc; không ghi Nợ/Có hoặc thu phí lần hai |
| FX-34 | Hai giao dịch FX riêng cùng cặp tiền và số tiền | Xử lý riêng nếu có hai lần xác nhận và hai mã lệnh độc lập |
| FX-35 | Khách hàng yêu cầu đổi chiều sau khi đã chốt | Không sửa dấu số tiền; hủy/sửa theo quy trình và lưu phê duyệt |
| FX-36 | Giao dịch chuyển qua ngày nghiệp vụ | Kiểm tra lại ngày giá trị và hiệu lực báo giá; retry vẫn liên kết lệnh gốc |
| FX-37 | Hạn mức ngoại tệ hoặc quyền báo giá không đủ | Chuyển cấp phê duyệt hoặc từ chối; không tự vượt hạn mức |
| FX-38 | Đối soát cuối ngày | Khớp mã báo giá, tỷ giá, hai đồng tiền, phí, bút toán và tài khoản trung gian |
| FX-39 | Tải cao gây timeout sau khi khóa tỷ giá | Tra cứu trạng thái gốc; không tạo giao dịch mới với giá khác |
| FX-40 | Tỷ giá thay đổi trong khi khách hàng chưa xác nhận | Báo giá cũ hết hiệu lực theo quy tắc; yêu cầu khách hàng chấp thuận giá mới |

Một ca nghiệm thu phải kiểm tra cặp tiền, đồng tiền cơ sở/định giá, chiều mua/bán, loại tỷ giá, thời điểm và hiệu lực báo giá, ngày giá trị, số tiền gốc, số tiền quy đổi, phí, số tiền ròng, tài khoản nguồn/đích, số dư sổ cái/khả dụng, hạn mức, quyền phê duyệt và mã giao dịch. Với retry, phải chứng minh chỉ có một lần tác động tài chính; với hai giao dịch riêng, phải chứng minh hai chỉ thị và hai bộ bút toán độc lập.

## 19. Những lỗi nghiệp vụ cần tránh

- Đọc USD/VND thành số VND cho một USD nhưng lại nhân/chia ngược.
- Chọn chiều mua/bán theo góc nhìn khách hàng thay vì xác định ngân hàng mua hay bán đồng tiền cơ sở.
- Dùng bid khi ngân hàng bán đồng tiền cơ sở hoặc dùng ask khi ngân hàng mua đồng tiền cơ sở.
- Dùng mid-rate như giá giao dịch mà không có căn cứ.
- Dùng tỷ giá tiền mặt cho giao dịch chuyển khoản hoặc ngược lại.
- Coi tỷ giá tham chiếu là báo giá có hiệu lực.
- Dùng báo giá đã hết hạn hoặc thay tỷ giá sau khi giao dịch đã chốt hợp lệ.
- Ghép tỷ giá chéo sai đơn vị hoặc dùng các cặp giá không cùng điều kiện.
- Bỏ qua phí, bên chịu phí và quy tắc làm tròn.
- Dùng tỷ giá kế toán để xác định số tiền khách hàng phải trả/được nhận khi không được phép.
- Coi đóng/mở ngày nghiệp vụ là căn cứ tự tạo giao dịch FX mới.
- Ghi Nợ hai lần khi khách hàng gửi lại cùng giao dịch qua kênh khác.
- Gộp hai giao dịch FX hợp lệ vì cùng cặp tiền, số tiền và tỷ giá.
- Không theo dõi giao dịch đã ghi Nợ một đồng tiền nhưng chưa ghi Có đồng tiền kia.
- Bù chênh lệch giữa các giao dịch khác nhau để làm khớp tổng ngoại tệ.

Chọn đúng tỷ giá bắt đầu từ việc hiểu cặp tiền và chiều ngân hàng mua/bán. Sau đó phải chọn đúng loại giá, kiểm tra hiệu lực và ngày giá trị, tính số tiền cùng phí, cập nhật đúng từng tài khoản tiền tệ và đối soát theo mã giao dịch. Mỗi giao dịch đã chốt chỉ được tạo một lần tác động tài chính; các giao dịch riêng được khách hàng xác nhận vẫn phải được xử lý riêng dù có cùng cặp tiền và số tiền.
