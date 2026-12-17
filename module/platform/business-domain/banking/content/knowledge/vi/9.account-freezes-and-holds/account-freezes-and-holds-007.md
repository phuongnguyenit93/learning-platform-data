# Tăng, giảm hoặc thay thế số tiền đang bị hạn chế

Trong ngân hàng, số tiền bị hạn chế là phần tiền khách hàng chưa được phép sử dụng do đang có khoản giữ chỗ cho một giao dịch hoặc do tài khoản chịu quyết định phong tỏa. Khi số tiền cần hạn chế thay đổi, ngân hàng phải xác định đúng căn cứ, số tiền cũ, số tiền mới, phần tăng hoặc giảm, phạm vi tài khoản và thời điểm hiệu lực.

Tăng, giảm hoặc thay thế số tiền bị hạn chế không đồng nghĩa với ghi Nợ hoặc ghi Có tài khoản khách hàng. Giữ chỗ và phong tỏa thường làm giảm số dư có thể sử dụng nhưng không tự thay đổi số dư ghi sổ. Bút toán chỉ phát sinh khi có giao dịch tài chính thực tế như thanh toán, thu nợ, thu phí, chuyển tiền hoặc xử lý tiền theo quyết định có thẩm quyền.

## 1. Phân biệt giữ chỗ và phong tỏa

Hai cơ chế đều có thể làm giảm số dư có thể sử dụng, nhưng căn cứ, quyền thay đổi và cách kết thúc khác nhau.

| Tiêu chí | Giữ chỗ (hold) | Phong tỏa (freeze/block) |
|---|---|---|
| Mục đích | Dành trước tiền cho một giao dịch đang được xử lý hoặc chờ quyết toán | Hạn chế quyền sử dụng tiền theo căn cứ pháp lý, hợp đồng hoặc quyết định kiểm soát có thẩm quyền |
| Căn cứ | Lệnh thanh toán, giao dịch thẻ, yêu cầu đặt cọc hoặc nghiệp vụ được sản phẩm cho phép | Văn bản/yêu cầu hợp lệ, điều khoản hợp đồng hoặc quyết định nội bộ được phép áp dụng |
| Thời hạn | Thường gắn với thời gian xử lý hoặc thời hạn giữ chỗ của giao dịch | Theo thời hạn hoặc điều kiện giải tỏa ghi trong căn cứ áp dụng |
| Ai được thay đổi | Đơn vị xử lý giao dịch hoặc người có thẩm quyền theo quy trình sản phẩm | Người/bộ phận có thẩm quyền theo căn cứ phong tỏa; khách hàng không thể tự yêu cầu bỏ qua quyết định |
| Kết thúc | Giao dịch được quyết toán, bị hủy, hết hiệu lực hoặc được điều chỉnh | Có quyết định giải tỏa, sửa đổi, thay thế hoặc căn cứ chấm dứt hợp lệ |
| Tác động ban đầu | Giảm số dư có thể sử dụng; không tự ghi Nợ | Giảm số dư có thể sử dụng; không tự ghi Nợ |

Giữ chỗ thường là một bước trong vòng đời của giao dịch. Ví dụ, ngân hàng dành trước 8 triệu đồng cho một giao dịch thẻ, sau đó nhận số tiền quyết toán thực tế 7,5 triệu đồng. Ngân hàng ghi Nợ 7,5 triệu đồng và giải phóng 0,5 triệu đồng còn lại.

Phong tỏa là một biện pháp kiểm soát tiền. Ví dụ, ngân hàng nhận quyết định hợp lệ yêu cầu phong tỏa 12 triệu đồng trên tài khoản. Ngân hàng đánh dấu đúng số tiền và phạm vi bị hạn chế. Việc phong tỏa không tạo ra bút toán ghi Nợ 12 triệu đồng và không làm ngân hàng trở thành chủ sở hữu khoản tiền.

## 2. Dữ liệu phải quản lý cho mỗi khoản hạn chế

Mỗi khoản giữ chỗ hoặc phong tỏa phải được quản lý riêng, có mã tham chiếu và lịch sử. Không chỉ lưu một tổng số tiền bị hạn chế trên tài khoản vì ngân hàng cần biết khoản nào được tăng, giảm, thay thế hoặc giải tỏa và ai đã quyết định.

| Dữ liệu | Ý nghĩa nghiệp vụ |
|---|---|
| Mã khoản hạn chế | Định danh duy nhất cho một khoản giữ chỗ hoặc quyết định phong tỏa |
| CIF và tài khoản | Xác định khách hàng, chủ tài khoản và tài khoản bị tác động |
| Loại hạn chế | Giữ chỗ giao dịch, phong tỏa theo số tiền, phong tỏa toàn bộ hoặc hạn chế theo phạm vi khác |
| Căn cứ | Mã lệnh giao dịch, chứng từ, hợp đồng, quyết định hoặc văn bản sửa đổi |
| Số tiền yêu cầu | Số tiền ghi trong chỉ thị hoặc quyết định gốc |
| Số tiền đang hạn chế | Phần tiền thực tế đang bị giữ hoặc phong tỏa tại thời điểm tra cứu |
| Số tiền đã sử dụng/đã quyết toán | Phần đã chuyển thành bút toán ghi Nợ hoặc được xử lý theo quyết định |
| Số tiền đã giải phóng | Phần không còn bị hạn chế sau khi giảm, hủy hoặc thay thế |
| Đồng tiền | Đồng tiền của tài khoản và khoản hạn chế; quy tắc quy đổi nếu có |
| Phạm vi | Toàn tài khoản, một phần số dư, chiều ghi Nợ/ghi Có, loại giao dịch hoặc mục đích cụ thể |
| Hiệu lực | Thời điểm bắt đầu, thời điểm hết hạn hoặc điều kiện kết thúc |
| Trạng thái | Chờ áp dụng, đang hiệu lực, đã điều chỉnh, thay thế, hết hạn, đã giải tỏa hoặc đang tra soát |
| Thẩm quyền | Người yêu cầu, người kiểm tra, người phê duyệt và căn cứ phân quyền |
| Lịch sử phiên bản | Số tiền trước/sau, lý do, thời điểm, người thao tác và liên kết đến phiên bản trước |

Với phong tỏa theo quyết định, cần lưu bản gốc và các văn bản sửa đổi hoặc thay thế. Với giữ chỗ, cần liên kết đến đúng giao dịch nguồn và kết quả quyết toán. Một khoản hạn chế không được xóa khỏi lịch sử sau khi đã giải tỏa; trạng thái hiện tại và lịch sử trước đó đều phải tra cứu được.

## 3. Quan hệ giữa số dư ghi sổ và số dư có thể sử dụng

Số dư ghi sổ được xác định từ các bút toán đã hạch toán. Số dư có thể sử dụng được tính sau khi xét các khoản giữ chỗ, phong tỏa, nghĩa vụ đang chờ khấu trừ và hạn mức tín dụng được phép sử dụng.

Mô hình khái quát:

\[
\begin{aligned}
\text{Số dư có thể sử dụng} ={}&
\text{Số dư ghi sổ}\\
&+ \text{Hạn mức còn được phép sử dụng}\\
&- \text{Giữ chỗ chưa hạch toán}\\
&- \text{Số tiền phong tỏa chưa bị tính trong khoản giữ chỗ}\\
&- \text{Khoản ghi Nợ chờ xử lý khác}
\end{aligned}
\]

Đây là cách biểu diễn nghiệp vụ, cần điều chỉnh theo chính sách sản phẩm. Không được cộng hạn mức đã hết hiệu lực hoặc đã bị đình chỉ. Không được trừ hai lần cùng một phần tiền nếu khoản giữ chỗ và phong tỏa có phạm vi giao nhau. Ngân hàng cần quy định rõ cách phân bổ hoặc ngăn việc tạo hai hạn chế trên cùng một phần số dư.

Ví dụ, tài khoản có số dư ghi sổ 50 triệu đồng, giữ chỗ 8 triệu đồng cho một giao dịch và phong tỏa riêng 12 triệu đồng theo quyết định hợp lệ. Nếu không có hạn mức tín dụng và hai khoản không chồng lấn, số dư có thể sử dụng là 30 triệu đồng. Khi tăng phong tỏa thêm 3 triệu đồng, số dư ghi sổ vẫn là 50 triệu đồng, còn số dư có thể sử dụng giảm còn 27 triệu đồng.

Nếu quyết định yêu cầu phong tỏa 70 triệu đồng nhưng tài khoản chỉ có 50 triệu đồng, ngân hàng phải phân biệt số tiền yêu cầu phong tỏa với số tiền hiện có thể hạn chế. Nếu căn cứ yêu cầu áp dụng cả với tiền vào trong tương lai, cần theo dõi phần chưa thực hiện và áp dụng lên khoản tiền mới khi phát sinh theo đúng phạm vi. Không hiển thị số dư ghi sổ âm hoặc tạo bút toán ghi Nợ 20 triệu đồng chỉ để thể hiện phần còn thiếu của quyết định.

## 4. Tăng số tiền đang bị giữ chỗ

Tăng giữ chỗ thường xảy ra khi số tiền giao dịch thay đổi trước quyết toán, chẳng hạn tiền thanh toán cuối cùng cao hơn số tiền ủy quyền ban đầu, khoản đặt cọc được điều chỉnh hoặc khách hàng bổ sung yêu cầu giữ tiền.

Ngân hàng cần xác định:

- Giao dịch gốc và mã giữ chỗ hiện tại.
- Số tiền đang giữ, số tiền mới yêu cầu và phần tăng thêm.
- Lý do tăng, chứng cứ từ bên có quyền yêu cầu hoặc khách hàng.
- Số dư có thể sử dụng và hạn mức còn lại tại thời điểm tăng.
- Thời hạn giữ chỗ mới, phạm vi giao dịch và cấp phê duyệt.

Ví dụ, giữ chỗ ban đầu là 8 triệu đồng và bên chấp nhận thanh toán gửi yêu cầu tăng lên 11 triệu đồng. Phần tăng thêm là 3 triệu đồng. Ngân hàng chỉ dành thêm 3 triệu đồng sau khi kiểm tra đủ điều kiện và số dư có thể sử dụng. Không tạo thêm một khoản giữ chỗ 11 triệu đồng bên cạnh khoản 8 triệu đồng cũ, vì như vậy tổng hạn chế sẽ thành 19 triệu đồng.

Nếu tài khoản không đủ số dư có thể sử dụng cho phần tăng, ngân hàng xử lý theo quy tắc của sản phẩm: từ chối phần tăng, yêu cầu phê duyệt hoặc áp dụng hạn mức được phép. Không được âm thầm giảm các khoản giữ chỗ khác hoặc bỏ qua phong tỏa đang có hiệu lực để đáp ứng yêu cầu mới.

Khi tăng giữ chỗ, số dư ghi sổ không đổi. Số dư có thể sử dụng giảm đúng phần tăng đã được chấp nhận. Mỗi lần điều chỉnh phải có phiên bản hoặc sự kiện mới để tra cứu số tiền trước và sau.

## 5. Tăng số tiền phong tỏa

Tăng phong tỏa chỉ được thực hiện khi có căn cứ và đúng thẩm quyền. Căn cứ có thể là văn bản sửa đổi, quyết định bổ sung, yêu cầu mới hoặc điều khoản cho phép ngân hàng tăng phạm vi hạn chế. Yêu cầu của khách hàng hoặc thông báo miệng không đủ để thay đổi một quyết định phong tỏa có tính ràng buộc nếu quy trình đòi hỏi chứng từ chính thức.

Trước khi tăng, phải xác minh:

1. Căn cứ mới có đúng chủ thể ban hành, còn hiệu lực và áp dụng cho khách hàng/tài khoản đó không.
2. Số tiền mới là tổng số tiền cần phong tỏa hay chỉ là phần tăng thêm.
3. Đồng tiền, tài khoản, phạm vi và thời điểm hiệu lực có rõ ràng không.
4. Phần tiền đã bị hạn chế trước đó có thuộc cùng quyết định hoặc cùng nghĩa vụ không.
5. Người kiểm tra và người phê duyệt có đủ thẩm quyền không.

Ví dụ, quyết định ban đầu phong tỏa 12 triệu đồng, văn bản sửa đổi yêu cầu tổng số tiền phong tỏa là 15 triệu đồng. Phần tăng thêm là 3 triệu đồng. Nếu văn bản mới nói rõ yêu cầu phong tỏa bổ sung 15 triệu đồng, tổng số tiền có thể phải là 27 triệu đồng. Nhân viên không được tự diễn giải hai cách này; phải căn cứ nội dung văn bản hoặc yêu cầu làm rõ qua kênh có thẩm quyền.

Nếu số dư hiện tại thấp hơn số tiền cần phong tỏa, ngân hàng ghi nhận số tiền yêu cầu, số tiền đã hạn chế được và phần còn thiếu theo đúng quy trình. Với quyết định áp dụng lên tiền vào trong tương lai, khoản tiền mới có thể phải bị hạn chế khi ghi Có. Với quyết định chỉ áp dụng lên số dư hiện có tại một thời điểm, không tự mở rộng sang tiền phát sinh sau đó nếu văn bản không cho phép.

Việc tăng phong tỏa không tự tạo bút toán ghi Nợ. Số dư ghi sổ giữ nguyên; số dư có thể sử dụng giảm theo số tiền thực tế bị hạn chế.

## 6. Giảm số tiền đang bị giữ chỗ

Giảm giữ chỗ xảy ra khi giao dịch được quyết toán một phần, bên chấp nhận thanh toán điều chỉnh số tiền, khách hàng hủy một phần yêu cầu hoặc ngân hàng nhận được chỉ thị giải phóng phần tiền không còn cần thiết.

Ví dụ, khoản giữ chỗ là 11 triệu đồng nhưng giao dịch cuối cùng chỉ cần 9 triệu đồng. Ngân hàng ghi Nợ 9 triệu đồng khi quyết toán và giải phóng 2 triệu đồng còn lại. Nếu giao dịch chưa quyết toán mà yêu cầu giảm giữ chỗ từ 11 triệu xuống 9 triệu, phần 2 triệu đồng được giải phóng theo quy tắc của giao dịch.

Phải phân biệt giảm giữ chỗ trước quyết toán và quyết toán một phần:

| Tình huống | Cách xử lý | Tác động số dư |
|---|---|---|
| Giảm giữ chỗ, chưa ghi Nợ | Cập nhật khoản giữ từ số cũ xuống số mới; giải phóng phần chênh lệch | Số dư ghi sổ không đổi; số dư có thể sử dụng tăng phần được giải phóng. |
| Quyết toán thấp hơn số giữ | Ghi Nợ số tiền quyết toán; giải phóng phần giữ dư | Số dư ghi sổ giảm theo số đã quyết toán; số dư khả dụng được tính lại sau khi bỏ giữ chỗ cũ. |
| Hủy toàn bộ giao dịch | Hủy hoặc giải phóng khoản giữ sau khi xác minh trạng thái giao dịch | Không ghi Nợ nếu giao dịch chưa hạch toán; số dư có thể sử dụng phục hồi. |
| Đã ghi Nợ nhưng sau đó được hoàn trả | Ghi nhận giao dịch hoàn trả hoặc bút toán đảo có tham chiếu | Số dư ghi sổ tăng theo bút toán hoàn trả; không chỉ xóa khoản giữ cũ để giả lập hoàn tiền. |

Nếu bên gửi yêu cầu giảm nhưng giao dịch đã được quyết toán và ghi Nợ, ngân hàng không được chỉnh sửa số tiền bút toán gốc. Phần chênh lệch phải được xử lý bằng giao dịch hoàn trả, điều chỉnh hoặc tranh chấp theo đúng nghiệp vụ.

## 7. Giảm số tiền phong tỏa

Giảm phong tỏa làm tăng phần tiền khách hàng có thể sử dụng, vì vậy phải có căn cứ giải tỏa một phần. Căn cứ có thể là văn bản sửa đổi hoặc giải tỏa, xác nhận nghĩa vụ đã giảm, quyết định của người có thẩm quyền hoặc điều kiện giải tỏa được quy định rõ trong hợp đồng.

Hồ sơ giảm cần xác định số tiền trước khi giảm, số tiền còn phải phong tỏa, số tiền được giải tỏa, tài khoản, đồng tiền, thời điểm hiệu lực và thẩm quyền. Nếu quyết định yêu cầu phong tỏa tổng cộng 15 triệu đồng và văn bản mới giải tỏa 4 triệu đồng, số tiền còn phong tỏa là 11 triệu đồng. Không giải tỏa toàn bộ 15 triệu đồng chỉ vì có một yêu cầu giảm 4 triệu đồng.

Nếu phong tỏa theo nhiều quyết định độc lập, giải tỏa một quyết định không tự động gỡ các quyết định còn lại. Ví dụ, tài khoản có hai khoản phong tỏa 5 triệu và 7 triệu đồng theo hai căn cứ riêng. Văn bản giải tỏa khoản thứ nhất chỉ làm giảm 5 triệu đồng; 7 triệu đồng còn lại tiếp tục bị hạn chế.

Giải tỏa không tạo bút toán ghi Có. Số dư ghi sổ không đổi; số dư có thể sử dụng tăng theo số tiền được giải tỏa, trừ khi còn giữ chỗ hoặc hạn chế khác.

## 8. Thay thế số tiền hoặc khoản hạn chế đang có

Thay thế là trường hợp khoản hạn chế cũ được cập nhật bằng một khoản hoặc chỉ thị mới. Có thể xảy ra khi:

- Một khoản giữ chỗ được thay bằng số tiền quyết toán cuối cùng.
- Yêu cầu giữ chỗ cũ được thay bằng yêu cầu mới có số tiền hoặc thời hạn khác.
- Quyết định phong tỏa được sửa đổi hoặc thay thế bằng văn bản mới.
- Phạm vi tài khoản hoặc phần tiền bị hạn chế thay đổi theo căn cứ mới.
- Một khoản tiền bị hạn chế được thay thế bằng tài sản bảo đảm hoặc biện pháp khác nếu hợp đồng và cấp có thẩm quyền cho phép.

Quy tắc quan trọng là phải xác định rõ quan hệ giữa khoản cũ và khoản mới. Nếu chỉ thị mới thay thế chỉ thị cũ, tổng số tiền bị hạn chế sau thay thế phải bằng số tiền mới có hiệu lực, không phải tổng số tiền cũ cộng số tiền mới.

Ví dụ, khoản giữ chỗ cũ là 10 triệu đồng, yêu cầu mới thay thế thành 7 triệu đồng. Sau khi thay thế, tổng số tiền bị giữ cho giao dịch đó là 7 triệu đồng; 3 triệu đồng được giải phóng. Không để đồng thời khoản giữ 10 triệu cũ và khoản giữ 7 triệu mới cùng có hiệu lực.

Khi thay thế quyết định phong tỏa, ngân hàng cần kiểm tra văn bản mới có nói rõ thay thế toàn bộ, thay thế một phần hay bổ sung thêm. Nếu văn bản chỉ bổ sung, khoản cũ vẫn còn hiệu lực trong phạm vi chưa bị thay đổi. Nếu văn bản thay thế, khoản cũ phải được kết thúc tại thời điểm văn bản mới có hiệu lực và khoản mới phải bắt đầu theo đúng thời điểm đó.

Nếu thay thế bằng khoản hạn chế trên tài khoản khác, phải xác minh chủ sở hữu, đồng tiền, quyền định đoạt và phạm vi căn cứ. Không được giải tỏa tài khoản cũ trước khi biện pháp thay thế đã được chấp nhận và có hiệu lực nếu điều đó tạo ra khoảng thời gian không còn bảo đảm nghĩa vụ. Ngược lại, không để hai khoản cùng bị hạn chế vĩnh viễn nếu quyết định chỉ yêu cầu một khoản thay thế.

Quy trình thay thế nên ghi nhận liên kết old restriction ID và new restriction ID, thời điểm kết thúc khoản cũ, thời điểm bắt đầu khoản mới, số tiền chuyển tiếp và kết quả xác nhận. Nếu cần tránh khoảng trống hoặc hạn chế kép, hai thay đổi phải được xử lý như một lần thay đổi nghiệp vụ thống nhất.

## 9. Thứ tự ưu tiên và khoản hạn chế chồng lấn

Một tài khoản có thể đồng thời có nhiều khoản giữ chỗ và phong tỏa. Ngân hàng phải biết khoản nào đang chiếm dụng phần tiền nào, căn cứ nào được ưu tiên và một phần tiền có đang bị tính trùng hay không.

Các nguyên tắc cần áp dụng:

- Mỗi khoản hạn chế có mã riêng, căn cứ riêng và số tiền riêng.
- Tổng số tiền bị giữ chỗ không vượt phần số dư có thể dùng để bảo đảm các giao dịch, trừ trường hợp sản phẩm có hạn mức bổ sung được phép.
- Phong tỏa theo quyết định phải được áp dụng theo đúng phạm vi và thứ tự ưu tiên do quy định hoặc quyết định xác định.
- Nếu giữ chỗ và phong tỏa cùng bao phủ một phần tiền, hệ thống phải phân biệt phần giao nhau để không trừ hai lần khi tính số dư có thể sử dụng.
- Không tự chuyển phần phong tỏa từ tài khoản này sang tài khoản khác hoặc từ khách hàng này sang khách hàng khác nếu căn cứ không cho phép.

Ví dụ, tài khoản có số dư ghi sổ 30 triệu đồng, một lệnh chuyển tiền đang giữ 5 triệu đồng và một quyết định phong tỏa 10 triệu đồng. Nếu 5 triệu đồng giữ chỗ nằm hoàn toàn trong 10 triệu đồng đã phong tỏa, số tiền bị hạn chế hiệu dụng không phải 15 triệu đồng. Ngân hàng cần xử lý xung đột theo chính sách: có thể từ chối giữ chỗ trên phần tiền đã phong tỏa hoặc ghi nhận phần giao nhau nhưng chỉ trừ một lần. Không để số dư có thể sử dụng bị giảm sai 5 triệu đồng.

Nếu có nhiều quyết định phong tỏa, cần theo dõi số tiền theo từng căn cứ, kể cả khi tổng số tiền yêu cầu vượt số dư hiện tại. Điều này giúp ngân hàng xác định khoản nào được thực hiện trước, phần nào chưa được bảo đảm và cách áp dụng lên tiền ghi Có mới nếu căn cứ cho phép.

## 10. Tác động đến bút toán và số dư

Tăng, giảm hoặc thay thế một khoản giữ chỗ/phong tỏa là thay đổi trạng thái hạn chế. Chỉ giao dịch tài chính hoặc quyết định xử lý tiền mới làm phát sinh bút toán.

| Sự kiện | Bút toán trên tài khoản khách hàng | Số dư ghi sổ | Số dư có thể sử dụng |
|---|---|---|---|
| Tạo giữ chỗ 5 triệu đồng | Không ghi Nợ chỉ vì giữ chỗ | Không đổi | Giảm 5 triệu đồng nếu khoản giữ có hiệu lực |
| Tăng giữ chỗ từ 5 lên 8 triệu đồng | Không ghi Nợ | Không đổi | Giảm thêm 3 triệu đồng |
| Giảm giữ chỗ từ 8 xuống 6 triệu đồng | Không ghi Có | Không đổi | Tăng 2 triệu đồng |
| Giải phóng toàn bộ giữ chỗ | Không ghi Có nếu chưa từng ghi Nợ | Không đổi | Tăng phần giữ được giải phóng |
| Phong tỏa thêm 4 triệu đồng | Không ghi Nợ chỉ vì phong tỏa | Không đổi | Giảm 4 triệu đồng trong phạm vi chưa bị hạn chế trước đó |
| Giải tỏa 4 triệu đồng | Không ghi Có | Không đổi | Tăng 4 triệu đồng nếu không còn hạn chế khác |
| Thay thế khoản giữ 8 triệu bằng 6 triệu | Không ghi Nợ/Có do thao tác thay thế | Không đổi | Tăng 2 triệu đồng |
| Giao dịch quyết toán 6 triệu từ khoản giữ 8 triệu | Nợ tiền gửi khách hàng 6 triệu; bút toán đối ứng theo nghiệp vụ | Giảm 6 triệu đồng | Tính lại sau khi giải phóng phần giữ còn lại 2 triệu đồng |
| Hoàn trả khoản đã ghi Nợ | Ghi Có theo bút toán hoàn trả/đảo có căn cứ | Tăng theo khoản hoàn trả | Tăng sau khi xét hạn chế khác |

Ví dụ đầy đủ: tài khoản có số dư ghi sổ 40 triệu đồng và đang giữ chỗ 10 triệu đồng. Số dư có thể sử dụng là 30 triệu đồng. Bên thanh toán gửi yêu cầu thay thế số tiền giữ chỗ thành 7 triệu đồng. Ngân hàng cập nhật khoản giữ chỗ còn 7 triệu, giải phóng 3 triệu; số dư ghi sổ vẫn 40 triệu, số dư có thể sử dụng tăng lên 33 triệu. Khi giao dịch quyết toán 6 triệu đồng, ngân hàng ghi Nợ 6 triệu và giải phóng 1 triệu còn lại. Số dư ghi sổ còn 34 triệu, số dư có thể sử dụng cũng là 34 triệu nếu không còn khoản hạn chế khác.

## 11. Giao dịch chưa rõ kết quả và yêu cầu gửi lại

Nếu ngân hàng đã nhận lệnh tạo, tăng hoặc giảm giữ chỗ nhưng phản hồi bị gián đoạn, khách hàng hoặc hệ thống có thể gửi lại yêu cầu. Phải phân biệt lần gửi lại cùng chỉ thị với một chỉ thị mới.

| Trường hợp | Dấu hiệu | Xử lý |
|---|---|---|
| Gửi lại cùng yêu cầu điều chỉnh | Cùng mã yêu cầu, cùng khoản hạn chế và cùng nội dung thay đổi | Tra cứu kết quả đã có và trả lại; không tăng/giảm lần hai |
| Yêu cầu điều chỉnh mới | Mã yêu cầu khác và khách hàng/bên có thẩm quyền xác nhận thay đổi mới | Kiểm tra số tiền hiện tại và phần chênh lệch; xử lý như một thay đổi mới |
| Cùng mã nhưng khác số tiền | Mã tham chiếu cũ nhưng nội dung mới thay đổi | Từ chối hoặc chuyển ngoại lệ xung đột; không ghi đè |
| Không rõ đã áp dụng hay chưa | Không có phản hồi cuối hoặc hệ thống đối tác chưa xác nhận | Tra cứu theo mã gốc, kiểm tra trạng thái khoản hạn chế và sổ cái; không tạo khoản mới để thử lại |

Ví dụ, tài khoản có khoản giữ chỗ 5 triệu đồng. Yêu cầu HLD-901 tăng lên 8 triệu đồng đã được tiếp nhận nhưng ứng dụng timeout. Khi gửi lại HLD-901, ngân hàng phải trả trạng thái của yêu cầu gốc. Nếu yêu cầu đã áp dụng, khoản giữ chỗ là 8 triệu đồng, không phải 11 triệu đồng. Sau đó khách hàng chủ động gửi yêu cầu HLD-902 tăng lên 9 triệu đồng. Đây là yêu cầu mới; ngân hàng chỉ tăng thêm 1 triệu đồng sau khi xác minh và kiểm tra số dư có thể sử dụng.

Tương tự, nếu một lệnh chuyển tiền đã được ghi Nợ trong khi khoản giữ chỗ chưa được giải phóng do lỗi phản hồi, ngân hàng phải đối chiếu bút toán với khoản giữ chỗ. Không giữ đồng thời toàn bộ khoản đã ghi Nợ và khoản giữ cũ làm giảm số dư hai lần.

## 12. Tải cao, tính đúng số dư và đối soát cuối ngày

Trong thời điểm nhiều giao dịch đồng thời, việc tăng hoặc giảm khoản hạn chế phải được tính trên trạng thái mới nhất của tài khoản. Nếu hai yêu cầu cùng tăng giữ chỗ dựa trên một số dư cũ, tổng giữ chỗ có thể vượt số dư có thể sử dụng. Nếu một yêu cầu giải tỏa và một yêu cầu phong tỏa mới diễn ra đồng thời, ngân hàng phải áp dụng đúng thứ tự hiệu lực và căn cứ của từng yêu cầu.

Các yêu cầu vận hành cần được xác định theo từng kênh và loại giao dịch:

- Độ trễ từ khi nhận yêu cầu đến khi kiểm tra thẩm quyền, tính phần chênh lệch, cập nhật khoản hạn chế và trả kết quả; theo dõi p95 và p99.
- Số dư có thể sử dụng phải phản ánh các khoản giữ chỗ/phong tỏa mới nhất và các bút toán đã hạch toán.
- Hai yêu cầu độc lập phải được kiểm tra trên cùng trạng thái số dư đã cập nhật; không cùng sử dụng một phần tiền.
- Retry cùng mã không tạo thêm khoản hạn chế; hai yêu cầu khác mã và được xác nhận riêng được xét độc lập.
- Thay thế phải không tạo khoảng trống không được bảo vệ và không để hạn chế kép ngoài chỉ thị.
- Khi kết quả chưa rõ, giữ trạng thái chờ tra soát và không tự ghi Nợ, ghi Có hoặc giải phóng khoản hạn chế.

Đối soát cuối ngày cần so khớp:

1. Số dư ghi sổ và số dư có thể sử dụng theo tài khoản, đồng tiền.
2. Danh sách khoản giữ chỗ và phong tỏa đang hiệu lực, đã tăng, giảm, thay thế hoặc giải tỏa.
3. Số tiền yêu cầu, số tiền đang hạn chế, số tiền đã quyết toán và số tiền còn thiếu nếu căn cứ vượt số dư.
4. Bút toán ghi Nợ/Ghi Có phát sinh từ giao dịch quyết toán, thu phí, hoàn trả hoặc xử lý tiền.
5. Các khoản hạn chế chồng lấn và phần tiền bị tính trùng nếu có.
6. Các yêu cầu điều chỉnh chưa rõ kết quả, mã tham chiếu, người phụ trách và thời hạn xử lý.

Nếu khoản giữ chỗ đã được thay thế nhưng hệ thống sản phẩm và sổ cái chưa đồng bộ, phải xác định phần nào là trạng thái hạn chế và phần nào là bút toán tài chính. Không tạo bút toán bù chỉ để làm hai hệ thống hiển thị cùng số. Nếu giao dịch đã ghi Nợ nhưng kết quả thanh toán chưa rõ, tra cứu mã lệnh gốc và xử lý hoàn trả/đảo khi có bằng chứng; không gửi lệnh mới hoặc giải phóng giữ chỗ theo suy đoán.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| FH-01 | Tạo khoản giữ chỗ 5 triệu đồng trên tài khoản có đủ số dư | Số dư ghi sổ không đổi; số dư có thể sử dụng giảm đúng 5 triệu đồng. |
| FH-02 | Tăng giữ chỗ từ 8 lên 11 triệu đồng | Chỉ tăng thêm 3 triệu đồng; không tạo thêm khoản giữ 11 triệu bên cạnh khoản 8 triệu cũ. |
| FH-03 | Tăng giữ chỗ khi số dư có thể sử dụng không đủ | Từ chối phần tăng hoặc chuyển phê duyệt theo chính sách; không làm số dư âm ngoài hạn mức được phép. |
| FH-04 | Giảm giữ chỗ từ 11 xuống 9 triệu đồng trước quyết toán | Giải phóng đúng 2 triệu đồng; số dư ghi sổ không đổi. |
| FH-05 | Quyết toán 9 triệu đồng từ khoản giữ 11 triệu đồng | Ghi Nợ 9 triệu đồng và giải phóng 2 triệu còn lại; không trừ khoản giữ hai lần. |
| FH-06 | Hủy giao dịch khi khoản giữ chưa được hạch toán | Giải phóng khoản giữ sau khi xác minh hủy; không tạo bút toán ghi Có giả. |
| FH-07 | Phong tỏa thêm 3 triệu đồng theo văn bản sửa đổi hợp lệ | Kiểm tra văn bản là số tiền tổng mới hay phần bổ sung; áp dụng đúng phần tăng và lưu căn cứ. |
| FH-08 | Quyết định phong tỏa 15 triệu đồng được sửa giảm 4 triệu đồng | Số tiền còn phong tỏa là 11 triệu đồng; chỉ giải tỏa 4 triệu. |
| FH-09 | Có hai quyết định phong tỏa độc lập 5 triệu và 7 triệu đồng; chỉ một quyết định được giải tỏa | Chỉ giải tỏa khoản thuộc quyết định đó; khoản còn lại tiếp tục hiệu lực. |
| FH-10 | Văn bản mới thay thế quyết định phong tỏa cũ bằng số tiền thấp hơn | Kết thúc khoản cũ và áp dụng khoản mới đúng thời điểm; giải phóng phần chênh lệch theo văn bản. |
| FH-11 | Văn bản mới chỉ bổ sung một khoản phong tỏa | Giữ hiệu lực khoản cũ và cộng phần bổ sung đúng căn cứ; không hiểu nhầm thành thay thế. |
| FH-12 | Phong tỏa yêu cầu lớn hơn số dư hiện tại | Theo dõi số tiền yêu cầu, số tiền đã hạn chế và phần chưa thực hiện; không ghi Nợ hoặc làm số dư ghi sổ âm. |
| FH-13 | Tiền chuyển đến khi quyết định phong tỏa còn phần chưa thực hiện | Chỉ hạn chế khoản tiền mới nếu phạm vi quyết định cho phép; ghi nhận đúng thời điểm và số tiền. |
| FH-14 | Một phần tiền vừa bị giữ chỗ vừa nằm trong khoản phong tỏa | Không trừ hai lần cùng phần tiền khi tính số dư có thể sử dụng; áp dụng quy tắc ưu tiên đã xác định. |
| FH-15 | Thay thế khoản giữ chỗ 10 triệu bằng khoản mới 7 triệu | Tổng giữ chỗ sau thay thế là 7 triệu; giải phóng 3 triệu và lưu liên kết giữa hai phiên bản. |
| FH-16 | Thay thế hạn chế trên tài khoản khác | Chỉ giải tỏa khoản cũ khi khoản mới đã được chấp nhận và có hiệu lực theo căn cứ; không tạo khoảng trống bảo đảm. |
| FH-17 | Cùng mã yêu cầu tăng giữ chỗ được gửi lại sau timeout | Trả trạng thái yêu cầu gốc; không áp dụng phần tăng lần thứ hai. |
| FH-18 | Hai yêu cầu điều chỉnh độc lập được gửi với hai mã khác nhau | Kiểm tra tuần tự trên số dư và khoản hạn chế mới nhất; mỗi thay đổi được ghi nhận một lần. |
| FH-19 | Giao dịch đã ghi Nợ nhưng khoản giữ chỗ chưa được giải phóng do lỗi | Đối chiếu bút toán và giữ chỗ theo mã giao dịch; không làm giảm số dư có thể sử dụng hai lần. |
| FH-20 | Đối soát cuối ngày phát hiện số tiền hạn chế trên hồ sơ sản phẩm khác sổ cái hoặc quyết định gốc | Lập ngoại lệ có mã khoản hạn chế, tài khoản, số tiền, căn cứ, trạng thái bút toán, người phụ trách và thời hạn; điều chỉnh sau khi có xác minh và phê duyệt. |

Quản lý tăng, giảm và thay thế số tiền bị hạn chế đạt yêu cầu khi mỗi thay đổi có căn cứ và thẩm quyền, phần chênh lệch được tính chính xác, khoản cũ và khoản mới có liên kết lịch sử, số dư ghi sổ không bị thay đổi bởi thao tác hạn chế đơn thuần, số dư có thể sử dụng không bị tính trùng và mọi giao dịch chưa rõ kết quả được đối soát đến khi có kết luận.
