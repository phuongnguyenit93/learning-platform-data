# Thời điểm báo giá và thời hạn khách hàng được chấp nhận

Trong giao dịch ngoại tệ, tỷ giá hiển thị tại một thời điểm không mặc nhiên là tỷ giá khách hàng được quyền sử dụng vô thời hạn. Ngân hàng phải xác định rõ loại báo giá, thời điểm phát hành, thời hạn hiệu lực, điều kiện khách hàng chấp nhận và mốc tỷ giá được khóa cho giao dịch. Các mốc này quyết định số tiền khách hàng phải trả/nhận, số tiền ghi nợ/ghi có, phí, ngày giá trị và trách nhiệm khi thị trường biến động.

Một yêu cầu xem tỷ giá chưa phải là giao dịch mua bán ngoại tệ. Một báo giá tham khảo chưa chắc là cam kết thực hiện. Một khách hàng bấm nút chấp nhận trên màn hình cũng chưa chắc đã hoàn tất giao dịch nếu còn bước xác thực, phê duyệt hoặc điều kiện cấp vốn. Ngược lại, nếu ngân hàng đã phát hành báo giá chắc chắn và khách hàng chấp nhận hợp lệ trong thời hạn, ngân hàng phải xử lý theo điều kiện đã cam kết; không tự thay tỷ giá chỉ vì thị trường đã dịch chuyển sau thời điểm chấp nhận.

## 1. Các mốc thời gian phải phân biệt

| Mốc | Ý nghĩa nghiệp vụ | Điều cần lưu |
|---|---|---|
| Thời điểm yêu cầu báo giá | Khách hàng yêu cầu ngân hàng cung cấp tỷ giá cho một cặp tiền và số tiền cụ thể. | Thời điểm nhận yêu cầu, kênh, khách hàng, cặp tiền, chiều mua/bán, số tiền và ngày giá trị dự kiến. |
| Thời điểm hình thành giá | Ngân hàng xác định tỷ giá áp dụng dựa trên giá thị trường, spread và điều kiện sản phẩm. | Nguồn giá, thời điểm định giá, loại báo giá và các điều kiện áp dụng. |
| Thời điểm phát hành báo giá | Báo giá được hiển thị/gửi cho khách hàng với mã tham chiếu và thời hạn cụ thể. | Quote ID, tỷ giá, số tiền, phí, thời điểm phát hành và thời điểm hết hạn. |
| Thời điểm khách hàng xem | Khách hàng mở hoặc nhận báo giá. | Có thể khác thời điểm phát hành; việc xem không đồng nghĩa chấp nhận. |
| Thời điểm khách hàng chấp nhận | Khách hàng xác nhận đồng ý giao dịch theo báo giá. | Thời điểm nhận xác nhận tại kênh có thẩm quyền, danh tính và bằng chứng xác thực. |
| Thời điểm ngân hàng xác nhận chấp nhận | Ngân hàng xác nhận yêu cầu đáp ứng điều kiện và đã được ghi nhận theo quy tắc sản phẩm. | Kết quả kiểm tra, trạng thái giao dịch, mã giao dịch/Deal ID và thời điểm xác nhận. |
| Thời điểm khóa tỷ giá | Mốc tỷ giá trở thành giá áp dụng cho giao dịch theo điều kiện đã thỏa thuận. | Tỷ giá khóa, số tiền hai chiều, điều kiện hủy/sửa và nguồn xác nhận. |
| Thời điểm ghi nhận giao dịch (booking) | Giao dịch ngoại tệ được ghi vào sổ nghiệp vụ/treasury hoặc hồ sơ giao dịch khách hàng. | Deal ID, ngày giao dịch, ngày giá trị, trạng thái và tài khoản liên quan. |
| Thời điểm quyết toán/ghi sổ tài khoản | Tiền được ghi nợ/ghi có vào các tài khoản liên quan theo ngày giá trị. | Bút toán, số tiền thực tế, phí, tỷ giá và ngày hạch toán/ngày giá trị. |

Các mốc có thể trùng nhau trong giao dịch tức thời, nhưng không được giả định luôn trùng. Báo giá có thể được phát hành trước; khách hàng chấp nhận sau; ngân hàng kiểm tra hạn mức và số dư; giao dịch được booking; rồi mới đến ngày giá trị và quyết toán.

## 2. Phân biệt báo giá tham khảo và báo giá chắc chắn

| Loại báo giá | Bản chất | Quyền của khách hàng | Cách xử lý khi thị trường thay đổi |
|---|---|---|---|
| Báo giá tham khảo (indicative) | Cho biết mức tỷ giá ước tính tại thời điểm tra cứu; có thể thay đổi trước khi giao dịch được xác nhận. | Khách hàng dùng để tham khảo, chưa có quyền yêu cầu ngân hàng thực hiện đúng mức giá đó trừ khi điều khoản nói khác. | Cần lấy báo giá chắc chắn mới tại thời điểm giao dịch. |
| Báo giá chắc chắn (firm/executable) | Ngân hàng đưa ra tỷ giá có thể được khách hàng chấp nhận trong thời hạn và phạm vi đã nêu. | Khách hàng có thể chấp nhận theo điều kiện về thời hạn, số tiền, cặp tiền, kênh và thẩm quyền. | Nếu chấp nhận hợp lệ trong thời hạn, áp dụng tỷ giá đã cam kết theo điều kiện báo giá. |
| Báo giá có điều kiện | Mức giá chỉ áp dụng nếu đáp ứng điều kiện như số tiền, hạn mức, nguồn tiền, phê duyệt hoặc trạng thái thị trường. | Chỉ được thực hiện khi các điều kiện đã nêu được đáp ứng. | Nếu điều kiện không còn đúng, báo giá có thể hết hiệu lực hoặc cần xác nhận lại theo điều khoản. |
| Báo giá tự động theo luồng giao dịch | Giá được tạo khi khách hàng thực hiện một giao dịch cụ thể, thường gắn với số tiền và thời hạn ngắn. | Chấp nhận qua luồng giao dịch đã xác thực; mức giá và thời gian được lưu cùng giao dịch. | Nếu hết thời hạn trước khi chấp nhận, phải báo giá lại. |

Ngân hàng phải hiển thị rõ loại báo giá. Không dùng một mức giá tham khảo để tạo cảm giác ngân hàng đã cam kết. Nếu giá có thể thay đổi trong lúc khách hàng xem hoặc nhập xác nhận, giao diện và điều khoản cần nêu rõ mốc cuối cùng để chốt giá.

## 3. Cặp tiền, chiều mua/bán và tỷ giá áp dụng

Một tỷ giá chỉ có ý nghĩa khi xác định đúng cặp tiền, chiều giao dịch và quy ước yết giá. Với cặp USD/VND, nếu yết 25.000 VND cho 1 USD thì USD là đồng tiền cơ sở và VND là đồng tiền định giá. Tỷ giá ngân hàng mua USD và tỷ giá ngân hàng bán USD thường khác nhau.

| Khách hàng thực hiện | Góc nhìn ngân hàng | Tỷ giá thường dùng trong bảng hai chiều |
|---|---|---|
| Khách hàng mua USD, trả VND | Ngân hàng bán USD | Giá bán/ask của ngân hàng. |
| Khách hàng bán USD, nhận VND | Ngân hàng mua USD | Giá mua/bid của ngân hàng. |
| Khách hàng mua ngoại tệ khác bằng VND | Ngân hàng bán đồng ngoại tệ đó | Giá bán của ngân hàng cho cặp tiền tương ứng. |
| Khách hàng bán ngoại tệ khác để nhận VND | Ngân hàng mua đồng ngoại tệ đó | Giá mua của ngân hàng cho cặp tiền tương ứng. |

Ví dụ minh họa với bảng giá USD/VND giả định: ngân hàng mua USD ở 24.900 VND/USD và bán USD ở 25.100 VND/USD. Khách hàng mua 1.000 USD phải trả 25.100.000 VND trước phí; khách hàng bán 1.000 USD nhận 24.900.000 VND trước phí. Không áp dụng giá mua cho khách hàng đang mua ngoại tệ hoặc giá bán cho khách hàng đang bán ngoại tệ.

Nếu báo giá dùng cặp tiền khác hoặc yết ngược, ngân hàng phải hiển thị rõ đơn vị tỷ giá, ví dụ “1 USD = 25.100 VND”, tránh chỉ hiển thị con số 25.100 mà không nêu chiều. Với giao dịch quy đổi chéo qua nhiều cặp tiền, phải lưu tỷ giá từng chặng hoặc tỷ giá cuối được cam kết và cách tính spread/phí.

## 4. Thành phần tối thiểu của một báo giá

Một báo giá chỉ có thể được khách hàng chấp nhận chính xác nếu nội dung đủ xác định giao dịch sẽ được thực hiện như thế nào.

| Trường | Ý nghĩa nghiệp vụ |
|---|---|
| Quote ID | Mã duy nhất để tra cứu báo giá và liên kết với giao dịch sau khi chấp nhận. |
| Khách hàng/tài khoản | Chủ thể được báo giá và tài khoản nguồn/đích dự kiến. |
| Cặp tiền | Đồng tiền khách hàng bán và đồng tiền khách hàng mua; nêu rõ quy ước yết giá. |
| Chiều mua/bán | Xác định ngân hàng mua hay bán từng đồng tiền. |
| Số tiền | Nêu rõ số tiền cố định ở phía đồng tiền bán hay đồng tiền mua; nếu số tiền có thể thay đổi thì nêu quy tắc. |
| Tỷ giá | Mức tỷ giá, số chữ số thập phân và đơn vị yết. |
| Số tiền đối ứng | Số tiền dự kiến nhận/trả sau quy đổi trước hoặc sau phí theo cách hiển thị. |
| Phí/thuế | Phí riêng, thuế nếu áp dụng, bên chịu phí và thời điểm thu. |
| Ngày giá trị | Ngày giao/nhận tiền và quy tắc lịch ngày làm việc. |
| Loại báo giá | Indicative, firm hoặc có điều kiện. |
| Thời điểm phát hành | Ngày giờ và múi giờ tạo báo giá. |
| Thời hạn hiệu lực | Thời điểm hết hạn cụ thể hoặc khoảng thời gian được chấp nhận. |
| Điều kiện chấp nhận | Kênh, xác thực, phê duyệt, số tiền tối thiểu/tối đa, nguồn tiền và điều kiện khác. |
| Điều kiện hủy/sửa | Trường hợp báo giá có thể bị hủy, thay thế hoặc cần báo giá lại. |

Nếu khách hàng chỉ nhận được tỷ giá mà không biết số tiền nào được cố định, phí có được trừ vào số tiền nhận hay không, và thời hạn chấp nhận đến lúc nào, giao dịch có thể phát sinh tranh chấp về số tiền thực tế. Các trường này phải được hiển thị trước khi khách hàng xác nhận.

## 5. Thời hạn báo giá và cách xác định hết hiệu lực

Thời hạn báo giá (quote validity) là khoảng thời gian mà khách hàng có thể chấp nhận báo giá theo điều kiện đã nêu. Có thể thể hiện bằng thời điểm hết hạn cụ thể hoặc bộ đếm thời gian, nhưng phải có quy tắc xác định rõ.

| Cách quy định | Ví dụ | Điểm cần làm rõ |
|---|---|---|
| Hết hạn tại thời điểm cố định | Có hiệu lực đến 10:05:00 ngày 15/12/2026, giờ Việt Nam. | Xác định thời điểm nào được dùng để xét chấp nhận: thời điểm máy chủ nhận yêu cầu hay thời điểm khách hàng bấm nút. |
| Có hiệu lực trong một khoảng thời gian | Có hiệu lực 30 giây kể từ lúc phát hành. | Mốc bắt đầu tính thời gian và nguồn đồng hồ có thẩm quyền. |
| Có hiệu lực đến sự kiện cụ thể | Đến giờ cut-off hoặc trước khi thị trường/phiên giao dịch đóng. | Nếu sự kiện xảy ra sớm hơn dự kiến, phải quy định quyền rút báo giá và cách thông báo. |
| Có điều kiện về số tiền | Chỉ áp dụng cho giao dịch từ 10.000 đến 50.000 USD. | Thay đổi số tiền ngoài phạm vi làm báo giá mất hiệu lực hoặc cần giá mới. |

Ngân hàng phải nêu rõ múi giờ và quy tắc biên thời gian. Ví dụ, nếu báo giá có hiệu lực đến 10:05:00, cần quy định chấp nhận tại đúng mốc 10:05:00 có được coi là đúng hạn hay không. Không để các kênh áp dụng quy tắc khác nhau.

Thời hạn ngắn thường được sử dụng cho giao dịch ngoại tệ tức thời do tỷ giá thị trường biến động. Thời hạn cụ thể phụ thuộc sản phẩm, kênh, cặp tiền, thanh khoản, số tiền và chính sách quản trị rủi ro; không có một số giây/phút cố định áp dụng cho mọi ngân hàng.

## 6. Thời điểm khách hàng được coi là đã chấp nhận

Ngân hàng phải xác định sự kiện nào là bằng chứng chấp nhận có hiệu lực. Việc mở màn hình, xem báo giá, nhấn nút nhưng chưa xác thực hoặc gửi một yêu cầu không đầy đủ không mặc nhiên là chấp nhận hợp lệ.

| Kênh | Bằng chứng chấp nhận có thể dùng | Điểm kiểm soát |
|---|---|---|
| Quầy | Chữ ký/xác nhận của khách hàng trên chứng từ hoặc thiết bị, sau khi nhân viên đã cung cấp đầy đủ điều kiện. | Kiểm tra người ký, thẩm quyền và thời điểm ngân hàng nhận xác nhận. |
| Internet/Mobile Banking | Xác nhận giao dịch qua bước xác thực được quy định và máy chủ ngân hàng tiếp nhận yêu cầu hợp lệ. | Lưu Quote ID, nội dung được chấp nhận, thời điểm máy chủ nhận và kết quả xác thực. |
| Ngân hàng doanh nghiệp | Chỉ thị điện tử cùng các cấp phê duyệt theo ma trận quyền. | Xác định báo giá còn hiệu lực đến lúc nào; nếu chờ duyệt quá hạn, phải lấy giá mới trừ khi có thỏa thuận khóa giá trong thời gian duyệt. |
| Giao dịch qua RM/treasury dealer | Ghi nhận xác nhận qua kênh được phép, có xác thực và Deal ID. | Lưu người đại diện, thời điểm, nội dung báo giá và bằng chứng khách hàng đồng ý. |
| API/kênh đối tác | Yêu cầu chấp nhận có chữ ký/xác thực theo thỏa thuận, gắn Quote ID và idempotency/reference. | Xác định thời điểm nhận ở phía ngân hàng và cách xử lý timeout/truyền lại. |

Đối với báo giá firm, điều khoản cần nêu rõ chấp nhận có hiệu lực khi ngân hàng nhận được yêu cầu hợp lệ hay khi ngân hàng gửi xác nhận cuối. Nếu còn điều kiện kiểm tra số dư, hạn mức hoặc phê duyệt, phải phân biệt khách hàng đã gửi yêu cầu chấp nhận với giao dịch đã được ngân hàng xác nhận/booking.

Với khách hàng tổ chức, người lập lệnh có thể không có quyền cam kết giao dịch. Nếu phải có người duyệt, ngân hàng cần xác định thời điểm chấp nhận là khi đủ phê duyệt hay khi người lập gửi lệnh. Nếu báo giá hết hạn trong lúc chờ duyệt, xử lý theo điều khoản đã công bố; không tự áp dụng giá cũ nếu chưa có cam kết khóa giá.

## 7. Khóa tỷ giá và ghi nhận giao dịch

Khóa tỷ giá (rate lock) là việc xác định tỷ giá được dùng cho giao dịch sau khi điều kiện chấp nhận đã đáp ứng. Việc khóa giá phải được phân biệt với việc chỉ hiển thị một báo giá.

Các mô hình thường gặp:

- **Khóa giá khi khách hàng chấp nhận hợp lệ:** nếu báo giá firm còn hiệu lực và khách hàng đáp ứng điều kiện, ngân hàng ghi nhận tỷ giá đã chấp nhận cho giao dịch.
- **Khóa giá sau khi ngân hàng xác nhận:** khách hàng gửi yêu cầu trong thời hạn, ngân hàng kiểm tra số dư/hạn mức và xác nhận deal; tỷ giá được khóa tại sự kiện xác nhận theo điều khoản.
- **Báo giá tham khảo rồi xác nhận giá cuối:** khách hàng yêu cầu giá, sau đó nhận báo giá firm mới và chỉ giao dịch khi chấp nhận giá mới.
- **Khóa giá có điều kiện:** giá được giữ trong thời gian chờ một điều kiện cụ thể, chẳng hạn phê duyệt hoặc cấp vốn, nếu ngân hàng đã cam kết rõ thời hạn và điều kiện duy trì giá.

Khi giao dịch đã được booking, ngân hàng phải lưu tỷ giá, số tiền bán/mua, phí, ngày giao dịch, ngày giá trị và mã giao dịch. Việc thị trường thay đổi sau khi đã khóa giá không tự động làm thay đổi giao dịch; mọi sửa/hủy phải theo điều khoản, có sự đồng ý cần thiết và bút toán điều chỉnh riêng.

Nếu khách hàng thay đổi số tiền, cặp tiền, chiều mua/bán, tài khoản, ngày giá trị hoặc phương thức phí sau khi chấp nhận, đó có thể là một giao dịch sửa đổi hoặc giao dịch mới. Ngân hàng phải xác định báo giá cũ có còn áp dụng không; không dùng Quote ID cũ cho nội dung tài chính khác nếu điều kiện báo giá không cho phép.

## 8. Số dư, hạn mức và quyền phê duyệt tại thời điểm chấp nhận

Báo giá có thể được phát hành trước khi ngân hàng xác nhận khách hàng có đủ tiền hoặc hạn mức. Vì vậy, quy trình cần xác định thời điểm kiểm tra điều kiện tài chính và cách dành riêng nguồn tiền.

Các kiểm tra có thể gồm:

- Số dư khả dụng của đồng tiền khách hàng bán, sau khi trừ hold, phong tỏa và các nghĩa vụ đến hạn.
- Hạn mức giao dịch ngoại tệ theo khách hàng, cặp tiền, kênh, ngày hoặc người dùng.
- Hạn mức tín dụng/line được phép sử dụng nếu giao dịch có cấp tín dụng hoặc thanh toán sau.
- Quyền mua/bán ngoại tệ, mục đích giao dịch và hồ sơ theo loại khách hàng/sản phẩm.
- Quyền lập, xác nhận và phê duyệt của người dùng; nguyên tắc hai người kiểm soát nếu áp dụng.
- Tài khoản nhận đồng tiền mua có đang hoạt động và có thể ghi có không.
- Giới hạn số tiền của báo giá và điều kiện tối thiểu/tối đa.

Nếu ngân hàng giữ tiền khi khách hàng chấp nhận, số dư khả dụng phải giảm đúng một lần. Khi giao dịch được ghi nợ, khoản giữ phải được tiêu thụ/tất toán để không trừ hai lần. Nếu không giữ tiền, ngân hàng phải kiểm tra lại ngay trước khi booking/thực hiện; không dùng kết quả kiểm tra số dư cũ nếu tài khoản đã phát sinh giao dịch khác.

Với khách hàng doanh nghiệp, nếu báo giá được cấp cho người lập nhưng cần phê duyệt của người khác, phải quy định giá còn hiệu lực trong lúc chờ hay phải lấy báo giá mới. Nếu có hạn mức tổng hợp trong ngày, cần tính cả các giao dịch đã booking và các giao dịch đang giữ hạn mức theo chính sách.

## 9. Phí, số tiền ròng và ngày giá trị

Tỷ giá không phải lúc nào cũng là toàn bộ chi phí khách hàng phải trả. Báo giá cần cho biết phí được thu riêng, cộng vào số tiền bán hay trừ khỏi số tiền nhận.

| Cách tính | Ví dụ minh họa | Nội dung cần hiển thị |
|---|---|---|
| Phí thu riêng | Khách hàng trả 25.100.000 VND để mua 1.000 USD, cộng phí 50.000 VND từ tài khoản VND. | Tổng số tiền bị trích là 25.150.000 VND; số USD ghi có là 1.000 USD. |
| Phí trừ vào số tiền nhận | Giao dịch quy đổi tạo ra 1.000 USD trước phí; ngân hàng trừ 5 USD phí. | Số tiền ròng ghi có là 995 USD; phải nêu phí và số tiền trước/sau phí. |
| Phí cộng vào số tiền bán | Số tiền mua ngoại tệ cố định; phí được cộng vào đồng tiền khách hàng thanh toán. | Tổng tiền cần có ở tài khoản nguồn và cách làm tròn. |
| Phí do bên thứ ba khấu trừ | Giao dịch chuyển ngoại tệ có thể chịu phí ngân hàng trung gian/ngân hàng nhận. | Phân biệt phí ngân hàng báo giá với khoản phí bên thứ ba có thể khấu trừ. |

Ngày giá trị (value date) là ngày các đồng tiền được giao/nhận theo quy ước của sản phẩm và thị trường. Báo giá phải nêu ngày giá trị hoặc cách xác định ngày đó. Không mặc định mọi giao dịch spot đều có cùng ngày giá trị; lịch ngày làm việc, đồng tiền, cặp tiền, ngày nghỉ và cut-off có thể làm thay đổi ngày thực hiện.

Nếu báo giá được chấp nhận trước cut-off nhưng giao dịch được booking sau cut-off do lỗi xử lý của ngân hàng, cần áp dụng điều khoản đã công bố về giá và ngày giá trị. Không tự đổi sang ngày giá trị khác hoặc tỷ giá khác mà không có căn cứ và thông báo.

## 10. Báo giá hết hạn trước khi khách hàng chấp nhận

Khi khách hàng gửi chấp nhận sau thời hạn, báo giá cũ không còn được sử dụng nếu điều khoản không quy định ngoại lệ. Ngân hàng cần:

1. Xác định Quote ID và thời điểm hết hạn theo đồng hồ/múi giờ có thẩm quyền.
2. Xác định thời điểm nhận yêu cầu chấp nhận tại kênh ngân hàng, không chỉ dựa vào thời điểm khách hàng bấm nút trên thiết bị.
3. Nếu yêu cầu đến sau hạn, trả trạng thái hết hiệu lực và không booking theo tỷ giá cũ.
4. Cung cấp báo giá mới với Quote ID mới hoặc phiên bản mới, tỷ giá, số tiền đối ứng và thời hạn mới.
5. Chỉ thực hiện khi khách hàng chấp nhận báo giá mới theo đúng quyền và điều kiện.

Không tự động chuyển khách hàng sang tỷ giá mới bất lợi hơn mà không cho họ cơ hội xem và chấp nhận. Nếu điều khoản sản phẩm cho phép một cơ chế tự động cụ thể, cơ chế đó phải được công bố trước và lưu bằng chứng khách hàng đã đồng ý.

### Ví dụ hết hạn

Ngân hàng phát hành báo giá firm mua USD cho khách hàng lúc 09:00:00, có hiệu lực đến 09:00:30. Khách hàng bấm chấp nhận lúc 09:00:29 nhưng thiết bị mất kết nối; ngân hàng chỉ nhận yêu cầu lúc 09:00:34. Nếu điều khoản quy định thời điểm ngân hàng nhận yêu cầu là mốc chấp nhận, báo giá đã hết hạn và ngân hàng không booking theo giá cũ. Ngân hàng trả trạng thái hết hạn và đưa báo giá mới để khách hàng quyết định.

## 11. Chấp nhận đúng hạn nhưng ngân hàng xử lý chậm

Trường hợp khách hàng đã chấp nhận hợp lệ trước khi báo giá hết hạn nhưng phản hồi xác nhận từ ngân hàng đến muộn cần được xử lý khác với trường hợp khách hàng gửi chấp nhận muộn.

Ngân hàng phải xác định điều khoản đã cam kết mốc nào có hiệu lực:

- Nếu chấp nhận có hiệu lực khi ngân hàng nhận yêu cầu hợp lệ trong thời hạn, việc phản hồi/booking chậm do ngân hàng không tự làm mất quyền áp dụng báo giá đã chấp nhận.
- Nếu báo giá chỉ trở thành giao dịch sau khi ngân hàng xác nhận và điều kiện sản phẩm quy định rõ điều đó, cần kiểm tra xem ngân hàng có nghĩa vụ giữ giá trong lúc xác nhận hay không.
- Nếu có lỗi nội bộ khiến giao dịch không được ghi nhận dù yêu cầu hợp lệ đã đến đúng hạn, phải tra soát theo dấu thời gian và bằng chứng; không yêu cầu khách hàng chịu chênh lệch chỉ vì phản hồi nội bộ chậm nếu điều khoản không cho phép.

Ví dụ, báo giá có hiệu lực đến 10:15:00. Máy chủ ngân hàng nhận yêu cầu xác thực hợp lệ lúc 10:14:58, nhưng phản hồi giao dịch được hiển thị lúc 10:15:05. Nếu điều khoản lấy thời điểm nhận yêu cầu hợp lệ làm mốc chấp nhận, phải xử lý theo báo giá đã chấp nhận lúc 10:14:58. Cần lưu cả thời điểm nhận và thời điểm phản hồi để giải quyết khiếu nại.

## 12. Thay đổi điều kiện sau khi báo giá được phát hành

Báo giá có thể không còn áp dụng nếu khách hàng thay đổi một trong các điều kiện cấu thành giá hoặc điều kiện thực hiện.

| Thay đổi | Ảnh hưởng | Cách xử lý |
|---|---|---|
| Thay đổi số tiền | Có thể vượt ngưỡng báo giá hoặc làm thay đổi spread/giá theo quy mô. | Lấy báo giá mới hoặc xác nhận lại theo dải số tiền đã nêu. |
| Đổi cặp tiền/chiều mua bán | Là giao dịch định giá khác. | Không tái sử dụng tỷ giá cũ; phát hành báo giá phù hợp. |
| Đổi tài khoản nguồn/đích | Có thể thay đổi điều kiện số dư, chủ thể, đồng tiền hoặc phí. | Kiểm tra lại quyền, số dư và điều kiện sản phẩm; xác định báo giá còn hiệu lực không. |
| Đổi ngày giá trị | Có thể làm thay đổi giá theo kỳ hạn/lịch thị trường. | Báo giá lại hoặc xác nhận điều kiện ngày giá trị mới. |
| Đổi phương thức phí | Làm thay đổi số tiền ròng hoặc tổng số tiền trích. | Hiển thị lại tổng tiền/phí và lấy chấp nhận mới nếu thay đổi trọng yếu. |
| Đổi mục đích giao dịch/hồ sơ | Có thể ảnh hưởng quyền giao dịch, tuân thủ và phê duyệt. | Rà soát hồ sơ và phê duyệt; không tự tiếp tục trên báo giá cũ nếu điều kiện không còn đúng. |
| Người chấp nhận không có thẩm quyền | Chưa có chấp nhận hợp lệ. | Yêu cầu đúng người/cấp phê duyệt; kiểm tra lại thời hạn báo giá. |

Nếu khách hàng muốn thay đổi số tiền sau khi deal đã được booking, đây có thể là giao dịch bổ sung hoặc hủy/sửa giao dịch gốc theo quy tắc. Không sửa trực tiếp số tiền đã booking mà không lưu phiên bản, chênh lệch và bút toán tương ứng.

## 13. Hết hạn, rút báo giá và gián đoạn thị trường

Ngoài hết hạn theo đồng hồ, báo giá có thể không còn khả dụng do thị trường đóng cửa, thanh khoản suy giảm, biến động bất thường, nguồn giá ngừng cập nhật hoặc điều kiện rủi ro thay đổi. Quyền rút báo giá và cách xử lý phải được quy định trong sản phẩm/điều khoản, đặc biệt với báo giá firm.

| Tình huống | Xử lý nghiệp vụ |
|---|---|
| Hết thời hạn đã nêu | Từ chối chấp nhận theo báo giá cũ; cung cấp giá mới nếu khách hàng vẫn muốn giao dịch. |
| Thị trường/phiên giao dịch đóng | Không phát hành báo giá thực hiện nếu ngân hàng không thể quản trị giá; thông báo thời gian có thể giao dịch lại. |
| Nguồn giá bị gián đoạn hoặc dữ liệu quá cũ | Đánh dấu báo giá không khả dụng; không tiếp tục dùng tỷ giá cũ như giá chắc chắn. |
| Biến động vượt ngưỡng được công bố | Áp dụng quyền tạm dừng/rút báo giá nếu điều khoản cho phép; ghi lý do và thời điểm. |
| Thanh khoản không đủ cho số tiền lớn | Có thể từ chối, chia giao dịch nếu khách hàng đồng ý hoặc đưa ra báo giá khác; không tự thực hiện một phần. |
| Báo giá firm đã được chấp nhận hợp lệ trước sự kiện gián đoạn | Xử lý theo cam kết đã hình thành và điều khoản ngoại lệ; không hồi tố hủy chỉ vì giá thị trường đổi. |

Nếu ngân hàng có quyền rút báo giá firm trước khi khách hàng chấp nhận, phải lưu thời điểm rút và bảo đảm các kênh không tiếp tục hiển thị/cho phép chấp nhận báo giá đã rút. Nếu khách hàng đã chấp nhận trước khi rút có hiệu lực, phải xác định quyền và nghĩa vụ theo điều khoản đã công bố.

## 14. Timeout, gửi lại và hai giao dịch ngoại tệ độc lập

Timeout khi khách hàng chấp nhận báo giá tạo ra rủi ro giao dịch đã được booking nhưng ứng dụng không nhận được phản hồi. Ngân hàng phải tra cứu theo Quote ID, mã yêu cầu chấp nhận và Deal ID trước khi xử lý lại.

| Tình huống | Dấu hiệu | Kết quả đúng |
|---|---|---|
| Gửi lại cùng yêu cầu chấp nhận | Cùng Quote ID, mã yêu cầu/idempotency và cùng nội dung đã xác nhận. | Trả trạng thái giao dịch gốc; không booking, giữ tiền, ghi nợ hoặc thu phí lần hai. |
| Hai giao dịch ngoại tệ độc lập | Hai báo giá/Quote ID hoặc hai chỉ thị riêng, hai bằng chứng chấp nhận. | Kiểm tra số dư/hạn mức riêng và tổng hợp; có thể ghi nhận cả hai nếu hợp lệ. |
| Cùng Quote ID nhưng số tiền/cặp tiền khác | Nội dung chấp nhận không khớp báo giá phát hành. | Từ chối xung đột; phát hành báo giá mới nếu khách hàng muốn thay đổi. |
| Khách hàng gửi lệnh mới khi giao dịch cũ chưa rõ kết quả | Có nguy cơ cùng một ý định bị thực hiện hai lần. | Tra cứu giao dịch gốc và xác minh ý định trước khi nhận lệnh mới. |
| Báo giá cũ hết hạn, khách hàng chấp nhận báo giá mới | Hai Quote ID/phiên bản và hai thời điểm khác nhau. | Chỉ booking theo báo giá mới được chấp nhận; báo giá cũ giữ trạng thái hết hạn. |

Ví dụ: khách hàng yêu cầu mua 10.000 USD theo Quote `Q-1001`, chấp nhận hợp lệ và ngân hàng booking deal `FX-9001`; phản hồi đến ứng dụng bị timeout. Khách hàng gửi lại cùng yêu cầu `Q-1001`. Ngân hàng trả trạng thái `FX-9001`, không mua thêm 10.000 USD và không trích tiền lần hai.

Nếu khách hàng chủ động tạo thêm giao dịch `Q-1002` để mua thêm 5.000 USD và xác nhận riêng, đó là giao dịch độc lập. Ngân hàng phải kiểm tra tổng nhu cầu 15.000 USD, số dư VND, hạn mức ngoại tệ và quyền phê duyệt; không gộp hai giao dịch hoặc coi giao dịch thứ hai là retry.

## 15. Tác động đến số dư và bút toán

Khi giao dịch ngoại tệ được booking và quyết toán, ngân hàng ghi nhận số tiền bán và số tiền mua theo tỷ giá đã chấp nhận. Phí có thể được hạch toán riêng. Sơ đồ dưới đây chỉ minh họa quan hệ số dư; tài khoản kế toán cụ thể tùy hệ thống tài khoản và mô hình kinh doanh của ngân hàng.

Ví dụ khách hàng mua 1.000 USD, tỷ giá firm 25.100 VND/USD, phí 50.000 VND thu riêng:

```text
Tài khoản VND của khách hàng:
  Ghi nợ tiền mua ngoại tệ              25.100.000 VND
  Ghi nợ phí                                50.000 VND
  Tổng giảm số dư                        25.150.000 VND

Tài khoản USD của khách hàng:
  Ghi có tiền mua ngoại tệ                1.000 USD
```

Nếu ngân hàng giữ 25.150.000 VND khi khách hàng chấp nhận, số dư khả dụng giảm ngay nhưng số dư sổ cái chỉ giảm khi ghi nợ. Khi booking/settlement, khoản giữ được tiêu thụ; không trừ khoản giữ thêm lần nữa. Nếu giao dịch bị từ chối trước ghi nợ, giải phóng khoản giữ; nếu đã booking và ghi nợ rồi mới hủy/đảo, phải có bút toán đảo/hoàn riêng theo tỷ giá và điều khoản áp dụng.

Với giao dịch bán 1.000 USD cho ngân hàng theo tỷ giá mua 24.900 VND/USD, tài khoản USD bị ghi nợ 1.000 USD và tài khoản VND được ghi có 24.900.000 VND trước phí. Báo giá cần nêu rõ khách hàng bán đồng tiền nào và nhận đồng tiền nào để tránh đảo chiều bút toán.

## 16. Nhật ký báo giá và xác nhận giao dịch

Để giải quyết tranh chấp về thời hạn, ngân hàng cần lưu dấu vết đủ để tái hiện đúng báo giá mà khách hàng đã thấy và chấp nhận.

Thông tin tối thiểu:

- Quote ID, phiên bản báo giá và mã giao dịch/Deal ID nếu đã booking.
- Khách hàng, tài khoản, kênh, người lập/người chấp nhận/người duyệt.
- Cặp tiền, chiều mua/bán, số tiền cố định, tỷ giá và số tiền đối ứng.
- Phí, bên chịu phí, ngày giá trị và điều kiện giao dịch.
- Loại báo giá, nguồn giá và thời điểm hình thành giá.
- Thời điểm phát hành, thời điểm hết hạn, múi giờ và quy tắc biên thời gian.
- Thời điểm khách hàng xem, gửi xác nhận, máy chủ nhận và ngân hàng phản hồi.
- Kết quả xác thực, phê duyệt, kiểm tra số dư/hạn mức và quyết định booking.
- Mọi lần gửi lại, timeout, báo giá mới, hủy/rút báo giá và lý do.
- Bút toán giữ, ghi nợ, ghi có, phí, đảo/hoàn và ngày hạch toán/ngày giá trị.

Nếu khách hàng chấp nhận qua nhiều kênh, cần xác định một yêu cầu nào là yêu cầu có hiệu lực và ngăn hai kênh cùng booking một Quote ID. Không xóa báo giá hết hạn hoặc ghi đè giá cũ; lịch sử phải cho phép chứng minh báo giá nào được hiển thị, báo giá nào được chấp nhận và giao dịch nào được booking.

## 17. Ngoại lệ thường gặp

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Khách hàng chấp nhận sau khi báo giá hết hạn | Quote ID, thời điểm hết hạn và thời điểm máy chủ nhận. | Từ chối báo giá cũ; cung cấp giá mới để khách hàng quyết định. |
| Khách hàng bấm trước hạn nhưng máy chủ nhận sau hạn | Dấu thời gian thiết bị, máy chủ và điều khoản xác định mốc chấp nhận. | Áp dụng đúng mốc đã công bố; không suy diễn từ thời gian bấm nếu điều khoản lấy thời điểm ngân hàng nhận. |
| Khách hàng chấp nhận đúng ranh giới hết hạn | Quy tắc bao gồm/không bao gồm thời điểm cuối. | Mọi kênh áp dụng thống nhất và có bằng chứng thời gian. |
| Khách hàng chấp nhận đúng hạn nhưng phản hồi ngân hàng chậm | Thời điểm nhận yêu cầu hợp lệ và điều khoản khóa giá. | Xử lý theo mốc cam kết; không tự đổi giá do phản hồi chậm nội bộ. |
| Báo giá chỉ là indicative | Nội dung hiển thị và điều khoản. | Không booking như firm quote; yêu cầu giá chắc chắn trước khi giao dịch. |
| Báo giá firm nhưng số tiền thay đổi | Quote ID, dải số tiền và nội dung khách hàng xác nhận. | Từ chối nội dung ngoài phạm vi hoặc phát hành báo giá mới. |
| Người lập doanh nghiệp chấp nhận nhưng chưa đủ phê duyệt | Ma trận quyền và thời hạn báo giá. | Chỉ coi là giao dịch được chấp nhận theo quy tắc đủ thẩm quyền; nếu giá hết hạn thì báo giá lại trừ khi đã khóa giá hợp lệ. |
| Số dư không đủ tại thời điểm chấp nhận | Số dư khả dụng, hold, phí và hạn mức. | Từ chối/không booking hoặc giữ tiền theo điều khoản; không ghi nợ vượt khả năng. |
| Nguồn giá bị gián đoạn | Tuổi dữ liệu, nguồn giá và trạng thái thị trường. | Không tiếp tục dùng giá cũ như giá chắc chắn nếu điều kiện không cho phép. |
| Thị trường đóng hoặc thanh khoản không đủ | Lịch giao dịch, ngày nghỉ và hạn mức số tiền. | Không nhận giao dịch ngoài phạm vi; thông báo và báo giá lại khi khả dụng. |
| Timeout sau khi chấp nhận | Quote ID, mã yêu cầu, Deal ID, bút toán và trạng thái. | Tra cứu lệnh gốc; không booking hoặc trích tiền lần hai. |
| Hai giao dịch độc lập cùng cặp tiền/số tiền | Hai báo giá và hai bằng chứng chấp nhận riêng. | Kiểm tra tổng số dư/hạn mức; xử lý từng giao dịch. |
| Hủy giao dịch sau khi khóa tỷ giá | Trạng thái booking, ngày giá trị, chi phí unwind và điều khoản. | Xử lý hủy theo thỏa thuận; công bố phí/chênh lệch hợp lệ, không xóa deal gốc. |
| Sai ngày giá trị sau chấp nhận | Quote ID, lịch ngày làm việc và ngày đã xác nhận. | Sửa theo thỏa thuận và phê duyệt; tính lại phí/lãi nếu có căn cứ. |
| Báo giá bị rút nhưng vẫn còn trên kênh khác | Thời điểm rút và trạng thái cache/hiển thị từng kênh. | Ngăn chấp nhận báo giá đã rút; xử lý yêu cầu đến trong khoảng chuyển tiếp theo điều khoản. |

## 18. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Khách hàng chấp nhận báo giá firm đúng hạn

Ngân hàng phát hành Quote `Q-2001` lúc 09:30:00 cho khách hàng mua 2.000 USD, giá bán 25.100 VND/USD, phí 40.000 VND thu riêng. Báo giá có hiệu lực đến 09:30:30. Khách hàng xác thực và máy chủ ngân hàng nhận yêu cầu hợp lệ lúc 09:30:22; số dư VND và hạn mức đủ.

Ngân hàng xác nhận deal theo tỷ giá 25.100, ghi nhận số tiền mua 2.000 USD tương ứng 50.200.000 VND, phí 40.000 VND và ngày giá trị đã nêu. Nếu ngân hàng phản hồi đến ứng dụng lúc 09:30:35, thời điểm phản hồi muộn không làm thay đổi giá nếu điều khoản quy định chấp nhận có hiệu lực khi ngân hàng nhận yêu cầu hợp lệ lúc 09:30:22.

### Ví dụ B: Khách hàng chấp nhận sau khi báo giá hết hạn

Quote `Q-2002` được phát hành lúc 10:00:00, hết hạn lúc 10:00:20. Máy chủ ngân hàng nhận yêu cầu chấp nhận lúc 10:00:24. Ngân hàng đánh dấu báo giá hết hạn, không booking theo giá cũ và hiển thị báo giá mới `Q-2003` với tỷ giá/thời hạn mới. Khách hàng phải xem và chấp nhận `Q-2003` nếu vẫn muốn giao dịch.

### Ví dụ C: Hai giao dịch ngoại tệ độc lập cùng chiều

Khách hàng tạo Quote `Q-3001` mua 5.000 USD và Quote `Q-3002` mua thêm 3.000 USD, xác nhận riêng từng giao dịch. Đây là hai giao dịch độc lập. Ngân hàng kiểm tra tổng nhu cầu 8.000 USD, số dư VND, hạn mức và quyền phê duyệt; mỗi giao dịch có Deal ID và bút toán riêng. Nếu `Q-3001` bị gửi lại cùng mã sau timeout, lần gửi lại chỉ trả trạng thái deal gốc và không mua thêm 5.000 USD.

### Ví dụ D: Khách hàng doanh nghiệp chờ phê duyệt

Người lập tạo yêu cầu mua 100.000 USD và nhận báo giá firm có thời hạn 60 giây. Chính sách doanh nghiệp yêu cầu người duyệt thứ hai. Nếu báo giá không có điều khoản giữ giá trong lúc chờ duyệt, ngân hàng phải lấy báo giá mới khi phê duyệt đến sau thời hạn. Nếu sản phẩm có thỏa thuận khóa giá trong một khoảng chờ duyệt, phải kiểm tra đúng điều kiện, hạn mức và thời điểm kết thúc khóa giá.

### Ví dụ E: Khách hàng đổi số tiền sau khi nhận báo giá

Khách hàng nhận báo giá mua 10.000 USD, sau đó sửa số tiền thành 15.000 USD trước khi xác nhận. Nếu báo giá chỉ áp dụng cho đúng 10.000 USD, ngân hàng không được dùng tỷ giá cũ cho 15.000 USD; cần phát hành báo giá mới hoặc áp dụng dải giá đã được nêu rõ trong báo giá ban đầu.

## 19. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận thời điểm báo giá và thời hạn khách hàng được chấp nhận. Thời lượng hiệu lực, spread, phí, cut-off, ngày giá trị và điều kiện rút báo giá phải lấy từ sản phẩm và chính sách ngân hàng có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Khách hàng yêu cầu báo giá cho một cặp tiền. | Ghi nhận đúng khách hàng, cặp tiền, chiều mua/bán, số tiền và ngày giá trị dự kiến. |
| AC-02 | Ngân hàng phát hành báo giá. | Có Quote ID, loại báo giá, tỷ giá, đơn vị yết, số tiền đối ứng, phí, thời điểm phát hành và hết hạn. |
| AC-03 | Báo giá là indicative. | Hiển thị rõ tính tham khảo; không booking như cam kết firm. |
| AC-04 | Báo giá là firm và còn hiệu lực. | Khách hàng có thể chấp nhận theo đúng số tiền, cặp tiền, kênh và điều kiện đã nêu. |
| AC-05 | Khách hàng mua ngoại tệ từ ngân hàng. | Áp dụng đúng giá bán/ask của ngân hàng theo quy ước yết giá. |
| AC-06 | Khách hàng bán ngoại tệ cho ngân hàng. | Áp dụng đúng giá mua/bid của ngân hàng theo quy ước yết giá. |
| AC-07 | Khách hàng chấp nhận trước thời điểm hết hạn. | Xét theo mốc chấp nhận có thẩm quyền đã công bố; lưu dấu thời gian và bằng chứng xác thực. |
| AC-08 | Khách hàng chấp nhận sau thời điểm hết hạn. | Không booking theo báo giá cũ; cung cấp báo giá mới để khách hàng quyết định. |
| AC-09 | Yêu cầu đến đúng ranh giới thời hạn. | Áp dụng thống nhất quy tắc biên thời gian và múi giờ trên các kênh. |
| AC-10 | Khách hàng chấp nhận đúng hạn nhưng phản hồi ngân hàng chậm. | Xử lý theo điều khoản về thời điểm chấp nhận/khóa giá; không tự đổi tỷ giá nếu ngân hàng đã nhận hợp lệ đúng hạn. |
| AC-11 | Khách hàng doanh nghiệp cần phê duyệt bổ sung. | Kiểm tra người lập/người duyệt và thời hạn; nếu hết hạn khi chưa có chấp nhận đủ thẩm quyền thì báo giá lại trừ khi đã có cơ chế khóa giá hợp lệ. |
| AC-12 | Số tiền/cặp tiền/chiều giao dịch thay đổi sau khi phát hành. | Từ chối dùng báo giá cũ ngoài phạm vi hoặc phát hành báo giá mới. |
| AC-13 | Phí thu riêng hoặc trừ vào số tiền nhận. | Hiển thị tổng số tiền trích, số tiền ròng nhận và phí theo đúng cách thu. |
| AC-14 | Giao dịch có ngày giá trị tương lai/khác ngày giao dịch. | Lưu và hiển thị đúng ngày giá trị theo lịch và điều khoản. |
| AC-15 | Số dư/hạn mức không đủ tại thời điểm thực hiện. | Từ chối/không booking hoặc xử lý theo cơ chế giữ vốn đã công bố; không ghi nợ vượt điều kiện. |
| AC-16 | Báo giá hết hạn hoặc nguồn giá không còn hợp lệ. | Không tiếp tục dùng tỷ giá cũ; lưu lý do và cung cấp báo giá mới khi có thể. |
| AC-17 | Timeout sau khi khách hàng chấp nhận cùng Quote ID. | Tra cứu giao dịch gốc; chỉ một Deal ID, một lần giữ/ghi nợ/thu phí. |
| AC-18 | Hai giao dịch ngoại tệ độc lập có hai báo giá và hai xác nhận. | Xử lý riêng từng giao dịch, kiểm tra tổng số dư/hạn mức và tạo bút toán riêng. |
| AC-19 | Tải cao làm nhiều yêu cầu chấp nhận đến gần thời điểm hết hạn. | Độ trễ p95/p99 đạt mục tiêu; quyết định dựa trên thời điểm nhận có thẩm quyền, không tạo deal trùng hoặc áp giá sai. |
| AC-20 | Đối soát cuối ngày báo giá và giao dịch đã chấp nhận. | Khớp Quote ID, Deal ID, tỷ giá, thời hạn, người chấp nhận/phê duyệt, số tiền hai chiều, phí, hold, bút toán và ngày giá trị. |

Một báo giá chỉ được coi là đã được khách hàng chấp nhận khi ngân hàng xác định được đúng loại báo giá, nội dung được chấp nhận, thẩm quyền của người xác nhận và thời điểm nhận hợp lệ theo điều khoản. Nếu chấp nhận đúng hạn, giao dịch phải được xử lý theo cơ chế khóa giá đã cam kết; nếu chấp nhận sau hạn hoặc thay đổi điều kiện, cần báo giá mới. Mỗi báo giá/giao dịch phải có định danh và dấu vết riêng: gửi lại cùng yêu cầu chỉ trả kết quả gốc, còn hai giao dịch ngoại tệ độc lập được chấp nhận riêng phải được kiểm tra số dư/hạn mức và ghi nhận riêng.
