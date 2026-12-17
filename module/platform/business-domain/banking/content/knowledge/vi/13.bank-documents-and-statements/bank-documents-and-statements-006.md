# Sao kê kỳ có giao dịch hoàn trả hoặc điều chỉnh hồi tố

Sao kê ngân hàng phản ánh các giao dịch và số dư của tài khoản trong một khoảng thời gian xác định. Sau khi sao kê đã được lập hoặc gửi cho khách hàng, ngân hàng vẫn có thể nhận giao dịch hoàn trả, reversal, điều chỉnh phí/lãi hoặc bút toán sửa sai có ngày giá trị thuộc kỳ trước. Những sự kiện này làm phát sinh câu hỏi quan trọng: giao dịch phải xuất hiện ở sao kê kỳ nào, số dư cuối kỳ cũ có được tính lại không, và khách hàng cần xem bản sao kê ban đầu hay bản đã đính chính.

Nguyên tắc nghiệp vụ là giữ được lịch sử giao dịch gốc và thể hiện rõ khoản hoàn/điều chỉnh có liên hệ với giao dịch nào. Không xóa dòng giao dịch đã phát hành chỉ để làm cho số liệu mới khớp. Ngân hàng phải phân biệt ngày giao dịch, ngày hạch toán, ngày giá trị và ngày phát hành sao kê; xác định điều chỉnh ảnh hưởng đến số dư kế toán, lãi hay chỉ ảnh hưởng đến cách trình bày; sau đó chọn cách bổ sung hoặc phát hành lại sao kê theo chính sách.

## 1. Sao kê kỳ và các mốc thời gian

Sao kê kỳ là tài liệu tổng hợp các biến động được ngân hàng đưa vào một kỳ theo quy tắc sản phẩm. Một sao kê tài khoản thanh toán thường có số dư đầu kỳ, các khoản ghi nợ/ghi có, phí/lãi, số dư cuối kỳ và thông tin nhận diện tài khoản. Sao kê thẻ có thể trình bày giao dịch mua, hoàn tiền, phí, lãi, thanh toán dư nợ và số dư phải trả theo chu kỳ thẻ.

Các mốc thời gian phải được phân biệt:

| Mốc | Ý nghĩa | Tác động đến sao kê |
|---|---|---|
| Ngày giao dịch (*transaction date*) | Ngày khách hàng thực hiện hoặc đơn vị chấp nhận giao dịch phát sinh. | Giúp khách hàng nhận diện thời điểm mua hàng/chuyển tiền; không nhất thiết là ngày ghi sổ. |
| Ngày nhận thông điệp | Ngày ngân hàng nhận lệnh, thông điệp clearing, reversal hoặc yêu cầu hoàn. | Là mốc theo dõi xử lý; có thể khác ngày giao dịch và ngày ghi sổ. |
| Ngày hạch toán (*posting date*) | Ngày bút toán được ghi vào sổ tài khoản/sổ cái. | Thường là căn cứ để xác định giao dịch thuộc kỳ sao kê nếu chính sách kỳ dựa trên ngày hạch toán. |
| Ngày giá trị (*value date*) | Ngày khoản tiền được tính hiệu lực tài chính, chẳng hạn dùng để tính lãi hoặc xác định ngày hưởng lãi. | Có thể ảnh hưởng tính lãi dù ngày hạch toán nằm ở kỳ sau. |
| Ngày hiệu lực điều chỉnh | Ngày mà khoản điều chỉnh được áp dụng theo căn cứ nghiệp vụ. | Có thể là ngày hiện tại hoặc ngày trước đó; phải ghi rõ mục đích hồi tố. |
| Ngày chốt kỳ | Mốc kết thúc dữ liệu của kỳ sao kê. | Xác định phạm vi giao dịch và số dư cuối kỳ được tổng hợp. |
| Ngày lập/phát hành sao kê | Ngày ngân hàng tạo hoặc gửi tài liệu. | Cho biết phiên bản sao kê đã phát hành và thời điểm khách hàng nhận được. |

Một giao dịch có thể có ngày giao dịch 28/03, ngày ngân hàng nhận thông điệp 29/03, ngày hạch toán 02/04 và ngày giá trị 28/03. Nếu kỳ sao kê tháng 3 đã chốt ngày 31/03, khoản ghi sổ ngày 02/04 thường xuất hiện ở sao kê tháng 4; ngày giá trị 28/03 có thể làm thay đổi cách tính lãi hoặc một chỉ tiêu theo giá trị. Tuy nhiên, việc có điều chỉnh lại số dư cuối kỳ tháng 3 hay không phụ thuộc bản chất bút toán và quy tắc phát hành sao kê.

## 2. Phân biệt hoàn trả, reversal và điều chỉnh hồi tố

Các sự kiện này có thể đều làm tăng hoặc giảm số dư nhưng không cùng bản chất.

| Loại sự kiện | Bản chất | Cách thể hiện với giao dịch gốc |
|---|---|---|
| **Hoàn trả (refund)** | Khoản ghi có mới trả lại toàn bộ hoặc một phần số tiền của giao dịch đã hoàn tất. | Giữ nguyên dòng ghi nợ gốc; thêm dòng ghi có hoàn trả có tham chiếu giao dịch gốc. |
| **Reversal/đảo giao dịch** | Hủy hoặc đảo một giao dịch đã được ghi nhận do giao dịch bị hủy, từ chối, xử lý trùng hoặc cần hoàn nguyên. | Tạo bút toán đảo liên kết với giao dịch gốc; thể hiện rõ đây là khoản đảo, không xóa lịch sử gốc. |
| **Điều chỉnh sai sót** | Sửa chênh lệch do ghi sai số tiền, đồng tiền, tài khoản, phí, lãi hoặc phân loại. | Ghi khoản điều chỉnh tăng/giảm có căn cứ và tham chiếu; giữ dấu vết giá trị trước và sau điều chỉnh. |
| **Điều chỉnh ngày giá trị** | Thay đổi ngày được dùng để tính lãi/hiệu lực tài chính, có thể không thay đổi ngày hạch toán. | Thể hiện ngày giá trị cũ/mới hoặc thông tin điều chỉnh; không mặc nhiên thay đổi số dư ghi sổ kỳ trước. |
| **Bút toán hồi tố** | Bút toán được ghi nhận sau nhưng có hiệu lực vào ngày trước đó theo chính sách và căn cứ được duyệt. | Phải phân biệt ngày hạch toán thực tế và ngày giá trị/ngày hiệu lực; quyết định có cần lập lại số dư hoặc sao kê kỳ cũ. |

### Hoàn trả không xóa giao dịch mua ban đầu

Ví dụ khách hàng mua hàng 1.200.000 VND vào ngày 12/03 và được ghi nợ. Cửa hàng hoàn lại 300.000 VND ngày 04/04. Sao kê cần giữ dòng ghi nợ 1.200.000 VND ở kỳ tháng 3 và hiển thị khoản ghi có 300.000 VND ở kỳ tháng 4, có thông tin nhận diện cửa hàng và tham chiếu giao dịch gốc. Số tiền hoàn còn lại (nếu có) được xử lý theo các lần hoàn tiếp theo.

Nếu xóa giao dịch mua tháng 3 và chỉ hiển thị khoản mua ròng 900.000 VND, khách hàng sẽ mất dấu vết số tiền đã thanh toán và ngày được hoàn. Cách trình bày đó không phù hợp khi hai sự kiện phát sinh ở hai thời điểm khác nhau.

### Reversal khác refund

Nếu giao dịch mua 1.200.000 VND mới chỉ được cấp phép và khoản giữ chưa chuyển thành ghi nợ cuối cùng, yêu cầu hủy authorization có thể giải phóng khoản giữ. Đó là reversal của khoản cấp phép, không phải refund sau khi giao dịch đã ghi sổ. Nếu giao dịch đã được ghi nợ, khoản trả lại thường được ghi thành một khoản ghi có riêng hoặc bút toán đảo có tham chiếu tùy loại sự kiện và quy tắc thanh toán.

## 3. Sao kê gốc, sao kê bổ sung và sao kê đính chính

Ngân hàng cần phân biệt các hình thức cung cấp tài liệu:

- **Sao kê gốc:** bản đầu tiên được phát hành cho kỳ, phản ánh dữ liệu tại thời điểm chốt/lập theo quy tắc.
- **Sao kê bổ sung:** tài liệu bổ sung một giao dịch hoặc thông tin phát sinh sau khi sao kê gốc đã phát hành; không nhất thiết thay đổi toàn bộ số dư kỳ cũ.
- **Sao kê đính chính/thay thế:** phiên bản mới thay thế bản trước do có sai sót hoặc bút toán hồi tố làm thay đổi số liệu thuộc kỳ cũ theo chính sách.
- **Thông báo điều chỉnh:** tài liệu giải thích khoản điều chỉnh, giao dịch gốc, lý do, ngày hạch toán/ngày giá trị và tác động số dư; có thể đi kèm sao kê kỳ hiện tại.

Không phải mọi khoản refund đến sau ngày chốt kỳ đều yêu cầu phát hành lại sao kê kỳ trước. Nếu giao dịch hoàn là sự kiện mới trong kỳ sau, thông thường hiển thị ở kỳ sau và giữ nguyên sao kê cũ. Nếu ngân hàng sửa sai một bút toán đã thuộc kỳ trước và quyết định điều chỉnh lại số dư tại thời điểm cuối kỳ đó, cần áp dụng quy trình đính chính/phát hành lại để số dư cuối kỳ và số dư đầu kỳ sau nhất quán.

Mỗi phiên bản sao kê cần có mã tài liệu hoặc số phiên bản, kỳ, ngày lập, trạng thái (bản đầu, bổ sung, thay thế), lý do phát hành lại và liên kết đến bản bị thay thế. Bản cũ vẫn phải truy xuất được theo quyền phù hợp; không âm thầm ghi đè tài liệu khách hàng đã nhận.

## 4. Quy tắc xác định giao dịch thuộc kỳ nào

Ngân hàng phải công bố một quy tắc thống nhất về việc phân kỳ giao dịch. Với sao kê tài khoản, ngày hạch toán thường là căn cứ để xác định dòng giao dịch thuộc kỳ; ngày giá trị được hiển thị riêng nếu ảnh hưởng đến lãi hoặc hiệu lực. Với sao kê thẻ, kỳ có thể được xác định theo ngày ghi sổ giao dịch thẻ, không nhất thiết là ngày khách hàng quẹt thẻ. Sản phẩm và hợp đồng quyết định quy tắc cụ thể.

Khi có giao dịch hoàn hoặc điều chỉnh hồi tố, cần trả lời:

1. Đây là giao dịch mới phát sinh ở kỳ hiện tại hay sửa sai cho giao dịch thuộc kỳ cũ?
2. Ngày hạch toán là ngày nào và ngày giá trị là ngày nào?
3. Bút toán có làm thay đổi số dư sổ cái tại thời điểm cuối kỳ cũ hay chỉ ảnh hưởng lãi?
4. Kỳ cũ đã chốt và sao kê đã phát hành chưa?
5. Chính sách yêu cầu ghi ở kỳ hiện tại, phát hành sao kê bổ sung hay thay thế sao kê cũ?
6. Nếu số dư cuối kỳ cũ thay đổi, số dư đầu kỳ sau và các chỉ tiêu lãi/phí liên quan có phải tính lại không?

Không được chọn kỳ chỉ dựa vào ngày giao dịch gốc. Refund có thể phát sinh sau giao dịch gốc nhiều tuần; điều chỉnh phí có thể được phát hiện sau khi kỳ đã kết thúc; bút toán có thể có ngày giá trị trước nhưng được hạch toán trong kỳ hiện tại.

## 5. Ví dụ: hoàn tiền phát sinh ở kỳ sau

Giả sử sao kê tháng 3 đã phát hành với số liệu:

| Nội dung | Số tiền |
|---|---:|
| Số dư đầu kỳ | 10.000.000 VND |
| Ngày 12/03: thanh toán mua hàng | -1.200.000 VND |
| Số dư cuối kỳ tháng 3 | 8.800.000 VND |

Ngày 04/04, ngân hàng nhận khoản refund 300.000 VND từ cửa hàng, tham chiếu giao dịch ngày 12/03. Nếu đây là refund phát sinh mới và được hạch toán ngày 04/04:

| Sao kê tháng 4 | Số tiền |
|---|---:|
| Số dư đầu kỳ | 8.800.000 VND |
| Ngày 04/04: hoàn tiền mua hàng, tham chiếu giao dịch 12/03 | +300.000 VND |
| Số dư cuối kỳ (giả định không có giao dịch khác) | 9.100.000 VND |

Sao kê tháng 3 vẫn thể hiện khoản mua 1.200.000 VND và số dư cuối kỳ 8.800.000 VND. Sao kê tháng 4 thể hiện khoản hoàn 300.000 VND. Tổng biến động qua hai kỳ là nhất quán: khách hàng đã chi 1.200.000 VND và nhận lại 300.000 VND.

Nếu refund là toàn bộ 1.200.000 VND, số dư cuối kỳ tháng 4 trong ví dụ sẽ trở lại 10.000.000 VND. Không xóa dòng mua ở tháng 3; dòng hoàn vẫn cần được thể hiện ở tháng 4.

## 6. Ví dụ: điều chỉnh hồi tố ngày giá trị nhưng hạch toán kỳ hiện tại

Giả sử ngân hàng phát hiện ngày 04/04 rằng một khoản ghi có 500.000 VND thực tế phải có ngày giá trị 28/03 theo chứng từ và quy tắc sản phẩm. Bút toán điều chỉnh được hạch toán ngày 04/04 nhưng có ngày giá trị 28/03.

Có hai tác động cần tách:

- **Tác động số dư ghi sổ:** nếu bút toán vẫn được ghi sổ ngày 04/04, số dư sổ cái tại ngày 31/03 không tự động thay đổi chỉ vì ngày giá trị là 28/03.
- **Tác động lãi/hiệu lực:** nếu điều khoản quy định ngày giá trị 28/03 được dùng để tính lãi, ngân hàng phải tính lại lãi từ mốc đó và ghi nhận khoản chênh lệch theo chính sách.

Trong trường hợp này, sao kê tháng 3 có thể giữ nguyên số dư cuối kỳ 8.800.000 VND; sao kê tháng 4 hiển thị khoản ghi có hạch toán ngày 04/04 và ngày giá trị 28/03. Ngân hàng có thể phát hành thông báo điều chỉnh lãi để giải thích phần ảnh hưởng từ ngày giá trị.

Nếu thay vào đó ngân hàng quyết định bút toán có hiệu lực hồi tố làm thay đổi số dư ghi sổ tại ngày 31/03, phải tính lại số dư cuối kỳ tháng 3 và số dư đầu kỳ tháng 4. Khi sao kê tháng 3 đã phát hành, ngân hàng cần phát hành bản đính chính/thay thế theo chính sách, đồng thời ghi nhận quan hệ giữa bản cũ và bản mới. Không vừa giữ số dư đầu kỳ tháng 4 theo bản cũ vừa ghi số dư cuối kỳ tháng 3 theo bản mới nếu hai số không khớp mà không có khoản chuyển tiếp giải thích.

## 7. Cách trình bày dòng hoàn trả hoặc điều chỉnh trên sao kê

Một dòng hoàn trả/điều chỉnh cần đủ thông tin để khách hàng hiểu tiền đến từ đâu và khoản nào được sửa:

- Ngày giao dịch gốc và mô tả giao dịch gốc.
- Ngày nhận yêu cầu hoàn/điều chỉnh.
- Ngày hạch toán và ngày giá trị của khoản hoàn/điều chỉnh.
- Số tiền, đồng tiền và chiều ghi có/ghi nợ.
- Tên đơn vị chấp nhận thẻ, người gửi hoặc bên liên quan trong phạm vi được phép hiển thị.
- Mã tham chiếu khoản hoàn/điều chỉnh và mã tham chiếu giao dịch gốc.
- Loại sự kiện: refund, reversal, chargeback, điều chỉnh phí/lãi, sửa sai số tiền hoặc ngày giá trị.
- Phí/thuế có liên quan và số tiền ròng khách hàng nhận.
- Trạng thái: đã ghi sổ, đang chờ, tạm thời, đã đảo hoặc đã hoàn tất.

Không nên chỉ ghi mô tả chung như “điều chỉnh” hoặc “hoàn tiền” mà thiếu mã tham chiếu. Nếu thông tin bên thứ ba bị giới hạn, ngân hàng vẫn cần cung cấp đủ dữ liệu để khách hàng nhận diện giao dịch mà không tiết lộ thông tin không được phép.

### Số dư đầu kỳ và cuối kỳ

Sao kê phải bảo đảm phép tính:

\[
\text{Số dư cuối kỳ} = \text{Số dư đầu kỳ} + \sum \text{Ghi có đã hạch toán} - \sum \text{Ghi nợ đã hạch toán}
\]

Phép tính được thực hiện riêng theo từng đồng tiền và theo các giao dịch thuộc phạm vi kỳ theo quy tắc. Khoản giữ, giao dịch đang chờ hoặc thông tin dự kiến không được cộng/trừ như bút toán đã hạch toán; nếu cần hiển thị, phải đặt ở phần riêng và ghi rõ không thuộc số dư sổ cái.

Nếu có bản sao kê thay thế, số dư cuối kỳ bản mới phải khớp với số dư đầu kỳ của kỳ tiếp theo hoặc có bảng điều chỉnh chuyển tiếp giải thích. Nếu chỉ phát hành thông báo bổ sung ở kỳ hiện tại, số dư kỳ cũ vẫn phải được giữ theo phiên bản đã phát hành và khoản bổ sung được ghi ở kỳ hiện tại.

## 8. Phí, lãi và ngoại tệ khi hoàn trả hoặc điều chỉnh

### Phí giao dịch

Hoàn tiền giao dịch gốc không đồng nghĩa mọi khoản phí liên quan được hoàn tự động. Phải xem biểu phí và điều kiện sản phẩm:

- Phí giao dịch đã thu có được hoàn khi giao dịch bị hủy hay không.
- Phí xử lý, phí ngân hàng trung gian hoặc phí chuyển đổi có thuộc khoản hoàn hay không.
- Nếu thu phí sai, ngân hàng phải tạo khoản điều chỉnh phí riêng có tham chiếu.
- Nếu refund chỉ một phần, phí có được tính lại theo số tiền ròng hay vẫn giữ theo sự kiện gốc.

Sao kê phải tách tiền hoàn cho giao dịch mua với khoản hoàn phí nếu hai khoản có bản chất khác nhau. Không gộp thành một dòng khiến khách hàng không thể đối chiếu.

### Lãi tiền gửi và ngày giá trị hồi tố

Nếu điều chỉnh ngày giá trị làm thay đổi số ngày hưởng lãi, ngân hàng phải tính lại lãi theo gốc, lãi suất, cơ sở ngày và khoảng thời gian bị ảnh hưởng. Khoản chênh lệch lãi có thể được ghi ở kỳ hiện tại dù ngày giá trị thuộc kỳ trước. Sao kê cần thể hiện khoản điều chỉnh lãi và giải thích khoảng thời gian tính lại nếu sản phẩm yêu cầu.

Không tự sửa số dư gốc chỉ để bù chênh lệch lãi. Lãi là khoản mục riêng; bút toán điều chỉnh lãi phải liên kết với khoản gửi và kỳ tính lãi liên quan.

### Giao dịch ngoại tệ

Với refund ngoại tệ, số tiền ghi có bằng đồng tiền tài khoản có thể khác số tiền ghi nợ ban đầu do tỷ giá, thời điểm quy đổi, phí hoặc quy tắc mạng thẻ. Sao kê cần hiển thị đồng tiền giao dịch gốc, số tiền refund, đồng tiền tài khoản, tỷ giá áp dụng nếu được cung cấp và khoản phí liên quan. Không giả định refund luôn bằng đúng số tiền VND đã bị ghi nợ ban đầu nếu giao dịch gốc và refund được quy đổi ở hai thời điểm khác nhau.

## 9. Đính chính và phát hành lại sao kê

Khi có căn cứ phải sửa số liệu của kỳ đã phát hành, quy trình đính chính cần kiểm soát:

1. Xác định sai lệch và giao dịch/bút toán liên quan; phân biệt refund mới với sửa sai bút toán cũ.
2. Xác định ảnh hưởng đến số dư sổ cái, số dư khả dụng, lãi, phí, thuế và các kỳ tiếp theo.
3. Xác định phạm vi tài liệu cần sửa: sao kê tài khoản, sao kê thẻ, xác nhận lãi, chứng từ giao dịch hoặc báo cáo liên quan.
4. Phê duyệt điều chỉnh theo thẩm quyền; lưu lý do, chứng từ, người lập/kiểm tra/phê duyệt và thời điểm.
5. Ghi bút toán điều chỉnh có tham chiếu gốc; không xóa bút toán ban đầu.
6. Tính lại số dư đầu/cuối kỳ và các chỉ tiêu bị ảnh hưởng theo quy tắc.
7. Phát hành phiên bản sao kê thay thế hoặc tài liệu bổ sung; đánh dấu bản cũ là đã bị thay thế nhưng vẫn lưu để tra cứu.
8. Thông báo khách hàng về nội dung thay đổi, kỳ bị ảnh hưởng, lý do, số dư trước/sau và cách nhận bản mới.

### Quản lý phiên bản sao kê

Mỗi phiên bản cần lưu:

- Mã tài khoản, kỳ sao kê và đồng tiền.
- Số phiên bản hoặc mã tài liệu duy nhất.
- Thời điểm tạo và thời điểm phát hành.
- Trạng thái bản gốc, bổ sung, đính chính hoặc thay thế.
- Mã phiên bản trước bị thay thế và lý do.
- Dữ liệu giao dịch và số dư đã dùng để tạo bản đó.
- Người/đơn vị phê duyệt nếu là bản đính chính.

Khách hàng và nhân viên có quyền phù hợp phải nhận biết bản nào đang có hiệu lực. Không được để hai bản sao kê có số dư cuối kỳ khác nhau cùng hiển thị là bản chính thức hiện hành mà không có trạng thái phân biệt.

## 10. Ngoại lệ và cách xử lý

| Tình huống | Cách xử lý nghiệp vụ |
|---|---|
| Refund phát sinh sau khi sao kê kỳ gốc đã phát hành | Giữ dòng giao dịch gốc; ghi refund ở kỳ hạch toán hiện tại và liên kết mã gốc, trừ khi có căn cứ đính chính kỳ cũ. |
| Refund một phần nhiều lần | Mỗi lần hoàn có mã và số tiền riêng, cùng liên kết giao dịch gốc; tổng hoàn không vượt số tiền được phép hoàn theo quy tắc. |
| Refund bị gửi lại do timeout | Tra cứu mã yêu cầu/định danh hoàn gốc; không ghi có lần thứ hai cho cùng một khoản hoàn. |
| Hai refund độc lập cùng số tiền | Nếu có hai tham chiếu hoàn hợp lệ và tổng số tiền nằm trong phạm vi được hoàn, ghi nhận hai khoản riêng. |
| Bút toán điều chỉnh có ngày giá trị thuộc kỳ cũ nhưng ngày hạch toán kỳ hiện tại | Hiển thị hai mốc; xác định có thay đổi số dư kỳ cũ hay chỉ thay đổi lãi/hiệu lực. |
| Điều chỉnh hồi tố làm thay đổi số dư cuối kỳ đã phát hành | Phê duyệt tính lại số dư, phát hành sao kê thay thế và lưu liên kết phiên bản. |
| Ngày giá trị thay đổi nhưng số dư ghi sổ không đổi | Giữ số dư sao kê theo bút toán đã hạch toán; trình bày điều chỉnh ngày giá trị và tác động lãi nếu có. |
| Giao dịch gốc bị đảo toàn bộ | Hiển thị bút toán đảo liên kết giao dịch gốc; không xóa dòng gốc khỏi lịch sử. |
| Phí gốc không được hoàn nhưng tiền giao dịch được hoàn | Hiển thị riêng tiền hoàn và phí được giữ lại, kèm căn cứ theo biểu phí/thỏa thuận. |
| Refund ngoại tệ có giá trị quy đổi khác giao dịch gốc | Hiển thị đồng tiền, tỷ giá và phí theo quy tắc; giải thích chênh lệch, không tự điều chỉnh để bằng số VND ban đầu. |
| Giao dịch đang tra soát chưa có kết quả cuối cùng | Hiển thị trạng thái chờ nếu chính sách cho phép; không trình bày như khoản hoàn đã ghi có cuối cùng. |
| Khách hàng khiếu nại sao kê cũ | Tra cứu phiên bản đã phát hành, chứng từ và lịch sử bút toán; trả lời dựa trên dữ liệu và quy tắc tại thời điểm đó. |

## 11. Phân biệt gửi lại yêu cầu hoàn với hai khoản hoàn hợp lệ

Khi đơn vị chấp nhận thẻ hoặc hệ thống xử lý gửi lại yêu cầu refund vì chưa nhận phản hồi, cùng một mã tham chiếu hoàn phải được coi là cùng một yêu cầu. Ngân hàng tra cứu trạng thái và trả lại kết quả đã có; không tạo thêm dòng ghi có hoặc hoàn tiền hai lần.

Hai khoản refund độc lập có thể phát sinh từ một giao dịch mua ban đầu, chẳng hạn cửa hàng hoàn 300.000 VND trước và 200.000 VND sau. Mỗi lần có tham chiếu riêng và được chấp nhận theo quy tắc; sao kê phải thể hiện hai dòng hoặc hai sự kiện riêng, cùng liên kết giao dịch gốc. Cũng có thể có hai khoản hoàn cho hai giao dịch mua khác nhau cùng số tiền. Không dùng riêng số tiền, cửa hàng và ngày gần nhau để kết luận yêu cầu trùng.

Đối với điều chỉnh số dư, một yêu cầu đính chính được gửi lại không được tạo hai bút toán điều chỉnh. Nhưng hai điều chỉnh độc lập đã được phê duyệt, ví dụ hoàn phí và điều chỉnh lãi, có thể cùng tác động đến một tài khoản và phải được ghi nhận riêng. Mỗi sự kiện cần mã riêng, căn cứ riêng và tham chiếu đến khoản gốc liên quan.

Nếu chưa rõ refund đã được ghi có hay chưa, ngân hàng phải tra cứu sổ phụ, clearing, tài khoản thanh toán và mã tham chiếu gốc trước khi gửi lại hoặc tạo bút toán mới. Không tạo khoản ghi có thay thế với mã khác khi kết quả của khoản hoàn ban đầu chưa được xác định.

## 12. Tải cao, độ trễ và tính đúng của sao kê

Khi xử lý số lượng lớn giao dịch hoàn trả và điều chỉnh cuối ngày/cuối kỳ, ngân hàng cần quy định mục tiêu độ trễ cho nhận thông điệp, xác minh tham chiếu gốc, ghi sổ, cập nhật số dư và tạo sao kê. Theo dõi p95/p99 theo từng chặng giúp phân biệt thời gian xử lý giao dịch với thời gian kết xuất tài liệu. Không được phát hành sao kê hoàn tất khi tập bút toán của kỳ chưa đạt trạng thái chốt theo chính sách.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi giao dịch gốc, refund, reversal và adjustment có mã tham chiếu riêng và liên kết được với nhau.
- Một yêu cầu gửi lại cùng mã không tạo thêm bút toán, thay đổi số dư hoặc dòng sao kê thứ hai.
- Hai giao dịch độc lập có mã riêng vẫn được ghi nhận riêng, kể cả cùng số tiền và đối tác.
- Số dư đầu kỳ, tổng ghi nợ, tổng ghi có và số dư cuối kỳ phải cân bằng theo từng đồng tiền.
- Ngày hạch toán và ngày giá trị được lưu riêng; thay đổi một ngày không âm thầm làm thay đổi ngày còn lại.
- Nếu điều chỉnh hồi tố ảnh hưởng số dư kỳ cũ, các kỳ liên quan phải được tính lại theo cùng một phiên bản dữ liệu và quy tắc.
- Nếu chỉ ảnh hưởng lãi, phải tính lại phần lãi liên quan mà không làm sai số dư gốc trên sao kê.
- Sao kê chỉ được gắn trạng thái đã phát hành sau khi số dư và dữ liệu giao dịch đã được chốt; nếu kết quả còn chưa rõ, phải hiển thị trạng thái phù hợp hoặc hoãn phát hành theo quy tắc.
- Việc tạo lại sao kê phải có phiên bản mới và giữ được bản đã phát hành trước đó.

### Đối soát giao dịch chưa rõ kết quả

Ví dụ, ngân hàng nhận thông điệp refund 500.000 VND nhưng kênh xử lý timeout trước khi trả kết quả. Trước khi tạo lại, ngân hàng tra cứu mã tham chiếu hoàn trong hệ thống thẻ, clearing, tài khoản thanh toán và sổ phụ khách hàng.

Nếu refund đã ghi có, trả trạng thái đã xử lý và đưa đúng một dòng vào sao kê theo ngày hạch toán. Nếu thông điệp chưa được chấp nhận hoặc chưa ghi sổ, tiếp tục xử lý cùng tham chiếu gốc. Nếu đã nhận tiền quyết toán nhưng chưa phân bổ đúng tài khoản, theo dõi ở khoản chờ phân bổ và không phát hành dòng ghi có cuối cùng cho khách hàng khi chưa đủ điều kiện. Nếu chưa xác định được kết quả, chuyển tra soát; không tạo refund thứ hai với mã khác.

Trước khi chốt sao kê, cần đối chiếu tổng bút toán trên sổ phụ với sổ cái, dữ liệu clearing và bảng tổng hợp số dư. Các khoản điều chỉnh hồi tố phải được phân loại rõ là thay đổi số dư kỳ trước, thay đổi ngày giá trị hay chỉ là khoản phát sinh kỳ hiện tại.

## 13. Đối soát cuối kỳ và lưu vết

Cuối kỳ, ngân hàng cần đối chiếu:

- Giao dịch gốc đã ghi nợ/ghi có với refund, reversal, chargeback và adjustment tương ứng.
- Tổng số tiền hoàn từng phần và tổng hoàn lũy kế so với số tiền gốc được phép hoàn.
- Ngày giao dịch, ngày hạch toán, ngày giá trị và kỳ sao kê của từng sự kiện.
- Số dư đầu kỳ, các khoản ghi nợ/ghi có đã hạch toán và số dư cuối kỳ.
- Các khoản chờ, khoản giữ và giao dịch chưa rõ kết quả được trình bày riêng, không trộn vào số dư đã hạch toán.
- Điều chỉnh lãi/phí/thuế và bút toán tương ứng.
- Phiên bản sao kê đã phát hành, bản thay thế và lý do phát hành lại.
- Các giao dịch gửi lại, thông điệp trùng và hai giao dịch độc lập.

Một bản sao kê phải truy xuất được dữ liệu nguồn đã dùng để lập, bao gồm mã giao dịch, mã tham chiếu gốc, bút toán, ngày hạch toán/ngày giá trị, quy tắc phân kỳ và phiên bản tài liệu. Nếu số dư thay đổi sau khi phát hành, ngân hàng phải xác định đó là biến động mới ở kỳ sau hay sửa sai kỳ trước và xử lý theo đúng quy trình.

## 14. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Giao dịch mua 1.200.000 VND tháng 3, refund 300.000 VND tháng 4 | Sao kê tháng 3 giữ dòng mua và số dư cuối kỳ ban đầu; sao kê tháng 4 hiển thị refund liên kết giao dịch gốc. |
| Refund toàn bộ phát sinh ở kỳ sau | Giao dịch gốc không bị xóa; khoản hoàn được ghi có ở kỳ phát sinh theo ngày hạch toán và số dư kỳ hiện tại được tính đúng. |
| Refund một phần nhiều lần | Mỗi khoản hoàn được thể hiện riêng; tổng hoàn được kiểm soát theo giao dịch gốc. |
| Điều chỉnh ngày giá trị về kỳ trước nhưng hạch toán kỳ hiện tại | Sao kê hiển thị rõ hai ngày; số dư kỳ cũ chỉ thay đổi nếu bút toán và chính sách thực sự yêu cầu tính lại số dư. |
| Điều chỉnh hồi tố làm thay đổi số dư cuối kỳ cũ | Sao kê kỳ cũ được phát hành bản đính chính/thay thế theo thẩm quyền; số dư đầu kỳ tiếp theo được đối chiếu nhất quán. |
| Chỉ điều chỉnh ngày giá trị để tính lại lãi | Số dư gốc không bị thay đổi ngoài bút toán thực tế; khoản chênh lệch lãi được thể hiện và truy ngược được. |
| Reversal giao dịch chưa ghi nợ cuối cùng | Giải phóng khoản giữ theo quy tắc; không tạo refund như một khoản ghi có sau mua hàng. |
| Giao dịch đã ghi nợ rồi được refund | Hiển thị dòng ghi nợ gốc và dòng ghi có refund riêng, có tham chiếu liên kết. |
| Refund được gửi lại cùng mã sau timeout | Không ghi có hai lần; trả trạng thái của yêu cầu refund gốc. |
| Hai khoản hoàn hợp lệ 300.000 VND và 200.000 VND cho cùng giao dịch gốc | Ghi nhận hai khoản hoàn riêng; tổng hoàn 500.000 VND được đối chiếu với giao dịch gốc. |
| Phí giao dịch không được hoàn nhưng tiền mua được hoàn | Sao kê thể hiện riêng tiền refund và phí được giữ lại theo điều khoản. |
| Refund ngoại tệ có số tiền quy đổi khác giao dịch gốc | Hiển thị số tiền/đồng tiền và tỷ giá theo quy tắc; chênh lệch được giải thích, không tự ép bằng số cũ. |
| Sao kê được phát hành lại | Có phiên bản mới, trạng thái thay thế, lý do, liên kết bản cũ và lịch sử phê duyệt; bản cũ vẫn truy xuất được. |
| Đối soát cuối kỳ | Số dư đầu/cuối kỳ, giao dịch, refund, adjustment, clearing và sổ cái khớp hoặc có sai lệch được phân công xử lý. |

Một sao kê có hoàn trả hoặc điều chỉnh hồi tố được xem là đúng khi khách hàng nhìn thấy đầy đủ giao dịch gốc và sự kiện điều chỉnh, hiểu được khoản nào thuộc kỳ nào, ngày hạch toán và ngày giá trị khác nhau ra sao, số dư nào đã thay đổi và vì sao. Ngân hàng phải chứng minh được phép tính số dư, căn cứ điều chỉnh, liên kết tham chiếu và phiên bản tài liệu đã phát hành, đồng thời không ghi nhận trùng một yêu cầu gửi lại hoặc gộp nhầm hai giao dịch độc lập.
