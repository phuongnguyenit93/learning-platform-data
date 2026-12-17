# Giữ tiền cho giao dịch làm giảm phần thấu chi còn dùng

Thấu chi cho phép khách hàng chi vượt số dư tiền gửi trong giới hạn, thời hạn và điều kiện đã được ngân hàng phê duyệt. Khi ngân hàng chấp nhận một giao dịch nhưng chưa quyết toán, ngân hàng có thể giữ chỗ một khoản tiền để bảo đảm giao dịch đó có nguồn thanh toán. Khoản giữ chỗ làm giảm số dư khả dụng và phần hạn mức thấu chi còn có thể sử dụng cho giao dịch khác.

Giữ chỗ không đồng nghĩa với giải ngân thấu chi hoặc ghi nhận dư nợ gốc ngay tại thời điểm cấp phép. Đây là khoản dự trữ sức mua/khả năng chi tiêu trong khi chờ giao dịch được quyết toán, hủy hoặc hết hiệu lực. Khi giao dịch được hạch toán, khoản giữ chỗ phải được tất toán hoặc chuyển đổi tương ứng để không tính hai lần vào mức sử dụng thấu chi.

Phân tích nghiệp vụ phải xác định được số dư ghi sổ, hạn mức thấu chi có hiệu lực, dư nợ thấu chi đã sử dụng, các khoản đang giữ chỗ, số tiền được phép chi tiếp và trạng thái từng giao dịch. Đặc biệt, phải phân biệt một yêu cầu được gửi lại do timeout với hai giao dịch độc lập mà khách hàng thực sự thực hiện.

## 1. Các khái niệm số dư và hạn mức

| Khái niệm | Ý nghĩa | Có thay đổi khi chỉ giữ chỗ không? |
|---|---|---|
| Số dư ghi sổ | Số tiền đã được hạch toán trên tài khoản tiền gửi tại thời điểm tra cứu | Không |
| Hạn mức thấu chi được cấp | Trần tín dụng tối đa ngân hàng cho phép khách hàng sử dụng | Không |
| Dư nợ thấu chi đã sử dụng | Phần tiền khách hàng đã chi vượt số dư tiền gửi và đã được ghi nhận là khoản phải thu thấu chi | Không tăng chỉ vì giữ chỗ |
| Khoản giữ chỗ | Số tiền được dành riêng cho giao dịch đã được chấp nhận nhưng chưa quyết toán | Có, tăng khi giữ chỗ được xác lập |
| Số dư khả dụng | Số tiền khách hàng còn có thể chi, gồm phần tiền gửi còn dùng và phần thấu chi còn được phép dùng, sau các khoản giữ chỗ/hạn chế | Có, giảm |
| Hạn mức thấu chi còn khả dụng | Phần hạn mức chưa sử dụng và chưa bị dành chỗ cho giao dịch đang chờ | Có, giảm khi giữ chỗ sử dụng đến phần thấu chi |
| Giao dịch đang chờ | Giao dịch đã được tiếp nhận/cấp phép nhưng chưa hoàn tất quyết toán hoặc hạch toán | Có thể làm giảm khả dụng |

Không dùng số dư ghi sổ để trả lời khách hàng còn có thể chi bao nhiêu. Khi tài khoản có thấu chi, số dư ghi sổ có thể bằng 0 hoặc âm nhưng khách hàng vẫn còn hạn mức khả dụng; ngược lại, số dư ghi sổ dương không có nghĩa toàn bộ số tiền đó còn dùng được nếu đã có khoản giữ chỗ hoặc phong tỏa.

## 2. Công thức tính số dư khả dụng

Với tài khoản có hạn mức thấu chi, một cách biểu diễn tổng quát là:

\[
\text{Số dư khả dụng}
= \text{Số dư ghi sổ}
+ \text{Hạn mức thấu chi có hiệu lực}
- \text{Tổng khoản giữ chỗ}
- \text{Khoản phong tỏa/hạn chế khác}
\]

Kết quả chỉ có ý nghĩa khi các khoản giữ chỗ và hạn chế chưa được phản ánh trong số dư ghi sổ hoặc trong phần hạn mức đã sử dụng. Không trừ một khoản hai lần nếu khoản đó đã được chuyển thành bút toán ghi sổ hoặc đã được tính trong dư nợ thấu chi.

Phần thấu chi còn có thể dùng cần được xác định riêng:

\[
\text{Thấu chi còn khả dụng}
= \text{Hạn mức thấu chi có hiệu lực}
- \text{Dư nợ thấu chi đã sử dụng}
- \text{Phần giữ chỗ dự kiến dùng thấu chi}
\]

Phần giữ chỗ dự kiến dùng thấu chi là phần khoản giữ chỗ vượt quá tiền gửi còn có thể sử dụng theo thứ tự ưu tiên của sản phẩm. Nếu ngân hàng quy định các khoản phong tỏa khác cũng chiếm hạn mức, chúng phải được đưa vào phép tính theo đúng chính sách.

Hạn mức có hiệu lực có thể thấp hơn hạn mức ban đầu được duyệt nếu đã hết thời hạn, bị giảm, tạm dừng hoặc có điều kiện sử dụng chưa được đáp ứng. Không dùng hạn mức danh nghĩa đã phê duyệt để tính khả dụng khi hợp đồng không còn hiệu lực.

## 3. Thứ tự sử dụng tiền gửi và hạn mức thấu chi

Ngân hàng cần quy định rõ khoản chi được bù từ nguồn nào trước. Một cách thường gặp là sử dụng số dư tiền gửi có thể dùng trước, phần vượt mới sử dụng thấu chi. Tuy nhiên, thứ tự thực tế phải theo hợp đồng và cấu hình sản phẩm.

Ví dụ tài khoản có:

| Khoản mục | Số tiền |
|---|---:|
| Số dư ghi sổ | 2.000.000 đồng |
| Hạn mức thấu chi có hiệu lực | 8.000.000 đồng |
| Dư nợ thấu chi đã sử dụng | 0 đồng |
| Giữ chỗ trước đó | 0 đồng |
| **Số dư khả dụng trước giao dịch mới** | **10.000.000 đồng** |

Khách hàng thực hiện giao dịch 6.000.000 đồng. Ngân hàng giữ chỗ 6 triệu đồng:

- 2 triệu được bảo đảm bằng số dư tiền gửi hiện có.
- 4 triệu dự kiến sử dụng hạn mức thấu chi.
- Số dư ghi sổ vẫn là 2 triệu cho đến khi giao dịch được hạch toán.
- Dư nợ thấu chi đã ghi sổ vẫn là 0.
- Hạn mức thấu chi còn khả dụng giảm từ 8 triệu xuống 4 triệu.
- Số dư khả dụng tổng còn 4 triệu.

Nếu khách hàng tiếp tục giao dịch 3 triệu đồng độc lập, ngân hàng có thể giữ chỗ thêm 3 triệu trong giới hạn còn lại. Sau giao dịch thứ hai, tổng giữ chỗ là 9 triệu; phần sử dụng thấu chi dự kiến là 7 triệu và phần thấu chi còn khả dụng là 1 triệu.

Không được coi 6 triệu đã giữ chỗ là dư nợ thấu chi đã giải ngân. Khi giao dịch được clearing/hạch toán, hệ thống mới xác định số tiền thực tế ghi Nợ và chuyển phần tương ứng thành dư nợ nếu tài khoản chuyển sang âm.

## 4. Giữ chỗ làm giảm hạn mức còn dùng như thế nào?

Giữ chỗ làm giảm phần khả dụng vì ngân hàng phải dành nguồn thanh toán cho giao dịch đã được chấp nhận. Nếu không trừ khoản giữ chỗ, khách hàng có thể tiếp tục chi cùng một phần tiền hoặc hạn mức cho nhiều giao dịch, dẫn đến tổng nghĩa vụ vượt giới hạn.

Một khoản giữ chỗ có thể được tài trợ từ:

- Số dư tiền gửi chưa bị giữ chỗ hoặc phong tỏa.
- Phần thấu chi còn khả dụng.
- Kết hợp cả tiền gửi và thấu chi.

Ngân hàng phải ghi nhận phần giữ chỗ phân bổ cho từng nguồn. Điều này giúp biết giao dịch đang chiếm tiền gửi hay đang chiếm hạn mức tín dụng, đồng thời tính đúng hạn mức còn lại khi giao dịch được hủy hoặc quyết toán.

Ví dụ tài khoản có số dư ghi sổ 1 triệu đồng, hạn mức thấu chi 5 triệu đồng và đã có khoản giữ chỗ 2 triệu đồng. Nếu khoản giữ chỗ trước được phân bổ 1 triệu từ tiền gửi và 1 triệu từ thấu chi, khả năng chi tiếp là:

\[
1 + 5 - 2 = 4 \text{ triệu đồng}
\]

Một giao dịch mới 4 triệu có thể được xét nếu không có hạn chế khác. Giao dịch 4,5 triệu phải bị từ chối hoặc xử lý theo cơ chế được phê duyệt, vì sẽ vượt phần khả dụng.

## 5. Vòng đời khoản giữ chỗ

Khoản giữ chỗ phải có trạng thái rõ ràng, thời điểm bắt đầu, số tiền, đồng tiền, mã tham chiếu và điều kiện kết thúc.

| Trạng thái | Ý nghĩa | Tác động khả dụng |
|---|---|---|
| Chưa giữ chỗ | Yêu cầu mới tiếp nhận, chưa có kết quả cấp phép | Chưa chiếm hạn mức |
| Đang kiểm tra | Đang xác minh thẻ/tài khoản, số dư, hạn mức và điều kiện | Chưa được tính là giữ chỗ cuối cùng nếu chưa chấp nhận |
| Đã giữ chỗ | Giao dịch được chấp nhận và nguồn tiền được dành riêng | Giảm số dư khả dụng và phần thấu chi còn dùng |
| Đã quyết toán một phần | Một phần giao dịch đã clearing/hạch toán, phần còn lại vẫn chờ | Phần đã hạch toán chuyển thành sử dụng thực tế; phần còn chờ tiếp tục giữ chỗ |
| Đã quyết toán toàn bộ | Giao dịch được ghi sổ đầy đủ | Giữ chỗ được tất toán; số tiền thực tế trở thành ghi Nợ/dư nợ tương ứng |
| Đã hủy/đảo | Giao dịch bị hủy hoặc reversal hợp lệ | Giải phóng phần giữ chỗ còn lại |
| Hết hiệu lực | Quá thời gian giữ chỗ theo quy tắc và không còn căn cứ tiếp tục giữ | Giải phóng theo quy trình, trừ trường hợp có tranh chấp/ngoại lệ cần giữ lại |
| Đang tra soát | Chưa xác định được giao dịch đã hoàn tất, hủy hay còn nghĩa vụ | Không tự giải phóng hoặc giữ vô thời hạn; xử lý theo quy tắc tra soát |

Không chuyển trạng thái sang “đã quyết toán” chỉ vì nhận được phản hồi tiếp nhận. Phải có chứng từ clearing/settlement hoặc sự kiện hạch toán hợp lệ.

## 6. Quy trình giữ chỗ khi cấp phép giao dịch

Khi nhận yêu cầu chi từ tài khoản thấu chi, ngân hàng cần:

1. Xác định đúng tài khoản, chủ tài khoản và trạng thái tài khoản.
2. Kiểm tra hạn mức thấu chi có hiệu lực, thời hạn, đồng tiền và mục đích sử dụng.
3. Tính số dư ghi sổ, dư nợ thấu chi đã sử dụng, các khoản giữ chỗ và phong tỏa hiện có.
4. Tính số dư khả dụng và phần thấu chi còn khả dụng.
5. Kiểm tra loại giao dịch, hạn mức từng lần/ngày, quyền người dùng và các kiểm soát rủi ro.
6. Nếu đủ điều kiện, tạo khoản giữ chỗ với mã giao dịch duy nhất và phân bổ vào nguồn tiền gửi/thấu chi.
7. Trả kết quả cấp phép và thời hạn giữ chỗ cho kênh yêu cầu.
8. Theo dõi clearing, reversal, hủy hoặc hết hiệu lực để tất toán khoản giữ chỗ.

Nếu không đủ khả dụng, ngân hàng phải từ chối với lý do phù hợp, ví dụ vượt hạn mức thấu chi, tài khoản bị hạn chế, hạn mức hết hiệu lực hoặc vượt hạn mức giao dịch. Không giữ chỗ một phần nếu sản phẩm không cho phép cấp phép một phần.

## 7. Ví dụ giao dịch được giữ chỗ rồi quyết toán thấp hơn

Tài khoản có số dư ghi sổ 2 triệu đồng, hạn mức thấu chi 8 triệu đồng. Ngân hàng cấp phép và giữ chỗ 6 triệu đồng, trong đó 2 triệu từ tiền gửi và 4 triệu từ hạn mức thấu chi.

Sau đó merchant gửi clearing 5,8 triệu đồng:

- Giao dịch ghi Nợ thực tế 5,8 triệu.
- Số dư tài khoản sau hạch toán là âm 3,8 triệu đồng nếu không có phát sinh khác.
- Dư nợ thấu chi được ghi nhận là 3,8 triệu.
- Khoản giữ chỗ 6 triệu được tất toán.
- Phần 200.000 đồng chênh lệch được giải phóng.
- Hạn mức thấu chi còn khả dụng là 4,2 triệu đồng.

Không vừa giữ chỗ 6 triệu vừa ghi nhận dư nợ 3,8 triệu như hai nghĩa vụ riêng. Khi clearing, giữ chỗ phải được thay thế bằng số tiền đã hạch toán; phần chênh lệch mới được trả lại khả dụng.

## 8. Quyết toán cao hơn số tiền giữ chỗ

Merchant có thể gửi số tiền clearing cao hơn số tiền cấp phép trong một số loại giao dịch, ví dụ tiền tip, giao dịch ngoại tệ hoặc điều chỉnh hợp lệ theo quy tắc mạng. Ngân hàng phải kiểm tra loại giao dịch và quy tắc sản phẩm để xác định phần vượt có được chấp nhận hay không.

Ví dụ giữ chỗ 6 triệu nhưng clearing gửi đến 6,2 triệu. Nếu quy tắc cho phép chấp nhận chênh lệch 200.000 đồng và tài khoản còn đủ hạn mức, ngân hàng ghi nhận số tiền thực tế 6,2 triệu, giải phóng giữ chỗ cũ và cập nhật dư nợ thấu chi tương ứng. Nếu phần vượt làm giao dịch vượt giới hạn hoặc không thuộc loại giao dịch được phép, phải đưa vào luồng ngoại lệ/tra soát theo quy tắc, không âm thầm chấp nhận hoặc bỏ qua.

Không giả định mọi clearing cao hơn authorization đều phải bị từ chối; cũng không mặc định ngân hàng luôn phải thanh toán bất kể hạn mức. Căn cứ là loại giao dịch, quy tắc tổ chức thẻ/đối tác, hợp đồng và chính sách rủi ro.

## 9. Giữ chỗ một phần và clearing nhiều đợt

Một giao dịch có thể được quyết toán một phần hoặc nhiều lần. Ví dụ đơn vị chấp nhận thẻ gửi nhiều bản ghi clearing cho một giao dịch đã cấp phép. Ngân hàng phải liên kết từng phần với cùng giao dịch gốc và không để tổng giữ chỗ còn lại cộng với các phần đã ghi sổ vượt số tiền hợp lệ.

Ví dụ giữ chỗ 10 triệu:

| Sự kiện | Đã ghi sổ | Giữ chỗ còn lại | Tổng đã sử dụng/đang giữ |
|---|---:|---:|---:|
| Sau cấp phép | 0 | 10 triệu | 10 triệu |
| Clearing đợt 1 | 4 triệu | 6 triệu | 10 triệu |
| Clearing đợt 2 | 3 triệu | 3 triệu | 10 triệu |
| Clearing đợt cuối | 3 triệu | 0 | 10 triệu |

Sau mỗi đợt, phần đã ghi sổ thay thế phần giữ chỗ tương ứng. Nếu tổng clearing thấp hơn 10 triệu và giao dịch kết thúc, phần còn lại được giải phóng. Nếu tổng clearing vượt số tiền được phép theo quy tắc, cần xử lý ngoại lệ.

## 10. Hủy giao dịch, reversal và giải phóng giữ chỗ

Hủy giao dịch và reversal có thể xảy ra trước hoặc sau khi khoản tiền đã được ghi sổ. Phải xác định đúng trạng thái:

| Tình huống | Cách xử lý |
|---|---|
| Yêu cầu bị từ chối trước khi giữ chỗ | Không tạo khoản giữ chỗ |
| Đã giữ chỗ, merchant hủy trước clearing | Nhận thông điệp hủy hợp lệ và giải phóng khoản giữ chỗ |
| Đã giữ chỗ, nhận reversal toàn phần | Giải phóng toàn bộ phần giữ chỗ còn lại; nếu đã ghi sổ thì xử lý bút toán đảo riêng |
| Reversal một phần | Giải phóng/ghi Có phần được xác nhận; phần còn lại tiếp tục theo dõi |
| Giao dịch đã clearing rồi mới hoàn tiền | Ghi nhận refund/credit riêng; không xóa giao dịch gốc |
| Merchant không gửi clearing | Theo dõi đến thời hạn giữ chỗ; giải phóng theo quy tắc hết hiệu lực |
| Có tranh chấp hoặc thông tin không khớp | Đưa vào tra soát, không tự giải phóng khi còn căn cứ giữ hoặc tự ghi Nợ lần nữa |

Việc giải phóng giữ chỗ phải dựa trên thông điệp hoặc sự kiện có thể truy vết. Không giải phóng chỉ vì khách hàng nói đã hủy ở merchant nếu ngân hàng chưa nhận được bằng chứng theo quy tắc áp dụng.

## 11. Thời hạn giữ chỗ và khoản treo quá hạn

Thời gian giữ chỗ tùy loại giao dịch, kênh và quy tắc mạng. ATM, POS, giao dịch trực tuyến, giao dịch ngoại tệ và giao dịch đặt cọc có thể có thời hạn khác nhau.

Mỗi khoản giữ chỗ cần có:

- Thời điểm tạo và múi giờ.
- Ngày hết hiệu lực dự kiến.
- Loại giao dịch và kênh.
- Mã cấp phép, mã tham chiếu mạng và merchant/đơn vị nhận.
- Số tiền, đồng tiền và phần phân bổ từ thấu chi.
- Trạng thái clearing/reversal/cancel.
- Quy tắc gia hạn nếu có.
- Người/đơn vị xử lý ngoại lệ khi quá hạn.

Khi hết thời hạn, ngân hàng phải kiểm tra xem đã nhận clearing, reversal hoặc yêu cầu tranh chấp hay chưa. Nếu không còn căn cứ giữ, giải phóng phần chưa quyết toán. Nếu có giao dịch chưa rõ, chuyển sang hàng đợi tra soát có thời hạn xử lý và người chịu trách nhiệm; không để khoản giữ chỗ treo vô thời hạn mà không có trạng thái.

## 12. Phân biệt giữ chỗ với phong tỏa tài khoản

Giữ chỗ giao dịch và phong tỏa tài khoản đều làm giảm số tiền khách hàng có thể sử dụng nhưng khác căn cứ và phạm vi.

| Nội dung | Giữ chỗ giao dịch | Phong tỏa/hạn chế tài khoản |
|---|---|---|
| Căn cứ | Một giao dịch cụ thể đã được cấp phép/được ngân hàng chấp nhận | Yêu cầu pháp lý, quyết định ngân hàng, rủi ro hoặc thỏa thuận |
| Phạm vi | Số tiền và mã giao dịch xác định | Có thể áp dụng một phần hoặc toàn bộ tài khoản |
| Thời hạn | Theo vòng đời giao dịch và quy tắc mạng/sản phẩm | Theo quyết định hoặc điều kiện gỡ phong tỏa |
| Giải phóng | Clearing, reversal, cancel hoặc hết hiệu lực hợp lệ | Có quyết định gỡ phong tỏa hoặc điều kiện chấm dứt |
| Tác động hạn mức thấu chi | Có thể dành trước một phần hạn mức cho giao dịch | Tùy chính sách, phong tỏa có thể ngăn sử dụng cả tiền gửi và thấu chi |

Không tự động giải phóng phong tỏa khi khoản giữ chỗ giao dịch hết hạn. Cũng không dùng khoản giữ chỗ giao dịch để thay thế quyết định phong tỏa có thẩm quyền.

## 13. Các loại giao dịch thường tạo giữ chỗ

| Loại giao dịch | Ví dụ | Điểm cần kiểm soát |
|---|---|---|
| Thanh toán thẻ POS | Mua hàng tại cửa hàng | Số tiền cấp phép, clearing, tip, reversal và mã giao dịch |
| Thanh toán trực tuyến | Mua hàng trên website/ứng dụng | Merchant, xác thực, giao dịch định kỳ và trạng thái clearing |
| Rút tiền ATM | Rút tiền mặt | ATM có nhả tiền hay không, reversal, phí ATM và số tiền thực nhận |
| Chuyển tiền | Lệnh chuyển tiền đang chờ xác nhận/clearing | Trạng thái lệnh, tài khoản thụ hưởng, mã tham chiếu và tránh gửi lại tạo lệnh mới |
| Đặt cọc/ủy quyền trước | Khách sạn, thuê xe, dịch vụ cần bảo đảm | Số tiền tạm giữ, thời gian lưu giữ và số tiền quyết toán cuối cùng |
| Thanh toán ngoại tệ | Giao dịch bằng đồng tiền khác đồng tiền tài khoản | Tỷ giá cấp phép, tỷ giá quyết toán, phần chênh lệch và giới hạn |
| Thu định kỳ | Merchant thu theo ủy quyền | Phạm vi ủy quyền, kỳ thu và khả năng thay đổi số tiền |

Không phải mọi lệnh chuyển tiền đều có giữ chỗ giống giao dịch thẻ. Nếu ngân hàng ghi Nợ ngay khi nhận lệnh, khoản tiền đã chuyển từ số dư ghi sổ sang trạng thái chờ/clearing theo sơ đồ nghiệp vụ. Khi đó không được vừa trừ ghi sổ vừa trừ thêm cùng số tiền như một khoản giữ chỗ độc lập.

## 14. Giao dịch chuyển tiền từ tài khoản có thấu chi

Với lệnh chuyển tiền, ngân hàng cần xác định thời điểm nào khoản tiền bị giữ, thời điểm nào ghi Nợ tài khoản, và khi nào nghĩa vụ chuyển tiền được xem là hoàn tất.

Một số mô hình:

- **Giữ chỗ trước, ghi Nợ khi quyết toán:** lệnh được chấp nhận và số tiền được dành riêng; khi chuyển tiền thành công, khoản giữ chỗ chuyển thành bút toán ghi Nợ.
- **Ghi Nợ ngay, chờ chuyển đi:** tài khoản bị ghi Nợ ngay; tiền được theo dõi ở tài khoản chuyển tiền/clearing. Không tạo thêm khoản giữ chỗ trùng.
- **Chờ xác nhận trước khi giữ:** lệnh được tiếp nhận nhưng chưa đủ điều kiện; chưa giảm khả dụng cho đến khi ngân hàng xác nhận chấp nhận.

Ví dụ tài khoản có số dư 1 triệu đồng, hạn mức thấu chi 4 triệu đồng. Khách hàng chuyển 4 triệu đồng. Nếu mô hình giữ chỗ trước, ngân hàng dành 1 triệu từ tiền gửi và 3 triệu từ thấu chi. Khả dụng còn 1 triệu. Khi lệnh chuyển thành công, giữ chỗ được thay bằng bút toán ghi Nợ 4 triệu; số dư tài khoản sau ghi sổ là âm 3 triệu và dư nợ thấu chi là 3 triệu.

Nếu lệnh chuyển thất bại trước khi ghi Nợ, ngân hàng giải phóng giữ chỗ. Nếu đã ghi Nợ nhưng chuyển đi thất bại, ngân hàng phải ghi Có hoàn lại theo trạng thái clearing và tham chiếu lệnh gốc; không chỉ xóa trạng thái giữ chỗ.

## 15. Phân biệt retry cùng giao dịch với hai giao dịch hợp lệ

Đây là kiểm soát quan trọng để tránh sử dụng hạn mức hai lần hoặc từ chối nhầm hai giao dịch thật.

| Trường hợp | Dấu hiệu nghiệp vụ | Xử lý |
|---|---|---|
| Retry cùng yêu cầu giữ chỗ | Cùng mã yêu cầu/khóa chống gửi trùng, cùng tài khoản, số tiền và nội dung | Trả kết quả giữ chỗ gốc; không giảm khả dụng lần hai |
| Retry cùng lệnh chuyển tiền | Cùng mã lệnh và cùng nội dung sau timeout | Tra cứu trạng thái lệnh gốc; không tạo lệnh chuyển hoặc khoản giữ chỗ thứ hai |
| Hai giao dịch độc lập | Hai mã giao dịch/lệnh khác nhau, mỗi giao dịch có chỉ thị riêng | Xét riêng từng giao dịch và dành hạn mức riêng nếu được chấp nhận |
| Cùng số tiền, cùng tài khoản, khác mã giao dịch | Có thể là hai giao dịch hợp lệ | Không kết luận trùng chỉ từ số tiền và tài khoản |
| Cùng mã nhưng khác số tiền hoặc người thụ hưởng | Nội dung gửi lại không khớp chỉ thị gốc | Báo xung đột; không sửa nội dung lệnh cũ |
| Giao dịch đã ghi Nợ nhưng phản hồi timeout | Kết quả chưa rõ với kênh yêu cầu | Tra cứu mã giao dịch, bút toán và trạng thái clearing; không tạo giao dịch mới |

Ví dụ hạn mức thấu chi còn khả dụng 5 triệu đồng. Khách hàng tạo lệnh PAY-101 chuyển 3 triệu đồng. Ứng dụng timeout và gửi lại PAY-101. Ngân hàng chỉ giữ chỗ 3 triệu một lần, phần thấu chi còn khả dụng là 2 triệu. Sau đó khách hàng chủ động tạo PAY-102 chuyển thêm 1 triệu đồng. Đây là lệnh độc lập; nếu đủ điều kiện, ngân hàng giữ chỗ thêm 1 triệu và phần thấu chi còn khả dụng còn 1 triệu.

Không dùng tài khoản nguồn, số tiền và thời điểm làm khóa chống trùng duy nhất. Hai lệnh hợp lệ có thể cùng số tiền, cùng tài khoản và được tạo gần nhau. Ngược lại, cùng một mã yêu cầu được gửi lại nhiều lần chỉ tạo một lần giữ chỗ và một lần ghi Nợ.

## 16. Giao dịch ATM không nhả tiền và giải phóng giữ chỗ

Một trường hợp phổ biến là ATM báo giao dịch thành công hoặc tài khoản đã giảm khả dụng nhưng máy không nhả tiền. Ngân hàng phải xác minh trạng thái thực tế trước khi giữ hoặc giải phóng.

Hồ sơ tra soát cần có:

- Mã giao dịch và mã cấp phép.
- ATM, đơn vị vận hành và thời điểm.
- Số tiền yêu cầu và số tiền ATM ghi nhận đã xuất.
- Nhật ký thiết bị, trạng thái tiền trong khay và sự kiện lỗi.
- Clearing/reversal đã nhận hay chưa.
- Số tiền đã ghi Nợ, số tiền đang giữ và số tiền cần hoàn.

Nếu giao dịch chưa clearing và có reversal hợp lệ, giải phóng khoản giữ chỗ. Nếu đã ghi Nợ, cần ghi Có hoàn/đảo theo chứng từ. Không vừa giải phóng giữ chỗ vừa ghi Có thêm một lần cho cùng số tiền.

## 17. Giao dịch ngoại tệ và thay đổi giá trị giữ chỗ

Giao dịch bằng ngoại tệ có thể được giữ chỗ theo tỷ giá tại thời điểm cấp phép nhưng quyết toán theo tỷ giá tại thời điểm clearing. Giá trị quy đổi sang đồng tiền tài khoản có thể thay đổi.

Ví dụ khách hàng có tài khoản VND và thực hiện giao dịch 100 USD. Ngân hàng giữ chỗ theo tỷ giá cấp phép 25.000 VND/USD, tương đương 2.500.000 đồng. Khi clearing, tỷ giá áp dụng là 25.200 VND/USD, số tiền quy đổi là 2.520.000 đồng, chưa tính phí nếu có.

Ngân hàng phải:

- Lưu số tiền và đồng tiền giao dịch gốc.
- Lưu tỷ giá, nguồn tỷ giá và thời điểm cấp phép.
- Lưu số tiền/đồng tiền clearing và tỷ giá áp dụng.
- Tính chênh lệch và phí theo hợp đồng.
- Thay thế khoản giữ chỗ bằng số tiền thực tế hạch toán.
- Kiểm tra phần vượt có được phép sử dụng thấu chi theo hợp đồng hay không.

Không giải phóng toàn bộ khoản giữ chỗ rồi ghi Nợ clearing mà không kiểm tra tổng khả dụng, vì có thể làm giao dịch vượt hạn mức. Cũng không giữ nguyên khoản cũ sau khi đã ghi Nợ số tiền quyết toán.

## 18. Phí, lãi thấu chi và khoản giữ chỗ

Khoản giữ chỗ làm giảm phần thấu chi còn dùng nhưng chưa nhất thiết làm phát sinh lãi thấu chi. Lãi thường được tính trên dư nợ thấu chi thực tế theo phương pháp và ngày giá trị quy định trong hợp đồng. Tuy nhiên, một số sản phẩm có thể tính phí cam kết hoặc phí khác trên hạn mức, kể cả phần chưa sử dụng.

Phải phân biệt:

- Lãi trên dư nợ thấu chi đã phát sinh.
- Phí cấp/duy trì hạn mức.
- Phí giao dịch thanh toán hoặc chuyển tiền.
- Phí cam kết hoặc phí hạn mức chưa sử dụng nếu hợp đồng quy định.
- Khoản giữ chỗ đang chiếm khả dụng nhưng chưa phải dư nợ đã hạch toán.

Nếu giao dịch clearing làm tài khoản âm, lãi thấu chi được tính theo số dư nợ và ngày giá trị thực tế. Không tính lãi trên toàn bộ hạn mức được cấp hoặc trên khoản giữ chỗ chưa chuyển thành dư nợ, trừ khi hợp đồng và quy định áp dụng có quy định khác.

## 19. Bút toán và thay đổi số dư

Các bút toán dưới đây mang tính minh họa. Sơ đồ tài khoản thực tế phụ thuộc cách ngân hàng quản lý tiền gửi, khoản vay thấu chi và thanh toán.

### 19.1. Chỉ giữ chỗ, chưa hạch toán giao dịch

Khi giữ chỗ 6 triệu đồng:

- Số dư ghi sổ không đổi.
- Dư nợ thấu chi đã ghi nhận không đổi.
- Ghi nhận khoản giữ chỗ trên sổ phụ/tiểu khoản memo hoặc hệ thống theo dõi cam kết.
- Số dư khả dụng giảm 6 triệu.
- Phần giữ chỗ phân bổ từ thấu chi được trừ khỏi thấu chi còn khả dụng.

Không ghi Nợ khoản vay thấu chi chỉ vì tạo giữ chỗ, trừ khi sản phẩm quy định khoản cấp tín dụng đã phát sinh tại thời điểm đó.

### 19.2. Giao dịch được quyết toán và tài khoản chuyển âm

Giả sử tài khoản có 2 triệu đồng tiền gửi, hạn mức thấu chi 8 triệu và giao dịch 6 triệu được hạch toán:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng (phần sử dụng số dư có) | 2.000.000 | |
| Cho vay thấu chi/Phải thu thấu chi | 4.000.000 | |
| Phải trả thanh toán/clearing | | 6.000.000 |

Sau hạch toán, số dư tiền gửi về 0 theo ví dụ, dư nợ thấu chi là 4 triệu. Khoản giữ chỗ 6 triệu được tất toán để không tiếp tục trừ khả dụng.

### 19.3. Giải phóng khoản giữ chỗ

Khi giao dịch bị hủy hợp lệ trước khi hạch toán, thường không có bút toán tiền gửi hoặc dư nợ. Ngân hàng cập nhật trạng thái giữ chỗ đã giải phóng, phục hồi khả dụng theo phần nguồn đã bị giữ và lưu mã hủy/reversal.

### 19.4. Thu nợ thấu chi

Khách hàng nộp 3 triệu đồng vào tài khoản đang có dư nợ thấu chi 4 triệu:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền mặt/tiền thanh toán nhận về | 3.000.000 | |
| Cho vay thấu chi/Phải thu thấu chi | | 3.000.000 |

Dư nợ thấu chi còn 1 triệu. Phần hạn mức đã sử dụng được khôi phục tương ứng sau khi tiền được nhận và hạch toán theo quy tắc.

### 19.5. Lãi thấu chi

Khi phát sinh lãi phải thu theo ngày:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Lãi phải thu thấu chi | Số lãi | |
| Thu nhập lãi cho vay | | Số lãi |

Khi thu lãi, ghi giảm lãi phải thu theo sơ đồ kế toán. Nếu hợp đồng cho phép thu lãi bằng cách ghi Nợ tài khoản và việc đó làm phát sinh thêm thấu chi, phải kiểm tra hạn mức, quyền thu và quy tắc hạch toán riêng.

Lãi thấu chi theo dư nợ thực tế có thể được minh họa bằng công thức:

\[
\text{Lãi kỳ}
= \sum_{d=1}^{n}
\left(\text{Dư nợ thấu chi ngày }d
\times \frac{\text{Lãi suất năm}}{\text{Cơ sở ngày}}\right)
\]

Ví dụ dư nợ thấu chi 4 triệu đồng duy trì 10 ngày, lãi suất 12%/năm và cơ sở 365 ngày thì lãi minh họa là khoảng 13.151 đồng. Nếu dư nợ thay đổi trong kỳ, phải tính theo từng mức dư nợ và số ngày tương ứng. Khoản giữ chỗ chưa clearing không được đưa vào dư nợ tính lãi như thể đã giải ngân, trừ khi điều khoản sản phẩm quy định thời điểm phát sinh nghĩa vụ khác.

### 19.6. Quyền sử dụng và phê duyệt ngoại lệ

Giao dịch trong hạn mức thấu chi đã được phê duyệt có thể được xử lý tự động nếu khách hàng, tài khoản, mục đích, thời hạn và kênh giao dịch đáp ứng hợp đồng. Điều đó không có nghĩa mọi giao dịch vượt hạn mức đều được phép.

- Khách hàng/người được ủy quyền chỉ được sử dụng thấu chi trên tài khoản và trong phạm vi quyền đã đăng ký.
- Giao dịch trong hạn mức phải đáp ứng hạn mức từng lần/ngày, loại giao dịch, đồng tiền và điều kiện sử dụng đã phê duyệt.
- Vượt hạn mức, kéo dài thời hạn, tăng hạn mức, thay đổi mục đích hoặc mở lại quyền đã bị tạm dừng phải được cấp có thẩm quyền phê duyệt theo chính sách tín dụng.
- Nếu ngân hàng cho phép khoản vượt tạm thời, phải có căn cứ, người duyệt, số tiền tối đa, thời hạn, giá/chi phí và cách thu hồi rõ ràng; không tự động coi khoản vượt là hạn mức thường xuyên.
- Nhân viên vận hành không được tự sửa số dư khả dụng hoặc xóa giữ chỗ để làm giao dịch vượt giới hạn. Giải phóng thủ công phải có bằng chứng giao dịch và phê duyệt theo cơ chế kiểm soát của ngân hàng.
- Khi hạn mức bị giảm/tạm dừng, giao dịch đã cấp phép trước thời điểm hiệu lực được xử lý theo hợp đồng và quy tắc của kênh; giao dịch mới phải tuân theo giới hạn mới.

## 20. Thu hồi hạn mức và thay đổi điều kiện thấu chi

Ngân hàng có thể giảm, tạm dừng hoặc chấm dứt quyền sử dụng thấu chi theo hợp đồng, chính sách và quy định áp dụng. Phải phân biệt phần hạn mức chưa sử dụng với dư nợ đã phát sinh.

| Sự kiện | Tác động |
|---|---|
| Hạn mức hết hạn | Không cho phát sinh giao dịch mới vượt số dư tiền gửi; dư nợ hiện hữu vẫn phải được thu theo hợp đồng |
| Hạn mức bị giảm | Tính lại khả dụng; nếu dư nợ vượt hạn mức mới, ghi nhận trạng thái vượt giới hạn và xử lý theo thỏa thuận |
| Tạm dừng sử dụng | Từ chối giao dịch mới dùng thấu chi; xử lý các khoản giữ chỗ và giao dịch đã cấp phép theo trạng thái |
| Khách hàng yêu cầu đóng thấu chi | Kiểm tra dư nợ, lãi/phí, khoản giữ chỗ và giao dịch đang chờ trước khi đóng |
| Ngân hàng chấm dứt hạn mức | Thông báo, xác định ngày hiệu lực và phương án thu hồi dư nợ theo hợp đồng |

Không tự giải phóng khoản giữ chỗ khi hạn mức bị giảm hoặc đóng nếu giao dịch đã được cấp phép và vẫn có khả năng clearing. Cũng không tiếp tục cho phép giao dịch mới dùng phần thấu chi đã bị thu hồi.

## 21. Tải cao và nhiều giao dịch cùng sử dụng thấu chi

Khi nhiều yêu cầu thanh toán cùng lúc, ngân hàng phải dành hạn mức trên cùng trạng thái mới nhất. Nếu mỗi giao dịch đều kiểm tra phần khả dụng cũ rồi cùng chấp nhận, tổng giữ chỗ có thể vượt hạn mức.

Các yêu cầu nghiệp vụ:

- Đo p95/p99 từ khi nhận yêu cầu cấp phép đến khi trả kết quả.
- Kiểm tra số dư ghi sổ, dư nợ thấu chi, giữ chỗ và hạn mức hiệu lực tại cùng thời điểm quyết định.
- Cập nhật giữ chỗ theo cách không cho hai yêu cầu độc lập cùng tiêu thụ một phần hạn mức.
- Retry cùng mã yêu cầu chỉ trả trạng thái gốc, không giảm khả dụng lần hai.
- Hai giao dịch độc lập phải tạo hai khoản giữ chỗ riêng nếu cả hai được chấp nhận.
- Clearing phải thay thế giữ chỗ tương ứng, không cộng thêm một lần vào mức sử dụng.
- Reversal/hủy phải giải phóng đúng phần còn giữ, không giải phóng khoản đã hạch toán.
- Khi giao dịch chưa rõ kết quả, giữ mã tham chiếu và trạng thái chờ tra soát; không tự tạo lệnh mới.
- Theo dõi tỷ lệ giữ chỗ quá hạn, clearing đến muộn, reversal thiếu và chênh lệch giữa giữ chỗ với số tiền quyết toán.

Độ trễ thấp không được đánh đổi bằng việc chấp nhận vượt hạn mức. Nếu chưa xác định được trạng thái của một giao dịch trước, giao dịch tiếp theo phải được xét trên số dư và phần hạn mức đã bị giữ theo quy tắc, không bỏ qua chỉ vì giao dịch đầu chưa hạch toán.

## 22. Đối soát khoản giữ chỗ cuối ngày

Đối soát phải nối khoản giữ chỗ với giao dịch gốc, clearing, reversal, bút toán tiền gửi và dư nợ thấu chi.

Các nội dung cần đối chiếu:

1. Mã tài khoản và hạn mức thấu chi có hiệu lực.
2. Số dư ghi sổ đầu/cuối ngày.
3. Dư nợ thấu chi đầu/cuối ngày.
4. Tổng khoản giữ chỗ đầu/cuối ngày theo từng giao dịch.
5. Phần giữ chỗ phân bổ từ tiền gửi và phần từ thấu chi.
6. Giao dịch cấp phép mới, retry và các yêu cầu bị từ chối.
7. Clearing toàn phần/một phần và số tiền quyết toán.
8. Reversal, cancel, refund và khoản hết hiệu lực.
9. Phí, lãi và các khoản phong tỏa khác.
10. Giao dịch chưa rõ kết quả, người phụ trách và hạn xử lý.

Một khoản giữ chỗ chỉ được đóng khi có trạng thái cuối cùng: đã chuyển thành ghi sổ, đã hủy/reversal, đã hết hiệu lực theo quy tắc hoặc được xử lý theo kết luận tra soát. Nếu clearing đã được ghi sổ nhưng khoản giữ chỗ vẫn còn, khả dụng sẽ bị trừ hai lần; nếu giữ chỗ được giải phóng trước khi clearing nhưng giao dịch vẫn có nghĩa vụ thanh toán, khách hàng có thể chi vượt hạn mức.

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| OD-01 | Tài khoản có số dư dương và hạn mức thấu chi chưa dùng | Số dư khả dụng bằng số dư ghi sổ cộng hạn mức có hiệu lực, trừ các khoản giữ chỗ/hạn chế chưa phản ánh ở nơi khác. |
| OD-02 | Tài khoản có dư nợ thấu chi và một khoản giữ chỗ | Khả dụng phản ánh số dư âm, hạn mức còn lại và khoản giữ chỗ; không trừ dư nợ hoặc giữ chỗ hai lần. |
| OD-03 | Giao dịch được giữ chỗ nhưng chưa clearing | Số dư ghi sổ và dư nợ thấu chi đã hạch toán không đổi; số dư khả dụng và thấu chi còn dùng giảm đúng số tiền phân bổ. |
| OD-04 | Giữ chỗ vượt số dư tiền gửi | Phần vượt được phân bổ vào thấu chi còn khả dụng; không vượt hạn mức có hiệu lực. |
| OD-05 | Tài khoản có số dư 2 triệu, hạn mức 8 triệu, giữ chỗ 6 triệu | Phần 2 triệu dùng tiền gửi và 4 triệu dành thấu chi; thấu chi còn khả dụng 4 triệu. |
| OD-06 | Có khoản giữ chỗ trước và khách hàng tạo giao dịch mới | Giao dịch mới được xét trên khả dụng sau khi trừ toàn bộ giữ chỗ trước. |
| OD-07 | Hai giao dịch độc lập cùng đến khi khả dụng chỉ đủ cho một giao dịch | Chỉ chấp nhận theo thứ tự/ưu tiên được quy định; tổng giữ chỗ không vượt khả dụng. |
| OD-08 | Cùng mã yêu cầu giữ chỗ được gửi lại do timeout | Trả kết quả gốc; không tạo khoản giữ chỗ thứ hai hoặc giảm thấu chi còn dùng lần hai. |
| OD-09 | Hai giao dịch độc lập cùng số tiền và cùng tài khoản | Xét riêng theo mã giao dịch/chỉ thị riêng; không chặn chỉ vì số tiền giống nhau. |
| OD-10 | Clearing thấp hơn khoản giữ chỗ | Ghi sổ số tiền clearing hợp lệ, tất toán giữ chỗ gốc và giải phóng phần chênh lệch. |
| OD-11 | Clearing bằng khoản giữ chỗ | Chuyển toàn bộ giữ chỗ thành giao dịch đã ghi sổ; không để khoản giữ chỗ tồn tại thêm. |
| OD-12 | Clearing cao hơn khoản giữ chỗ | Áp dụng quy tắc mạng/sản phẩm và kiểm tra khả dụng cho phần vượt; ghi nhận ngoại lệ nếu vượt điều kiện. |
| OD-13 | Clearing nhiều đợt cho một giao dịch | Mỗi phần clearing thay thế một phần giữ chỗ; tổng sử dụng không bị cộng trùng. |
| OD-14 | Merchant hủy trước clearing | Nhận bằng chứng hủy hợp lệ, giải phóng phần giữ chỗ và khôi phục khả dụng đúng một lần. |
| OD-15 | Reversal toàn phần sau cấp phép | Giải phóng toàn bộ phần giữ chỗ chưa hạch toán; nếu đã ghi sổ thì tạo bút toán đảo riêng. |
| OD-16 | Reversal một phần | Chỉ giải phóng/ghi Có phần được xác nhận; giữ phần còn lại theo trạng thái. |
| OD-17 | Giao dịch đã clearing rồi mới hoàn tiền | Ghi nhận refund riêng có tham chiếu giao dịch gốc; không xóa bút toán gốc hoặc giải phóng giữ chỗ lần nữa. |
| OD-18 | Khoản giữ chỗ hết thời hạn nhưng không có clearing | Kiểm tra trạng thái, giải phóng theo quy tắc và lưu bằng chứng; chuyển tra soát nếu còn tranh chấp. |
| OD-19 | Khoản giữ chỗ quá hạn có clearing đến muộn | Xử lý theo quy tắc sản phẩm và trạng thái cuối; không vừa ghi Nợ vừa giữ chỗ cùng số tiền. |
| OD-20 | Giao dịch ATM bị trừ khả dụng nhưng máy không nhả tiền | Tra soát mã giao dịch, nhật ký ATM và reversal; không hoàn tiền hai lần. |
| OD-21 | Giao dịch ngoại tệ có tỷ giá clearing khác tỷ giá cấp phép | Lưu hai tỷ giá, thay thế giữ chỗ bằng số tiền quy đổi thực tế và kiểm tra phần vượt hạn mức. |
| OD-22 | Hạn mức thấu chi hết hạn khi còn khoản giữ chỗ | Không cho giao dịch mới sử dụng thấu chi; xử lý giao dịch đã cấp phép theo hợp đồng và quy tắc mạng. |
| OD-23 | Ngân hàng giảm hạn mức thấp hơn dư nợ thấu chi hiện tại | Ghi nhận trạng thái vượt hạn mức mới, ngăn sử dụng thêm và xử lý thu hồi theo hợp đồng; không xóa dư nợ. |
| OD-24 | Khách hàng nộp tiền vào tài khoản đang âm | Thu giảm dư nợ thấu chi trước/sau theo thứ tự hợp đồng; khả dụng tăng đúng số tiền được ghi nhận. |
| OD-25 | Phát sinh lãi thấu chi trong khi chỉ có khoản giữ chỗ chưa clearing | Không tính lãi trên khoản giữ chỗ như dư nợ đã sử dụng nếu hợp đồng không quy định; tính trên dư nợ thực tế và ngày giá trị. |
| OD-26 | Một lệnh chuyển tiền đã ghi Nợ nhưng phản hồi timeout | Tra cứu mã lệnh và trạng thái clearing; không tạo lệnh chuyển mới hoặc giữ chỗ lần hai. |
| OD-27 | Hai lệnh chuyển tiền độc lập từ cùng tài khoản | Ghi nhận riêng nếu có hai chỉ thị hợp lệ; cả hai cùng làm giảm khả dụng/dư nợ theo số tiền thực tế. |
| OD-28 | Giao dịch được giữ chỗ rồi chuyển sang ghi sổ | Tất toán khoản giữ chỗ tương ứng khi ghi sổ; không cộng cả giữ chỗ và dư nợ đã hạch toán. |
| OD-29 | Đối soát phát hiện giữ chỗ còn tồn tại sau clearing | Tạo ngoại lệ theo mã giao dịch và số tiền; xử lý giải phóng phần giữ trùng sau xác minh. |
| OD-30 | Nhiều yêu cầu đồng thời khi tải cao | Đo p95/p99; không để tổng giữ chỗ vượt hạn mức; retry không tạo sử dụng lần hai và hai giao dịch độc lập được xử lý riêng. |

Giữ tiền cho giao dịch làm giảm phần thấu chi còn dùng đạt yêu cầu khi số dư khả dụng phản ánh đúng tiền gửi, dư nợ thấu chi, khoản giữ chỗ và hạn chế; phần giữ chỗ được phân bổ đúng nguồn, chuyển thành dư nợ đúng một lần khi clearing, được giải phóng đúng căn cứ khi hủy/hết hiệu lực, và mọi retry hoặc giao dịch độc lập đều được nhận diện chính xác để không sử dụng vượt hạn mức hoặc thu/ghi Nợ trùng.
