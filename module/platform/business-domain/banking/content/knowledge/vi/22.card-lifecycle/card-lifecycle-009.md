# Thay đổi tài khoản liên kết và nghĩa vụ còn tồn tại

Thay đổi tài khoản liên kết của thẻ là việc cập nhật tài khoản ngân hàng được dùng cho một hoặc nhiều mục đích của thẻ, chẳng hạn tài khoản nguồn để cấp tiền cho giao dịch thẻ ghi nợ, tài khoản nhận tiền hoàn, hoặc tài khoản thanh toán dư nợ thẻ tín dụng tự động. Việc đổi liên kết có thể áp dụng cho giao dịch phát sinh trong tương lai, nhưng không tự động thay đổi các nghĩa vụ đã hình thành từ giao dịch trước thời điểm hiệu lực.

Ngân hàng phải xác định rõ **loại thẻ**, **mục đích của tài khoản liên kết**, **thời điểm đổi có hiệu lực** và **trạng thái từng giao dịch đang tồn tại**. Một giao dịch thẻ đã được cấp phép trên tài khoản cũ có thể được quyết toán sau ngày đổi; khoản giữ tiền, phí, lãi, trả góp, hoàn tiền hoặc tranh chấp cũng có thể tiếp tục tồn tại. Không được coi việc đổi tài khoản liên kết là xóa nghĩa vụ cũ hoặc chuyển mọi khoản đang chờ sang tài khoản mới.

## 1. Tài khoản liên kết có thể phục vụ những mục đích nào?

Trước khi xử lý yêu cầu, cần xác định tài khoản được liên kết để làm gì. Cùng một thẻ có thể có nhiều quan hệ tài khoản khác nhau tùy sản phẩm.

| Loại quan hệ | Mục đích | Ảnh hưởng khi thay đổi |
|---|---|---|
| Tài khoản nguồn của thẻ ghi nợ | Tài khoản tiền gửi bị giữ tiền/ghi nợ khi chủ thẻ mua hàng, rút tiền hoặc thanh toán. | Các giao dịch mới sau thời điểm hiệu lực dùng tài khoản mới; giao dịch đã cấp phép trên tài khoản cũ tiếp tục được đối chiếu và quyết toán theo quy tắc của giao dịch đó. |
| Tài khoản nguồn của thẻ trả trước | Tài khoản dùng để nạp tiền hoặc tự động bổ sung số dư thẻ. | Thay đổi nguồn nạp cho các lần nạp sau; số dư đã có trên thẻ trả trước và giao dịch đang chờ vẫn được quản lý riêng. |
| Tài khoản thanh toán dư nợ thẻ tín dụng | Tài khoản tiền gửi được trích tự động để trả dư nợ sao kê hoặc khoản đến hạn. | Chỉ thay đổi nguồn trích nợ cho kỳ thanh toán có hiệu lực; dư nợ thẻ tín dụng vẫn nằm trên tài khoản thẻ. |
| Tài khoản nhận tiền hoàn | Tài khoản dự kiến nhận khoản hoàn từ giao dịch thẻ, tùy sản phẩm và quy tắc mạng. | Cần xác định hoàn tiền theo giao dịch gốc, theo tài khoản thẻ hay theo tài khoản nhận tiền mới; không tự đổi đích hoàn của giao dịch đã phát sinh. |
| Tài khoản liên kết với thẻ phụ | Tài khoản chịu tác động của giao dịch do thẻ phụ phát sinh, có thể là tài khoản chung hoặc tài khoản riêng. | Phải xác định phạm vi đổi áp dụng cho thẻ chính, từng thẻ phụ hay toàn bộ nhóm thẻ. |

Không dùng cụm từ “tài khoản liên kết” mà không nêu mục đích. Đổi tài khoản nguồn của thẻ ghi nợ khác với đổi tài khoản trích nợ tự động của thẻ tín dụng. Với thẻ tín dụng, giao dịch mua hàng tạo dư nợ trên tài khoản thẻ; tài khoản ngân hàng liên kết chỉ là nguồn tiền để thanh toán dư nợ theo lịch.

## 2. Phân biệt thẻ ghi nợ, thẻ tín dụng và thẻ trả trước

| Loại thẻ | Nơi ghi nhận nghĩa vụ mua hàng | Vai trò tài khoản ngân hàng liên kết | Điều còn tồn tại sau khi đổi liên kết |
|---|---|---|---|
| Thẻ ghi nợ (debit) | Thường là tài khoản tiền gửi liên kết, thông qua khoản giữ và bút toán ghi nợ. | Cấp tiền trực tiếp cho giao dịch; số dư khả dụng bị ảnh hưởng khi cấp phép/giữ tiền. | Giao dịch đã giữ tiền, giao dịch offline/chưa quyết toán, phí, hoàn tiền và tranh chấp gắn với giao dịch gốc. |
| Thẻ tín dụng (credit) | Tài khoản thẻ tín dụng/phải thu chủ thẻ. | Thường là nguồn trích nợ tự động để trả dư nợ, không phải tài khoản ghi nợ từng giao dịch mua hàng. | Dư nợ đã phát sinh, lãi, phí, trả góp, giao dịch chờ ghi sổ và nghĩa vụ đến hạn vẫn thuộc tài khoản thẻ. |
| Thẻ trả trước (prepaid) | Sổ số dư trả trước hoặc tài khoản tiền điện tử/giá trị lưu trữ theo sản phẩm. | Có thể dùng để nạp hoặc tự động bổ sung tiền. | Số dư thẻ, giao dịch đang chờ, khoản hoàn và tranh chấp vẫn phải được xử lý theo hồ sơ thẻ. |

Ví dụ: chủ thẻ ghi nợ đổi tài khoản nguồn từ tài khoản A sang B. Giao dịch mua hàng đã được cấp phép trên A trước thời điểm đổi vẫn có thể được ghi nợ A khi quyết toán. Với thẻ tín dụng, chủ thẻ đổi tài khoản trích nợ dư nợ từ A sang B; giao dịch mua hàng trước và sau thời điểm đổi vẫn ghi nhận trên tài khoản thẻ tín dụng, còn B chỉ được dùng để trích tiền trả nợ cho các kỳ áp dụng sau ngày hiệu lực.

## 3. Xác định thời điểm thay đổi có hiệu lực

Yêu cầu đổi tài khoản cần có thời điểm hiệu lực rõ ràng. Thời điểm khách hàng gửi yêu cầu, thời điểm ngân hàng phê duyệt, thời điểm cập nhật hồ sơ thẻ và thời điểm hệ thống cấp phép sử dụng liên kết mới có thể khác nhau.

| Mốc | Ý nghĩa | Điều cần kiểm soát |
|---|---|---|
| Tiếp nhận yêu cầu | Ngân hàng nhận đề nghị đổi tài khoản. | Lưu người yêu cầu, thẻ, tài khoản cũ/mới, thời điểm và mã yêu cầu. |
| Xác minh chủ thể | Kiểm tra chủ thẻ/chủ tài khoản hoặc người đại diện có quyền yêu cầu. | Không thay đổi liên kết chỉ dựa trên yêu cầu chưa xác thực. |
| Kiểm tra tài khoản mới | Kiểm tra trạng thái, quyền sở hữu/ủy quyền, đồng tiền và khả năng dùng cho sản phẩm. | Không liên kết tài khoản không đủ điều kiện hoặc thuộc chủ thể không được phép. |
| Phê duyệt | Người có thẩm quyền chấp thuận thay đổi theo chính sách. | Lưu phiên bản thông tin đã duyệt và phạm vi thẻ bị ảnh hưởng. |
| Cập nhật liên kết | Hồ sơ thẻ và các hệ thống liên quan nhận tài khoản mới. | Đảm bảo cập nhật nhất quán trước khi cho giao dịch mới dùng liên kết mới. |
| Thời điểm hiệu lực | Mốc từ đó giao dịch mới được định tuyến đến tài khoản mới. | Xác định theo thời gian và múi giờ của ngân hàng; không áp dụng hồi tố nếu không có căn cứ. |
| Xác nhận khách hàng | Thông báo thay đổi thành công hoặc thời điểm bắt đầu áp dụng. | Không báo đã đổi nếu hệ thống cấp phép vẫn dùng tài khoản cũ. |

Ngân hàng cần quy định thay đổi có hiệu lực ngay sau khi cập nhật thành công hay từ đầu ngày/chu kỳ tiếp theo. Nếu có giao dịch đang xử lý đúng lúc chuyển đổi, phải có quy tắc xác định tài khoản áp dụng dựa trên thời điểm cấp phép hoặc mốc nghiệp vụ được công bố. Không để cùng một giao dịch bị giữ ở tài khoản cũ và tài khoản mới.

## 4. Điều kiện của tài khoản mới

Không phải mọi tài khoản tiền gửi đều có thể liên kết với mọi loại thẻ. Tài khoản mới cần đáp ứng điều kiện của sản phẩm và thỏa thuận với chủ thẻ.

| Điều kiện | Câu hỏi kiểm tra | Kết quả không đạt |
|---|---|---|
| Quyền sở hữu/ủy quyền | Tài khoản có thuộc chủ thẻ hoặc chủ thể được phép sử dụng theo hợp đồng không? | Từ chối hoặc yêu cầu hồ sơ ủy quyền hợp lệ. |
| Trạng thái tài khoản | Tài khoản đang hoạt động, không bị đóng/phong tỏa toàn bộ hoặc hạn chế ghi nợ trái với mục đích liên kết? | Không cho liên kết hoặc chỉ cho phép khi phạm vi hạn chế phù hợp. |
| Loại tài khoản | Tài khoản thanh toán, tài khoản chuyên dùng hay tài khoản tiết kiệm có được dùng làm nguồn/đích theo sản phẩm không? | Từ chối nếu sản phẩm không hỗ trợ. |
| Đồng tiền | Đồng tiền tài khoản có phù hợp loại thẻ và giao dịch không? | Xác định quy tắc quy đổi/phí hoặc từ chối nếu không hỗ trợ. |
| Hạn mức và số dư | Có đủ số dư/hạn mức nếu cần xác thực hoặc thu phí liên kết? | Không ghi nợ vượt khả năng; thông báo khoản cần bổ sung nếu có. |
| Đồng chủ tài khoản | Có cần sự đồng ý của các chủ tài khoản hoặc người đại diện không? | Chờ xác nhận bổ sung theo hợp đồng. |
| Tài khoản doanh nghiệp | Người yêu cầu có quyền thay đổi tài khoản nguồn của thẻ công ty không? | Chuyển phê duyệt theo ma trận quyền doanh nghiệp. |
| Hạn chế tuân thủ | Tài khoản/thẻ có bị hạn chế do rà soát, lệnh phong tỏa hoặc quy định khác không? | Giữ nguyên trạng thái và chuyển đúng đơn vị có thẩm quyền. |

Nếu tài khoản mới khác chủ thể với tài khoản cũ, phải xác minh quyền sử dụng và cơ sở pháp lý. Không tự chuyển nghĩa vụ của một cá nhân sang tài khoản của người khác chỉ vì người đó đề nghị hoặc có quan hệ gia đình/doanh nghiệp.

## 5. Phân loại giao dịch thẻ tại thời điểm đổi tài khoản

Giao dịch thẻ có vòng đời nhiều bước. Một giao dịch đã được cấp phép chưa chắc đã được ghi sổ; một giao dịch đã ghi sổ có thể còn tranh chấp hoặc hoàn tiền về sau.

| Trạng thái giao dịch | Ý nghĩa | Cách xử lý khi đổi tài khoản |
|---|---|---|
| Chưa phát sinh | Chưa có giao dịch thẻ. | Giao dịch mới sau thời điểm hiệu lực dùng liên kết mới. |
| Authorization pending/đã cấp phép, đang giữ tiền | Ngân hàng đã chấp thuận và có thể đã giữ số tiền trên tài khoản nguồn. | Giữ quan hệ với tài khoản cũ và tham chiếu cấp phép; khi clearing đến, xử lý theo giao dịch gốc. |
| Reversal/void đang chờ | Có thông điệp đảo/hủy cấp phép nhưng hold có thể chưa được giải phóng. | Đối chiếu reversal với authorization gốc; giải phóng đúng khoản giữ ở tài khoản cũ. |
| Clearing/presentment đang chờ | Đơn vị chấp nhận thẻ đã gửi dữ liệu quyết toán; có thể đến sau ngày đổi liên kết. | Gắn presentment với authorization/giao dịch gốc; không tự chuyển sang tài khoản mới. |
| Đã ghi sổ (posted) | Giao dịch đã được hạch toán vào tài khoản nguồn hoặc tài khoản thẻ. | Giữ bút toán và lịch sử trên tài khoản/tài khoản thẻ ban đầu; xử lý điều chỉnh bằng bút toán riêng. |
| Giao dịch offline/chưa có authorization trực tuyến | Giao dịch có thể được gửi đến sau khi thẻ đã đổi liên kết. | Áp dụng quy tắc sản phẩm và trách nhiệm đã thỏa thuận; xác định tài khoản chịu giao dịch theo thời điểm/quy tắc offline. |
| Hoàn tiền (refund) đang chờ | Đơn vị chấp nhận thẻ đã khởi tạo hoàn tiền. | Liên kết với giao dịch mua gốc; xử lý vào tài khoản thẻ/tài khoản gốc hoặc cơ chế thay thế đã công bố. |
| Dispute/chargeback | Chủ thẻ khiếu nại hoặc ngân hàng khởi tạo tranh chấp. | Tiếp tục theo dõi hồ sơ và bút toán trên giao dịch gốc; đổi tài khoản không làm đóng tranh chấp. |
| Trả góp/dư nợ còn lại | Khoản nợ hoặc lịch trả góp đã được hình thành. | Giữ nghĩa vụ trên tài khoản thẻ; nếu đổi tài khoản trích nợ thì chỉ thay nguồn thanh toán các kỳ theo hiệu lực. |

Trạng thái giao dịch cần được tra cứu theo mã giao dịch, mã authorization, RRN/STAN hoặc tham chiếu tương đương, mã clearing và bút toán. Không chỉ dựa vào ngày giao dịch hiển thị trên ứng dụng.

## 6. Giao dịch đã cấp phép nhưng chưa quyết toán

Đây là trường hợp dễ phát sinh sai lệch nhất khi đổi tài khoản thẻ ghi nợ. Ngân hàng có thể đã giảm số dư khả dụng của tài khoản cũ bằng một khoản giữ, nhưng đơn vị chấp nhận thẻ chỉ gửi presentment sau đó.

Ví dụ: ngày 10, thẻ ghi nợ liên kết với tài khoản A mua hàng 2.000.000 đồng. Ngân hàng cấp phép và giữ 2.000.000 đồng trên A. Ngày 11, khách hàng đổi thẻ sang tài khoản B. Ngày 13, ngân hàng nhận clearing/presentment của giao dịch ngày 10.

Xử lý đúng:

- Authorization ngày 10 tiếp tục gắn với tài khoản A và khoản giữ 2.000.000 đồng.
- Khi presentment khớp, ngân hàng tiêu thụ khoản giữ và ghi nợ A theo số tiền quyết toán thực tế.
- Tài khoản B không bị giữ hoặc ghi nợ cho giao dịch ngày 10 chỉ vì liên kết hiện tại đã đổi.
- Nếu số tiền presentment khác số tiền authorization do tiền tip, tỷ giá hoặc điều chỉnh hợp lệ, phần chênh lệch được xử lý theo quy tắc mạng và số dư/hạn mức của giao dịch gốc.
- Nếu authorization bị đảo/hết hạn nhưng presentment vẫn đến, ngân hàng xử lý theo quy tắc giao dịch muộn/offline và chính sách sản phẩm; không tự gắn sang B.

Nếu ngân hàng không thể tiếp tục ghi nợ tài khoản A vì tài khoản đã đóng, cần áp dụng cơ chế đã thỏa thuận: giữ khoản phải thu, tài khoản chờ/receivable hoặc yêu cầu khách hàng thanh toán qua phương thức hợp lệ. Chỉ được dùng B làm nguồn thay thế nếu hợp đồng, sự đồng ý và quy trình cho phép; không tự động chuyển khoản nợ từ A sang B.

## 7. Giao dịch đã ghi sổ trên tài khoản cũ

Giao dịch đã ghi sổ có bút toán và ngày giá trị riêng. Đổi tài khoản liên kết không được viết lại lịch sử để làm giao dịch cũ xuất hiện như thể đã phát sinh trên tài khoản mới.

Với thẻ ghi nợ, giao dịch đã posted vẫn là khoản ghi nợ trên tài khoản A. Nếu sau đó có điều chỉnh, hoàn tiền hoặc chargeback, phải liên kết điều chỉnh với giao dịch gốc và áp dụng quy tắc ghi có/ghi nợ tương ứng. Nếu A đã đóng, cần cơ chế tiếp nhận khoản hoàn hoặc thu khoản phải thu mà không làm mất dấu giao dịch gốc.

Với thẻ tín dụng, giao dịch mua hàng đã ghi sổ nằm trong dư nợ tài khoản thẻ. Đổi tài khoản thanh toán tự động từ A sang B không chuyển khoản mua hàng sang tài khoản tiền gửi B; nghĩa vụ vẫn nằm trên thẻ tín dụng và được trả bằng nguồn B theo lịch mới nếu điều kiện được đáp ứng.

## 8. Khoản giữ, reversal và giải phóng số dư khả dụng

Khoản giữ authorization thường làm giảm số dư khả dụng nhưng chưa phải bút toán ghi nợ cuối cùng. Khi đổi tài khoản, khoản giữ phải tiếp tục gắn với tài khoản đã được dùng tại thời điểm cấp phép.

| Sự kiện | Tài khoản cũ A | Tài khoản mới B |
|---|---|---|
| Trước giao dịch | Số dư sổ cái và khả dụng theo số dư hiện tại. | Chưa bị ảnh hưởng. |
| Cấp phép 2.000.000 đồng | Số dư sổ cái thường chưa đổi; khả dụng giảm 2.000.000 đồng do hold. | Không đổi. |
| Đổi liên kết sang B | Hold vẫn tồn tại cho giao dịch gốc. | Chưa bị giữ cho giao dịch cũ. |
| Presentment khớp 1.980.000 đồng | Hold được tiêu thụ/điều chỉnh; ghi nợ theo quy tắc 1.980.000 đồng; phần giữ thừa được giải phóng. | Không đổi. |
| Reversal hợp lệ trước presentment | Hold của authorization gốc được giải phóng khi reversal được xử lý. | Không đổi. |

Nếu một giao dịch bị gửi lại do timeout, ngân hàng phải tra cứu authorization gốc trước khi tạo hold mới. Hai giao dịch thẻ độc lập cùng số tiền, cùng cửa hàng và cùng ngày có thể hợp lệ; mỗi authorization riêng được kiểm tra và giữ tiền riêng. Không tự gộp chúng chỉ vì dữ liệu giống nhau.

## 9. Giao dịch định kỳ và thẻ lưu thông tin thanh toán

Các khoản thanh toán định kỳ bằng thẻ (subscription, membership, hóa đơn định kỳ) thường được đơn vị chấp nhận thẻ khởi tạo thành giao dịch mới ở từng kỳ. Sau khi đổi tài khoản liên kết của thẻ ghi nợ, giao dịch mới phát sinh sau thời điểm hiệu lực có thể dùng tài khoản B theo quy tắc sản phẩm, trong khi giao dịch kỳ trước đã được cấp phép vẫn thuộc A.

Phải phân biệt:

- **Giao dịch định kỳ qua thẻ:** người bán lưu thông tin thẻ/token và gửi giao dịch mới theo kỳ; việc đổi tài khoản liên kết của thẻ có thể không yêu cầu đổi số thẻ/token, nhưng phải xác định chính sách áp dụng cho giao dịch mới.
- **Ủy quyền trích nợ trực tiếp từ tài khoản (direct debit mandate):** là ủy quyền riêng gắn với tài khoản ngân hàng; đổi tài khoản thẻ không tự động sửa ủy quyền này. Cần cập nhật mandate theo quy trình riêng.
- **Lệnh chuyển tiền định kỳ:** là lệnh thanh toán do ngân hàng/khách hàng lập theo lịch; không tự động thay đổi chỉ vì thẻ được đổi tài khoản liên kết.

Nếu token trong ví điện tử hoặc dịch vụ card-on-file được giữ nguyên, giao dịch mới vẫn phải áp dụng đúng tài khoản liên kết có hiệu lực tại thời điểm cấp phép. Nếu thay đổi tài khoản làm thay đổi trạng thái thẻ/token hoặc cần cập nhật với đối tác, ngân hàng phải thông báo và xử lý theo sản phẩm; không giả định mọi token đều tự cập nhật hoặc đều phải phát hành lại.

## 10. Trả góp và nghĩa vụ dư nợ thẻ tín dụng

Với thẻ tín dụng, khoản trả góp được hình thành từ giao dịch gốc và lịch trả nợ theo hợp đồng. Đổi tài khoản liên kết để trích nợ tự động không làm mất dư nợ gốc, lãi, phí hoặc lịch trả góp.

| Nghĩa vụ | Nơi theo dõi | Ảnh hưởng của việc đổi tài khoản trích nợ |
|---|---|---|
| Dư nợ sao kê | Tài khoản thẻ tín dụng. | Vẫn phải thanh toán đúng hạn; nguồn trích nợ tự động có thể chuyển sang B từ kỳ hiệu lực. |
| Dư nợ chưa đến kỳ sao kê | Tài khoản thẻ tín dụng. | Tiếp tục cộng vào dư nợ thẻ; không chuyển sang tài khoản tiền gửi B. |
| Khoản trả góp còn lại | Kế hoạch trả góp/tài khoản thẻ. | Số kỳ, gốc còn lại, lãi và phí giữ nguyên trừ khi có giao dịch điều chỉnh được duyệt. |
| Lãi và phí đã phát sinh | Tài khoản thẻ theo kỳ hạch toán. | Vẫn là nghĩa vụ của chủ thẻ; việc đổi nguồn trích nợ không xóa khoản đã phát sinh. |
| Thanh toán tối thiểu | Sao kê/kỳ thanh toán thẻ. | Ngân hàng phải trích đúng số tiền theo thỏa thuận từ tài khoản có hiệu lực tại thời điểm thu. |
| Khoản thanh toán tự động đã lập trước ngày đổi | Hồ sơ thu nợ/ủy quyền đã tạo. | Cần xác định lệnh thu đã được tạo/giữ/đưa vào xử lý chưa; không trích đồng thời A và B cho cùng kỳ. |

Ví dụ: dư nợ sao kê thẻ là 12.000.000 đồng, gồm 4.000.000 đồng trả góp đến hạn và 8.000.000 đồng chi tiêu khác. Khách hàng đổi tài khoản thanh toán tự động từ A sang B trước ngày trích nợ. Nếu thay đổi được xác nhận có hiệu lực cho kỳ này, ngân hàng trích số tiền đến hạn từ B theo ủy quyền. Dư nợ thẻ chỉ giảm khi khoản thanh toán được hạch toán vào tài khoản thẻ; số dư tiền gửi B giảm theo bút toán trích nợ. Nếu lệnh thu kỳ này đã được tạo và không thể sửa, phải xử lý theo mốc hiệu lực đã công bố, tránh trích cả A và B.

## 11. Hoàn tiền, chargeback và điều chỉnh sau khi đổi tài khoản

Hoàn tiền và tranh chấp có tham chiếu giao dịch gốc. Việc thay đổi tài khoản liên kết không làm thay đổi người chịu trách nhiệm xử lý hoặc xóa quyền khiếu nại.

| Nghiệp vụ | Thẻ ghi nợ | Thẻ tín dụng |
|---|---|---|
| Refund từ người bán | Theo quy tắc mạng/sản phẩm, khoản hoàn thường được đối chiếu với giao dịch mua gốc và có thể ghi có tài khoản đã bị ghi nợ hoặc cơ chế nhận hoàn được quy định. Nếu tài khoản cũ đóng, cần quy trình xử lý khoản hoàn. | Thường ghi có vào tài khoản thẻ, làm giảm dư nợ hoặc tạo số dư có theo quy tắc sản phẩm; không chuyển thành tiền gửi B chỉ vì đã đổi tài khoản trích nợ. |
| Chargeback/provisional credit | Khoản ghi có tạm thời hoặc điều chỉnh liên quan đến giao dịch gốc được theo dõi trên tài khoản/ledger theo chính sách. | Điều chỉnh thường được ghi nhận trên tài khoản thẻ; nếu kết quả tranh chấp thay đổi, có thể đảo khoản ghi có tạm thời. |
| Hoàn phí/điều chỉnh tỷ giá | Gắn với giao dịch và phí gốc; cần xác định tài khoản nhận theo quy tắc. | Điều chỉnh trên tài khoản thẻ hoặc theo quy trình sản phẩm. |
| Thu hồi khoản hoàn tạm | Có thể ghi nợ lại theo căn cứ và quyền được quy định. | Có thể khôi phục dư nợ trên tài khoản thẻ theo kết quả tranh chấp. |

Ngân hàng không được tự chuyển tiền hoàn của giao dịch cũ sang B nếu điều khoản yêu cầu hoàn về tài khoản/thẻ gốc hoặc chưa xác minh quyền nhận. Nếu A đã đóng, cần có quy trình xử lý khoản hoàn treo: liên hệ khách hàng, xác minh chủ thể, ghi nhận tài khoản chờ hoặc chuyển sang tài khoản thay thế sau khi có căn cứ và phê duyệt. Không ghi có cho một tài khoản khác chủ thể chỉ vì khách hàng yêu cầu qua kênh chưa xác thực.

## 12. Phí, lãi và thấu chi còn tồn tại trên tài khoản cũ

Đổi tài khoản liên kết không tự động tất toán khoản phí/lãi hoặc thấu chi đã phát sinh trên A. Với thẻ ghi nợ, giao dịch đang chờ có thể được quyết toán sau khi đổi liên kết và làm phát sinh ghi nợ trên A. Nếu số dư A không đủ, cách xử lý phụ thuộc thỏa thuận tài khoản, hạn mức thấu chi và chính sách xử lý giao dịch offline/clearing.

Các khoản cần kiểm tra:

- Phí giao dịch thẻ đã phát sinh nhưng chưa ghi sổ.
- Phí chuyển đổi ngoại tệ hoặc phí xử lý giao dịch xuyên biên giới.
- Khoản tip/điều chỉnh giá trị presentment so với authorization.
- Lãi và phí do số dư âm/thấu chi trên tài khoản A nếu hợp đồng cho phép phát sinh.
- Phí thường niên/phí dịch vụ thẻ đến kỳ thu.
- Khoản thanh toán thẻ tín dụng đến hạn nhưng lệnh trích tự động từ A đã được tạo.
- Khoản hoàn/đảo phí liên quan giao dịch gốc.

Không chuyển các khoản phí/lãi từ A sang B như một bút toán nội bộ nếu chưa có căn cứ hợp đồng, thông báo và sự đồng ý cần thiết. Nếu A còn nghĩa vụ, ngân hàng phải duy trì hồ sơ công nợ và thông báo chủ tài khoản theo quy trình.

## 13. Thẻ phụ, thẻ doanh nghiệp và phạm vi thay đổi

Một tài khoản có thể liên kết với nhiều thẻ hoặc một thẻ có thể được sử dụng bởi nhiều chủ thể được ủy quyền. Cần xác định phạm vi đổi tài khoản trước khi cập nhật.

| Mô hình | Câu hỏi cần xác định | Quy tắc cần thể hiện |
|---|---|---|
| Thẻ chính và thẻ phụ cùng tài khoản | Đổi liên kết có áp dụng cho mọi thẻ phụ không? | Phạm vi áp dụng theo nhóm thẻ; thông báo cho chủ thẻ/chủ tài khoản có quyền. |
| Mỗi thẻ phụ có tài khoản riêng | Chỉ đổi thẻ được yêu cầu hay cả nhóm? | Chỉ cập nhật đúng thẻ/tài khoản thuộc yêu cầu được xác thực. |
| Thẻ doanh nghiệp | Người quản trị doanh nghiệp có quyền đổi nguồn tài khoản không? | Kiểm tra ủy quyền, cấp duyệt và hạn mức theo chính sách doanh nghiệp. |
| Thẻ nhân viên/được cấp để chi tiêu | Nghĩa vụ giao dịch do nhân viên phát sinh thuộc tài khoản doanh nghiệp hay cá nhân? | Theo hợp đồng thẻ; không chuyển nghĩa vụ sang tài khoản cá nhân nếu không có căn cứ. |
| Thẻ đồng sở hữu/ủy quyền | Có cần chấp thuận của nhiều chủ thể? | Xác minh đủ chữ ký/ủy quyền theo hồ sơ. |

Nếu thay đổi tài khoản của thẻ chính làm ảnh hưởng các thẻ phụ, hệ thống phải thể hiện danh sách thẻ bị ảnh hưởng và các giao dịch đang chờ trên từng thẻ. Không tự động đổi liên kết của thẻ phụ có quyền/tài khoản riêng.

## 14. Quy trình xử lý yêu cầu đổi tài khoản liên kết

Quy trình nghiệp vụ điển hình:

1. **Tiếp nhận yêu cầu:** ghi nhận thẻ, tài khoản cũ, tài khoản mới, mục đích liên kết, thời điểm mong muốn và mã yêu cầu.
2. **Xác minh người yêu cầu:** kiểm tra chủ thẻ, chủ tài khoản, người đại diện hoặc quản trị viên doanh nghiệp có quyền thay đổi.
3. **Kiểm tra tài khoản mới:** xác minh quyền sở hữu/ủy quyền, trạng thái, loại tài khoản, đồng tiền và điều kiện sản phẩm.
4. **Xác định phạm vi thẻ:** thẻ chính, thẻ phụ, thẻ doanh nghiệp, token và kênh liên quan.
5. **Lập danh sách nghĩa vụ đang tồn tại:** authorization hold, clearing chờ, giao dịch offline, trả góp, dư nợ, lệnh thu tự động, refund, dispute, phí và lãi.
6. **Xác định cách xử lý từng nghĩa vụ:** tiếp tục ở A, ghi nhận trên tài khoản thẻ, chờ hoàn tiền hoặc chuyển theo cơ chế được phê duyệt; không mặc định chuyển hết sang B.
7. **Kiểm tra quyền/hạn mức và phê duyệt:** áp dụng ma trận quyền, xác thực bổ sung và phê duyệt thay đổi trọng yếu.
8. **Xác định thời điểm hiệu lực:** công bố mốc giao dịch mới bắt đầu dùng B và cách xử lý giao dịch đang chạy.
9. **Cập nhật liên kết:** cập nhật hồ sơ thẻ và các hệ thống liên quan; xác nhận kết quả đồng bộ.
10. **Thông báo khách hàng:** nêu tài khoản mới, thời điểm hiệu lực, các nghĩa vụ còn ở A và các khoản thanh toán tự động bị ảnh hưởng.
11. **Theo dõi sau chuyển đổi:** kiểm tra giao dịch mới dùng B, giao dịch cũ vẫn quyết toán đúng A/tài khoản thẻ và không có ghi nợ kép.
12. **Đối soát và đóng yêu cầu:** khớp lịch sử thay đổi, giao dịch, khoản giữ, bút toán và nghĩa vụ còn lại.

```mermaid
flowchart TD
    A[Nhận yêu cầu đổi liên kết] --> B[Xác minh chủ thẻ và quyền yêu cầu]
    B --> C[Kiểm tra tài khoản mới và phạm vi thẻ]
    C --> D[Lập danh sách giao dịch/nghĩa vụ đang tồn tại]
    D --> E{Đủ điều kiện đổi?}
    E -->|Không| F[Từ chối hoặc yêu cầu bổ sung]
    E -->|Có| G[Xác định thời điểm hiệu lực và xử lý nghĩa vụ cũ]
    G --> H[Phê duyệt và cập nhật liên kết]
    H --> I{Đồng bộ hệ thống thành công?}
    I -->|Không| J[Giữ trạng thái chờ, không xác nhận đổi hoàn tất]
    I -->|Có| K[Thông báo tài khoản mới và nghĩa vụ còn ở tài khoản cũ]
    K --> L[Theo dõi giao dịch và đối soát sau chuyển đổi]
```

## 15. Tác động đến số dư và bút toán

### 15.1. Thẻ ghi nợ: giao dịch cũ tiếp tục trên tài khoản A

Giả sử tài khoản A có số dư sổ cái 30.000.000 đồng. Giao dịch mua hàng 3.000.000 đồng đã được cấp phép và giữ tiền trước khi đổi liên kết sang B. Khi presentment 2.950.000 đồng đến sau ngày đổi:

| Mốc | Tài khoản A | Tài khoản B |
|---|---|---|
| Trước authorization | Sổ cái 30.000.000; khả dụng 30.000.000. | Không đổi. |
| Sau authorization | Sổ cái 30.000.000; khả dụng 27.000.000 do hold. | Không đổi. |
| Sau khi đổi liên kết | Hold 3.000.000 vẫn gắn với giao dịch cũ trên A. | Dùng cho giao dịch mới sau thời điểm hiệu lực. |
| Sau presentment 2.950.000 | Ghi nợ 2.950.000; điều chỉnh/giải phóng phần hold còn lại 50.000. | Không bị ghi nợ giao dịch cũ. |

Bút toán logic khi ghi sổ có thể là:

```text
Nợ: Tiền gửi thanh toán của khách hàng tại A        2.950.000 VND
Có: Khoản phải thanh toán giao dịch thẻ/đối ứng      2.950.000 VND
```

Khoản hold 3.000.000 đồng được tất toán/điều chỉnh theo kết quả presentment; không tạo thêm lần ghi nợ 3.000.000 đồng trên B.

### 15.2. Thẻ tín dụng: đổi tài khoản nguồn trích nợ

Giả sử dư nợ thẻ tín dụng là 15.000.000 đồng và ngân hàng đã lập lệnh trích nợ tự động 10.000.000 đồng từ tài khoản A cho kỳ hiện tại. Khách hàng yêu cầu đổi tài khoản trích nợ sang B.

Ngân hàng phải xác định lệnh trích 10.000.000 đồng đã được gửi/giữ hay chưa và thay đổi có hiệu lực cho kỳ hiện tại hay kỳ tiếp theo. Nếu lệnh cũ không thể hủy, phải xử lý theo ủy quyền hiện hành và thông báo khách hàng; không đồng thời trích 10.000.000 đồng từ A và B. Dư nợ 15.000.000 đồng vẫn nằm trên tài khoản thẻ cho đến khi khoản thanh toán được ghi có vào thẻ.

## 16. Phân biệt retry của một giao dịch thẻ với hai giao dịch hợp lệ

Một giao dịch thẻ có thể được gửi lại ở bước authorization hoặc clearing do timeout/kết nối gián đoạn. Ngân hàng phải nhận diện bản tin lặp của cùng giao dịch và phân biệt với hai lần mua hàng hợp lệ.

| Tình huống | Dấu hiệu nhận diện | Xử lý đúng |
|---|---|---|
| Authorization request gửi lại | Cùng định danh giao dịch/trace reference theo quy tắc mạng, cùng nội dung và cùng ý định. | Trả kết quả authorization gốc; không tạo hold hoặc ghi nợ lần hai. |
| Hai giao dịch mua độc lập | Hai lần chủ thẻ thực hiện/xác nhận, có định danh giao dịch riêng; có thể cùng số tiền và cửa hàng. | Kiểm tra và giữ/ghi nợ riêng từng giao dịch nếu hợp lệ. |
| Clearing presentment gửi lại | Cùng tham chiếu presentment/giao dịch gốc; bản tin lặp. | Chỉ hạch toán một lần; liên kết bản tin lặp với giao dịch gốc. |
| Một authorization, nhiều partial capture hợp lệ | Một giao dịch được thu tiền nhiều lần theo thỏa thuận/loại hình (ví dụ giao hàng từng phần). | Đối chiếu tổng capture với authorization và quy tắc; không tự coi mỗi capture là retry. |
| Một authorization, reversal rồi giao dịch mới | Giao dịch cũ đã bị đảo; chủ thẻ thực hiện giao dịch mới có tham chiếu riêng. | Giải phóng hold cũ và xử lý giao dịch mới riêng. |

Không chỉ dựa vào số tiền, thời điểm hoặc tên cửa hàng. Hai lần mua 500.000 đồng tại cùng siêu thị trong vài phút có thể là hai giao dịch hợp lệ; một authorization được gửi lại nhiều lần do timeout chỉ là một ý định. Cần kiểm tra mã tham chiếu, dữ liệu terminal/merchant, thẻ/token, trạng thái authorization, presentment và bằng chứng của chủ thẻ.

## 17. Tải cao, độ trễ và nhất quán khi đổi liên kết

Trong giờ cao điểm, giao dịch thẻ mới có thể đến đồng thời với yêu cầu đổi tài khoản. Hệ thống cấp phép có thể đang đọc liên kết cũ trong khi hồ sơ thẻ đã được cập nhật sang B. Ngân hàng cần quy định một mốc hiệu lực rõ ràng để mỗi giao dịch chỉ dùng một tài khoản nguồn.

Yêu cầu nghiệp vụ cần bảo đảm:

- Mỗi giao dịch authorization được gắn với đúng phiên bản liên kết và thời điểm hiệu lực đã dùng để ra quyết định.
- Giao dịch đã được cấp phép trên A tiếp tục gắn với A trong clearing/reversal/adjustment, kể cả khi presentment đến sau ngày đổi.
- Giao dịch mới sau mốc hiệu lực dùng B theo chính sách; không có khoảng thời gian mà giao dịch bị ghi nợ cả A và B.
- Nếu yêu cầu đổi liên kết timeout, tra cứu mã yêu cầu và trạng thái cập nhật; không tạo nhiều lần đổi hoặc thông báo thành công trước khi đồng bộ.
- Gửi lại cùng authorization/presentment không tạo hold, debit hoặc credit trùng.
- Hai giao dịch thẻ độc lập cùng số tiền được kiểm tra số dư khả dụng riêng nhưng có tính đến các hold/ghi nợ trước đó trên cùng tài khoản.
- Các giao dịch song song không được cùng sử dụng một phần số dư khả dụng chưa được dành riêng.
- Mục tiêu p95/p99 cần quy định cho cấp phép, kiểm tra số dư, giữ tiền, ghi sổ, cập nhật liên kết và phản hồi trạng thái.
- Nếu hệ thống không xác định được giao dịch đã dùng liên kết cũ hay mới, đưa vào hàng đợi tra soát; không tự chọn tài khoản theo trạng thái mới nhất.
- Các khoản hold, presentment, refund, chargeback và lệnh thu nợ tự động phải được đối chiếu theo mã gốc và không bị mất khi chuyển đổi.

Ví dụ, khách hàng đổi liên kết sang B lúc 10:00. Một giao dịch bắt đầu cấp phép lúc 09:59:59 và hoàn tất phản hồi lúc 10:00:02. Ngân hàng phải căn cứ mốc nghiệp vụ được công bố (thời điểm tiếp nhận/cấp phép hoặc mốc khóa liên kết) để quyết định tài khoản; không dựa vào thời điểm phản hồi đến ứng dụng. Quy tắc phải được áp dụng nhất quán trên mọi kênh và có dấu vết kiểm tra.

## 18. Giao dịch chưa rõ kết quả và đối soát sau khi đổi

Khi giao dịch hoặc yêu cầu đổi tài khoản có kết quả chưa rõ, cần tra cứu theo mã giao dịch và phiên bản liên kết, không dựa vào thông tin hiện tại trên màn hình.

Đối chiếu tối thiểu:

1. Mã yêu cầu đổi liên kết, chủ thể yêu cầu, phê duyệt và thời điểm hiệu lực.
2. Tài khoản cũ/mới và phiên bản liên kết tại thời điểm authorization.
3. Mã authorization, RRN/STAN hoặc tham chiếu tương đương, mã clearing/presentment và merchant.
4. Hold trên A, hold trên B nếu có, bút toán ghi nợ và ngày giá trị.
5. Reversal, partial capture, presentment muộn và khoản điều chỉnh.
6. Refund, dispute/chargeback, khoản ghi có tạm thời và kết quả cuối.
7. Dư nợ thẻ, trả góp, phí/lãi và lệnh trích nợ tự động nếu là thẻ tín dụng.
8. Giao dịch định kỳ, token/card-on-file và direct debit mandate liên quan.
9. Trạng thái tài khoản cũ (đang hoạt động, đóng, phong tỏa) và khoản nghĩa vụ còn lại.
10. Thông báo khách hàng và mọi xác nhận liên quan đến việc đổi nguồn thanh toán.

Các sai lệch cần phát hiện:

- Giao dịch cũ đã được cấp phép trên A nhưng clearing lại ghi nợ B.
- Cùng một giao dịch có hold trên cả A và B.
- Hold trên A chưa được giải phóng sau reversal hoặc presentment.
- Presentment đến muộn không tìm được authorization gốc và bị gắn nhầm vào B.
- Giao dịch mới sau ngày hiệu lực vẫn bị trừ A ngoài quy tắc.
- Lệnh trích dư nợ thẻ tín dụng cùng kỳ bị gửi đến cả A và B.
- Refund/chargeback của giao dịch cũ bị chuyển nhầm sang tài khoản mới.
- Phí/lãi hoặc thấu chi còn trên A bị bỏ sót khi đóng tài khoản.
- Retry của authorization/presentment tạo bút toán trùng.
- Hai giao dịch độc lập bị gộp do cùng số tiền/cửa hàng/thời điểm.

Nếu phát hiện sai tài khoản ghi nợ, cần lập bút toán điều chỉnh/hoàn và ghi nợ lại đúng tài khoản chỉ khi có căn cứ hợp đồng và sự đồng ý cần thiết. Không xóa bút toán gốc hoặc sửa lịch sử liên kết để che mất đường đi của giao dịch.

## 19. Ngoại lệ thường gặp

| Ngoại lệ | Kiểm tra nghiệp vụ | Kết quả cần bảo đảm |
|---|---|---|
| Tài khoản mới không thuộc chủ thẻ | CIF, giấy tờ, ủy quyền và điều khoản sản phẩm. | Từ chối hoặc yêu cầu chứng minh quyền; không chuyển nghĩa vụ sang người khác. |
| Tài khoản mới bị phong tỏa/hạn chế ghi nợ | Phạm vi phong tỏa, loại giao dịch bị chặn. | Không cho dùng làm nguồn nếu không đáp ứng điều kiện. |
| Tài khoản cũ có authorization hold | Mã giao dịch, số tiền giữ và thời điểm cấp phép. | Giữ hold gắn với A đến khi presentment/reversal/expiry được xử lý. |
| Presentment đến sau khi A đóng | Giao dịch gốc, quy tắc offline/clearing và điều khoản tài khoản. | Xử lý khoản phải thu/ngoại lệ theo chính sách; không tự động ghi nợ B. |
| Authorization hết hạn nhưng clearing vẫn đến | Tham chiếu, thời điểm, loại giao dịch và quy tắc mạng. | Xử lý giao dịch muộn theo quy tắc; không gắn nhầm sang tài khoản mới. |
| Một giao dịch bị gửi lại | Mã authorization/presentment và bút toán. | Một lần giữ/ghi nợ; bản tin lặp nhận kết quả gốc. |
| Hai giao dịch hợp lệ cùng số tiền | Hai lần xác nhận/định danh giao dịch riêng. | Giữ/ghi nợ từng giao dịch nếu đủ số dư; không tự gộp. |
| Hoàn tiền về sau khi tài khoản cũ đóng | Tham chiếu giao dịch gốc, chủ thể nhận hoàn và tài khoản thay thế. | Đưa vào quy trình hoàn treo/xác minh; không tự ghi có tài khoản khác chủ thể. |
| Thẻ tín dụng đổi tài khoản trích nợ gần ngày đến hạn | Lệnh thu đã tạo chưa, thời điểm hiệu lực và ủy quyền. | Chỉ một nguồn bị trích cho cùng kỳ; tránh bỏ sót hoặc trích kép. |
| Khoản trả góp còn dư nợ | Lịch trả góp, gốc/lãi/phí và ngày đến hạn. | Duy trì nghĩa vụ trên tài khoản thẻ; cập nhật nguồn thanh toán theo hiệu lực. |
| Thẻ phụ cùng dùng tài khoản cũ | Phạm vi liên kết và quyền của chủ thẻ chính/doanh nghiệp. | Chỉ đổi đúng thẻ trong phạm vi được phê duyệt; thông báo các thẻ bị ảnh hưởng. |
| Token/card-on-file không đồng bộ | Token, trạng thái thẻ và phiên bản liên kết ở hệ thống cấp phép. | Giao dịch mới dùng đúng liên kết có hiệu lực; không tạo khoản trừ trùng. |
| Yêu cầu đổi tài khoản timeout | Mã yêu cầu, trạng thái cập nhật tại hồ sơ thẻ và hệ thống cấp phép. | Tra cứu trạng thái cũ; không gửi nhiều yêu cầu đổi mâu thuẫn. |
| Phí/lãi/thấu chi còn trên A | Bút toán, điều khoản và ngày giá trị. | Duy trì nghĩa vụ và thông báo; không tự chuyển sang B. |

## 20. Ví dụ nghiệp vụ tổng hợp

### Ví dụ A: Thẻ ghi nợ đổi tài khoản khi có giao dịch đang giữ tiền

Thẻ ghi nợ đang liên kết với tài khoản A. Chủ thẻ mua hàng 1.500.000 đồng; authorization được chấp thuận và hold trên A. Ngày hôm sau, chủ thẻ đổi liên kết sang B. Hai ngày sau, merchant gửi presentment 1.480.000 đồng.

Ngân hàng đối chiếu presentment với authorization gốc, ghi nợ 1.480.000 đồng trên A và giải phóng 20.000 đồng hold còn thừa theo quy tắc. B chỉ được dùng cho giao dịch mới sau thời điểm hiệu lực. Không ghi nợ 1.480.000 đồng trên B.

### Ví dụ B: Thẻ tín dụng đổi tài khoản trích nợ tự động

Thẻ tín dụng có dư nợ sao kê 18.000.000 đồng; khoản thanh toán tự động 10.000.000 đồng đã được lập từ A cho ngày đến hạn. Chủ thẻ yêu cầu đổi nguồn trích sang B trước ngày đến hạn.

Ngân hàng xác định lệnh trích từ A đã ở trạng thái nào và thay đổi có hiệu lực cho kỳ hiện tại hay kỳ sau. Nếu lệnh cũ đã không thể hủy, xử lý theo ủy quyền và thông báo; không tạo thêm lệnh trích 10.000.000 đồng từ B. Dư nợ thẻ chỉ giảm khi khoản thanh toán được ghi có vào tài khoản thẻ.

### Ví dụ C: Hai giao dịch độc lập cùng cửa hàng và số tiền

Chủ thẻ mua hai lần riêng biệt tại cùng cửa hàng, mỗi lần 700.000 đồng, có hai authorization reference khác nhau. Ngân hàng không được coi giao dịch thứ hai là retry chỉ vì cùng số tiền, merchant và thời điểm gần nhau. Nếu cả hai hợp lệ, mỗi giao dịch có hold và bút toán riêng trên tài khoản liên kết có hiệu lực lúc cấp phép.

### Ví dụ D: Refund của giao dịch cũ sau khi tài khoản A đóng

Thẻ ghi nợ đã đổi liên kết từ A sang B và A sau đó được đóng. Merchant gửi refund cho giao dịch mua đã ghi nợ trên A. Ngân hàng phải đối chiếu refund với giao dịch gốc, áp dụng quy tắc nhận hoàn của sản phẩm và xử lý khoản hoàn treo nếu không thể ghi có A. Chỉ chuyển khoản hoàn sang B sau khi xác minh chủ thể, căn cứ và phê duyệt theo quy trình; không tự định tuyến chỉ vì B là liên kết hiện tại.

### Ví dụ E: Một giao dịch cũ bị clearing muộn sau khi đổi liên kết

Giao dịch offline 300.000 đồng được thực hiện trên thẻ khi A còn là tài khoản liên kết, nhưng merchant gửi presentment sau ngày đổi sang B. Ngân hàng cần áp dụng quy tắc giao dịch offline và điều khoản sản phẩm để xác định nghĩa vụ. Nếu khoản chi thuộc A theo quy tắc đã công bố, xử lý trên A hoặc khoản phải thu liên quan; không mặc định dùng B chỉ vì clearing đến muộn.

## 21. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây xác nhận thay đổi tài khoản liên kết và xử lý nghĩa vụ còn tồn tại. Thời điểm hiệu lực, quy tắc giao dịch offline, hoàn tiền, phí và thu nợ tự động phải lấy từ hợp đồng sản phẩm và quy tắc mạng thanh toán có hiệu lực.

| Mã | Điều kiện kiểm tra | Kết quả được chấp nhận |
|---|---|---|
| AC-01 | Chủ thẻ yêu cầu đổi tài khoản liên kết. | Xác minh đúng người yêu cầu, thẻ, tài khoản cũ/mới và mục đích liên kết trước cập nhật. |
| AC-02 | Tài khoản mới không thuộc chủ thể được phép. | Từ chối hoặc yêu cầu ủy quyền hợp lệ; không chuyển nghĩa vụ sang tài khoản người khác. |
| AC-03 | Tài khoản mới không đáp ứng loại tiền/trạng thái/loại tài khoản. | Không cho liên kết; trả lý do theo chính sách. |
| AC-04 | Thay đổi được phê duyệt. | Lưu người duyệt, thời điểm, phiên bản và phạm vi thẻ bị ảnh hưởng. |
| AC-05 | Liên kết mới được cập nhật. | Xác định rõ thời điểm hiệu lực; giao dịch mới sau mốc đó dùng đúng tài khoản mới. |
| AC-06 | Authorization đã giữ tiền trên A trước khi đổi. | Hold tiếp tục gắn với A; không tạo hold trên B cho cùng giao dịch. |
| AC-07 | Presentment của giao dịch cũ đến sau ngày đổi. | Đối chiếu authorization gốc và ghi nợ theo quy tắc giao dịch gốc; không tự chuyển sang B. |
| AC-08 | Reversal của authorization cũ đến sau ngày đổi. | Giải phóng đúng hold trên A; không làm tăng/giảm số dư B. |
| AC-09 | Giao dịch offline/clearing muộn đến sau khi A đóng. | Xử lý theo điều khoản và quy tắc mạng; không tự động ghi nợ B khi chưa có căn cứ. |
| AC-10 | Giao dịch đã posted trên A. | Giữ lịch sử và bút toán trên A; điều chỉnh sau đó tham chiếu giao dịch gốc. |
| AC-11 | Thẻ tín dụng đổi tài khoản trích nợ tự động. | Dư nợ, lãi, phí và trả góp vẫn ở tài khoản thẻ; chỉ đổi nguồn thu nợ theo thời điểm hiệu lực. |
| AC-12 | Lệnh trích nợ thẻ tín dụng cho kỳ hiện tại đã được tạo. | Không trích đồng thời A và B cho cùng kỳ; xử lý theo trạng thái và ủy quyền. |
| AC-13 | Khoản trả góp còn tồn tại. | Giữ nguyên lịch và nghĩa vụ; nguồn thanh toán mới chỉ áp dụng theo quy tắc. |
| AC-14 | Refund của giao dịch trước ngày đổi. | Liên kết với giao dịch gốc và ghi có theo quy tắc sản phẩm; xử lý khoản hoàn treo nếu tài khoản cũ đóng. |
| AC-15 | Chargeback/dispute đang mở. | Tiếp tục xử lý hồ sơ và bút toán trên giao dịch gốc; đổi liên kết không đóng tranh chấp. |
| AC-16 | Thẻ phụ dùng chung tài khoản. | Áp dụng đúng phạm vi được phê duyệt; các thẻ bị ảnh hưởng và nghĩa vụ riêng được xác định. |
| AC-17 | Giao dịch định kỳ/card-on-file phát sinh sau ngày đổi. | Áp dụng liên kết có hiệu lực cho giao dịch mới; phân biệt với direct debit mandate riêng. |
| AC-18 | Một authorization/presentment bị gửi lại. | Chỉ một lần hold/ghi nợ/ghi có; retry trả kết quả của giao dịch gốc. |
| AC-19 | Hai giao dịch độc lập cùng số tiền/cửa hàng trên một tài khoản. | Xử lý riêng nếu có hai tham chiếu/ý định riêng; tổng hold/ghi nợ được kiểm tra theo số dư khả dụng. |
| AC-20 | Tải cao hoặc timeout trong lúc đổi liên kết. | Độ trễ p95/p99 đạt mục tiêu; mỗi giao dịch dùng một phiên bản liên kết; không ghi nợ kép hoặc mất nghĩa vụ cũ. |
| AC-21 | Đối soát sau chuyển đổi. | Khớp phiên bản liên kết, authorization, clearing, hold, debit, refund, dispute, trả góp, phí/lãi và lệnh thu nợ; sai lệch có mã tra soát. |

Việc đổi tài khoản liên kết chỉ làm thay đổi quan hệ dùng cho các giao dịch hoặc kỳ thu nợ thuộc phạm vi và thời điểm hiệu lực đã công bố. Mọi giao dịch đã cấp phép, đã ghi sổ, đang clearing, hoàn tiền, tranh chấp, trả góp, phí và lãi vẫn phải được theo dõi theo giao dịch gốc và nghĩa vụ đã hình thành. Ngân hàng phải chứng minh được tài khoản nào đã bị giữ/ghi nợ, tài khoản nào sẽ dùng cho giao dịch mới, và cách xử lý từng nghĩa vụ còn tồn tại; gửi lại cùng một giao dịch không tạo thêm tác động tài chính, còn hai giao dịch hợp lệ độc lập phải được xử lý riêng.
