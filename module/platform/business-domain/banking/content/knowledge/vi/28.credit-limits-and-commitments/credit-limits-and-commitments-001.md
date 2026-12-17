# Hạn mức được phê duyệt, hạn mức đã dùng và phần còn lại

Hạn mức tín dụng là giới hạn ngân hàng chấp thuận cho khách hàng hoặc nhóm khách hàng sử dụng trong một phạm vi, thời hạn và điều kiện nhất định. Hạn mức được phê duyệt không đồng nghĩa toàn bộ số tiền đã sẵn sàng giải ngân. Một phần hạn mức có thể đã được giải ngân, dành chỗ cho lệnh đang chờ, cam kết ngoại bảng, bảo lãnh/thư tín dụng đã phát hành hoặc bị hạn chế bởi tiểu hạn mức và điều kiện giải ngân.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Hạn mức và cam kết**. Nội dung tập trung vào cách xác định hạn mức được duyệt, phần đã sử dụng và phần còn khả dụng; cách các khoản vay, thấu chi, thẻ tín dụng, bảo lãnh, thư tín dụng và cam kết chưa giải ngân chiếm dụng hạn mức; cơ chế quay vòng/không quay vòng; trả nợ, hủy cam kết và giải phóng hạn mức; quy đổi ngoại tệ; quyền phê duyệt; tác động đến dư nợ, số dư và bút toán; cùng đối soát khi tải cao. Hệ số chuyển đổi tín dụng dùng cho tính toán rủi ro/quy định không mặc nhiên là tỷ lệ dùng để trừ hạn mức nội bộ.

## 1. Phân biệt hạn mức, dư nợ, cam kết và phần khả dụng

Các đại lượng này liên quan nhưng có ý nghĩa khác nhau:

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Hạn mức được phê duyệt | Mức tối đa ngân hàng chấp thuận cho một phạm vi khách hàng/sản phẩm trong thời hạn | Hạn mức tín dụng 10 tỷ VND |
| Hạn mức có hiệu lực | Phần hạn mức đã hoàn tất điều kiện để khách hàng được sử dụng | Hạn mức 10 tỷ được duyệt nhưng mới 8 tỷ đủ điều kiện kích hoạt |
| Đã giải ngân/dư nợ đã sử dụng | Số gốc khoản vay còn tồn tại đã ghi nhận | Đã giải ngân 3 tỷ, đã thu gốc 500 triệu, dư nợ còn 2,5 tỷ |
| Cam kết đã phát hành | Nghĩa vụ ngân hàng đã phát hành cho bên thụ hưởng hoặc đối tác | Bảo lãnh 1 tỷ, thư tín dụng 2 tỷ |
| Đã đặt chỗ/đã giữ hạn mức | Phần dành cho giao dịch được duyệt hoặc đang chờ hoàn tất, chưa trở thành dư nợ ghi sổ | Lệnh giải ngân đã duyệt 700 triệu nhưng chưa chuyển tiền |
| Hạn mức đã sử dụng | Phần hạn mức bị chiếm dụng theo quy tắc của sản phẩm và chính sách | Dư nợ + cam kết + khoản đặt chỗ cần giữ |
| Hạn mức còn lại | Phần hạn mức chưa bị chiếm dụng trong phạm vi đang xét | Hạn mức 10 tỷ, đã dùng 6,5 tỷ, còn 3,5 tỷ |
| Hạn mức khả dụng | Phần có thể sử dụng ngay sau khi xét các điều kiện, tiểu hạn mức và hạn chế | Còn 3,5 tỷ theo tổng hạn mức nhưng chỉ 1 tỷ theo tiểu hạn mức sản phẩm |

**Dư nợ** là nghĩa vụ vay đã phát sinh và còn phải trả. **Cam kết** là nghĩa vụ hoặc khả năng cấp tín dụng đã được ngân hàng chấp thuận/phát hành nhưng có thể chưa tạo ra dư nợ trên bảng cân đối. **Đặt chỗ** là phần được giữ để tránh sử dụng trùng trong khi giao dịch đang hoàn tất. **Khả dụng** là số tiền thực tế khách hàng có thể yêu cầu sử dụng tiếp sau khi áp dụng tất cả giới hạn liên quan.

Không lấy hạn mức được duyệt trừ riêng dư nợ để kết luận phần còn lại nếu sản phẩm còn có bảo lãnh, thư tín dụng, thấu chi, giao dịch thẻ hoặc cam kết chưa giải ngân chiếm dụng cùng hạn mức.

## 2. Phạm vi của một hạn mức

Một hạn mức phải có phạm vi xác định. Cùng một khách hàng có thể có nhiều hạn mức theo sản phẩm; nhiều khách hàng liên quan có thể cùng chịu một giới hạn nhóm.

| Phạm vi | Ví dụ | Điều cần kiểm soát |
|---|---|---|
| Khách hàng | Hạn mức tổng của Công ty ABC | Tổng nghĩa vụ thuộc CIF/pháp nhân |
| Nhóm khách hàng liên quan | Công ty mẹ và các công ty con | Phơi nhiễm cộng gộp theo nhóm và quy tắc liên quan |
| Sản phẩm | Cho vay ngắn hạn, thấu chi, thẻ tín dụng | Tiểu hạn mức và mục đích sử dụng |
| Loại cam kết | Bảo lãnh, thư tín dụng, hạn mức chưa giải ngân | Giá trị cam kết được tính vào mức sử dụng |
| Đồng tiền | Hạn mức VND hoặc hạn mức quy đổi đa tiền tệ | Tỷ giá, thời điểm quy đổi và biên an toàn |
| Thời hạn | Hạn mức đến ngày đáo hạn/đánh giá lại | Không sử dụng sau ngày hết hiệu lực |
| Mục đích | Vốn lưu động, mua máy móc, tài trợ thương mại | Chỉ giải ngân đúng mục đích đã duyệt |
| Đơn vị/chi nhánh | Hạn mức được phân bổ cho chi nhánh | Không vượt phần phân bổ và giới hạn toàn ngân hàng |
| Tài sản bảo đảm | Hạn mức có bảo đảm hoặc không bảo đảm | Giá trị hỗ trợ, LTV và điều kiện duy trì |

Một khoản vay có thể đồng thời chịu hạn mức khách hàng, hạn mức nhóm, hạn mức sản phẩm, hạn mức ngoại tệ và hạn mức ngành. Giao dịch chỉ được thực hiện khi tất cả giới hạn áp dụng đều còn đủ và các điều kiện khác đã hoàn thành.

### Hạn mức tổng và tiểu hạn mức

Ví dụ ngân hàng phê duyệt hạn mức tổng 10 tỷ VND cho Công ty ABC, trong đó:

- Cho vay từng lần: tối đa 6 tỷ.
- Thấu chi: tối đa 2 tỷ.
- Bảo lãnh: tối đa 3 tỷ.
- Thư tín dụng: tối đa 2 tỷ.

Các tiểu hạn mức có tổng số học là 13 tỷ, lớn hơn hạn mức tổng 10 tỷ. Điều này có thể được thiết kế như các giới hạn con độc lập nhưng cùng bị chặn bởi hạn mức tổng; không có nghĩa khách hàng được sử dụng đồng thời 13 tỷ. Nếu sản phẩm không cho phép vượt tổng, tổng mức sử dụng quy đổi phải luôn nằm trong 10 tỷ.

Khi một giao dịch được đề nghị, ngân hàng kiểm tra cả:

1. Phần còn lại của hạn mức tổng.
2. Phần còn lại của tiểu hạn mức sản phẩm.
3. Phần còn lại của hạn mức khách hàng/nhóm và các giới hạn liên quan.

Mức tối đa có thể chấp thuận cho một yêu cầu bị giới hạn bởi phần còn lại nhỏ nhất trong các giới hạn áp dụng. Ví dụ hạn mức tổng còn 3,5 tỷ, tiểu hạn mức vay còn 2,3 tỷ và giới hạn nhóm còn 1 tỷ thì khoản vay mới không thể vượt 1 tỷ, dù hai giới hạn đầu còn cao hơn.

## 3. Công thức hạn mức đã dùng và phần còn lại

Với hạn mức quay vòng chỉ áp dụng cho dư nợ vay, công thức đơn giản là:

\[
\text{Hạn mức còn lại}
= \text{Hạn mức có hiệu lực}
- \text{Dư nợ gốc đã sử dụng}
\]

Với hạn mức không quay vòng, phần đã giải ngân được tính lũy kế và không tự giảm khi khách hàng trả gốc:

\[
\begin{aligned}
\text{Phần chưa giải ngân còn lại} ={}&
\text{Hạn mức được cấp}\\
&-\text{Tổng số tiền đã giải ngân lũy kế}\\
&-\text{Khoản giải ngân đang đặt chỗ}\\
&-\text{Phần cam kết chưa sử dụng đã hủy/hết hiệu lực}
\end{aligned}
\]

Trong công thức này, phần cam kết đã hủy/hết hiệu lực được trừ khỏi quyền sử dụng còn lại theo quyết định. Khoản trả gốc làm giảm dư nợ phải thu nhưng không cộng trở lại phần chưa giải ngân của hạn mức không quay vòng.

Nếu hạn mức còn bao gồm các cam kết và khoản đặt chỗ:

\[
\begin{aligned}
\text{Mức sử dụng nội bộ} ={}&
\text{Dư nợ gốc}\\
&+\text{Cam kết đã phát hành được tính vào hạn mức}\\
&+\text{Khoản giải ngân/chi tiêu đã đặt chỗ}\\
&+\text{Nghĩa vụ khác được chính sách tính vào hạn mức}
\end{aligned}
\]

\[
\text{Hạn mức còn lại}
= \text{Hạn mức có hiệu lực}
- \text{Mức sử dụng nội bộ}
\]

Đây là mô hình minh họa. Một sản phẩm có thể tính hạn mức theo số tiền gốc, dư nợ bao gồm lãi/phí, giá trị danh nghĩa cam kết hoặc giá trị khác theo hợp đồng. Hồ sơ phải ghi rõ thành phần nào chiếm dụng hạn mức và thời điểm giải phóng.

Các thành phần trong phép cộng phải loại trừ phần đã được tính ở nhóm khác. Ví dụ khoản giải ngân đã đặt chỗ nằm trong cam kết cho vay chưa giải ngân thì phải chuyển trạng thái từ cam kết sang đặt chỗ, không cộng cả hai. Khi giải ngân hoàn tất, chuyển tiếp từ đặt chỗ/cam kết sang dư nợ.

### Phân biệt số dư gốc và tổng nghĩa vụ phải trả

Với khoản vay, dư nợ gốc là cơ sở phổ biến để theo dõi phần hạn mức đã giải ngân. Lãi dự thu, lãi quá hạn, phí và phạt có thể được quản lý ở các trường riêng; một số chính sách có thể tính chúng vào giới hạn rủi ro hoặc mức sử dụng. Không tự cộng hoặc bỏ qua các khoản này nếu định nghĩa hạn mức của sản phẩm đã quy định khác.

## 4. Ví dụ tổng hạn mức có nhiều loại sử dụng

Ngân hàng phê duyệt cho Công ty ABC hạn mức tổng 10.000.000.000 VND. Tại thời điểm kiểm tra:

| Khoản sử dụng | Giá trị đang chiếm dụng |
|---|---:|
| Dư nợ vay ngắn hạn đã giải ngân | 3.000.000.000 VND |
| Lệnh giải ngân đã duyệt, đang đặt chỗ | 700.000.000 VND |
| Bảo lãnh đã phát hành còn hiệu lực | 1.500.000.000 VND |
| Thư tín dụng đã phát hành chưa được thanh toán | 1.000.000.000 VND |
| Thấu chi đã sử dụng | 300.000.000 VND |
| **Tổng mức sử dụng minh họa** | **6.500.000.000 VND** |

Hạn mức còn lại:

\[
10.000.000.000 - 6.500.000.000
= 3.500.000.000\text{ VND}
\]

Mặc dù hạn mức tổng còn 3,5 tỷ, khách hàng không thể tự chọn bất kỳ sản phẩm nào để dùng hết 3,5 tỷ. Theo bảng tiểu hạn mức bên dưới, phần còn lại riêng của vay ngắn hạn là 2,3 tỷ, thấu chi là 1,7 tỷ, bảo lãnh là 1,5 tỷ và thư tín dụng là 1 tỷ; mỗi yêu cầu còn phải qua giới hạn tổng và giới hạn nhóm.

### Bảng sử dụng theo từng tiểu hạn mức

| Sản phẩm | Tiểu hạn mức | Đã dùng/đặt chỗ | Còn lại |
|---|---:|---:|---:|
| Vay ngắn hạn | 6.000.000.000 | 3.700.000.000 | 2.300.000.000 |
| Thấu chi | 2.000.000.000 | 300.000.000 | 1.700.000.000 |
| Bảo lãnh | 3.000.000.000 | 1.500.000.000 | 1.500.000.000 |
| Thư tín dụng | 2.000.000.000 | 1.000.000.000 | 1.000.000.000 |

Tổng các tiểu hạn mức vẫn phải chịu giới hạn tổng 10 tỷ. Bảng trên thể hiện giới hạn riêng của từng sản phẩm, không thay thế phép kiểm tra tổng mức sử dụng.

## 5. Hạn mức quay vòng và không quay vòng

Quy tắc trả nợ có làm khôi phục phần hạn mức hay không phụ thuộc cấu trúc sản phẩm và hợp đồng.

| Loại | Cách hoạt động | Khi thu nợ gốc |
|---|---|---|
| Quay vòng (revolving) | Khách hàng được sử dụng lại phần hạn mức đã trả trong thời hạn và điều kiện cho phép | Phần gốc đã thu và ghi nhận có thể khôi phục khả dụng |
| Không quay vòng (non-revolving) | Hạn mức được sử dụng theo một lần hoặc các đợt đã duyệt; phần đã giải ngân không tự quay lại khi trả nợ | Phần đã trả giảm dư nợ nhưng không khôi phục quyền giải ngân |
| Theo món/đợt | Mỗi lần giải ngân có lịch, chứng từ và phê duyệt riêng | Thu nợ không tự tạo một đợt giải ngân mới |
| Hạn mức thấu chi | Cho phép số dư tài khoản xuống dưới 0 trong giới hạn và thời hạn | Tiền vào tài khoản có thể giảm số dư thấu chi đã dùng và khôi phục phần khả dụng theo hợp đồng |

### Ví dụ hạn mức quay vòng

Hạn mức quay vòng 5.000.000.000 VND. Khách hàng đã giải ngân 3.200.000.000 VND và đã trả gốc 500.000.000 VND, khoản trả đã được hạch toán:

\[
\text{Dư nợ gốc}=3.200.000.000-500.000.000
=2.700.000.000\text{ VND}
\]

\[
\text{Phần còn khả dụng}=5.000.000.000-2.700.000.000
=2.300.000.000\text{ VND}
\]

Ví dụ giả định không có khoản đặt chỗ hoặc cam kết khác. Khách hàng có thể sử dụng lại 500 triệu đã trả trong phần 2,3 tỷ còn khả dụng nếu thời hạn và điều kiện hạn mức vẫn còn hiệu lực.

### Ví dụ hạn mức không quay vòng

Khoản vay không quay vòng được duyệt 5 tỷ. Khách hàng đã giải ngân lũy kế 3,2 tỷ và trả gốc 500 triệu. Dư nợ còn 2,7 tỷ, nhưng phần chưa giải ngân chỉ còn 1,8 tỷ (5 tỷ trừ 3,2 tỷ đã giải ngân), không tăng thành 2,3 tỷ sau khi trả nợ. Nếu khoản vay cho phép giải ngân nhiều đợt, ngân hàng chỉ giải ngân phần chưa sử dụng đã được phê duyệt và còn hiệu lực; phần đã trả không được tái sử dụng nếu không có quyết định mới.

Không dùng một công thức duy nhất cho mọi sản phẩm. Trường “revolving/non-revolving”, điều kiện tái sử dụng và thời điểm khôi phục hạn mức phải được lưu rõ trong hợp đồng và cấu hình.

## 6. Khoản vay, thấu chi, thẻ tín dụng và cam kết ngoại bảng chiếm dụng hạn mức

Mỗi sản phẩm có sự kiện làm tăng mức sử dụng và sự kiện giải phóng khác nhau.

| Sản phẩm | Sự kiện làm tăng mức sử dụng | Sự kiện có thể giải phóng |
|---|---|---|
| Khoản vay từng lần | Giải ngân được ghi nhận | Thu nợ gốc đã hạch toán; chỉ khôi phục hạn mức nếu cấu trúc cho phép |
| Hạn mức quay vòng | Giải ngân hoặc đặt chỗ cho khoản giải ngân | Thu gốc đã hạch toán theo điều kiện quay vòng |
| Thấu chi | Số dư tài khoản sử dụng vượt số dư tiền gửi trong hạn mức | Tiền vào tài khoản làm giảm phần thấu chi đã dùng |
| Thẻ tín dụng | Giao dịch được cấp phép/giữ hạn mức hoặc ghi sổ theo cấu hình | Hủy/reversal hợp lệ, hết hiệu lực hold, thanh toán dư nợ được ghi nhận |
| Bảo lãnh | Phát hành cam kết có hiệu lực | Hết hạn không còn nghĩa vụ, hủy hợp lệ hoặc giải tỏa theo điều kiện |
| Thư tín dụng | Phát hành/điều chỉnh tăng giá trị cam kết | Hủy hợp lệ, giảm giá trị hoặc thanh toán/chấm dứt nghĩa vụ theo quy tắc |
| Cam kết cho vay chưa giải ngân | Cam kết có hiệu lực hoặc đặt chỗ theo quy tắc hạn mức | Giải ngân chuyển thành dư nợ; hủy phần chưa sử dụng có hiệu lực |

Khi một cam kết chuyển thành dư nợ, tổng mức sử dụng không được tăng gấp đôi. Ví dụ 1 tỷ bảo lãnh đã được tính vào hạn mức; khi nghĩa vụ được gọi và ngân hàng thanh toán, phần cam kết phải được giảm/tất toán tương ứng, đồng thời khoản phải thu hoặc khoản vay phát sinh được ghi nhận theo nghiệp vụ. Nếu vừa giữ nguyên toàn bộ bảo lãnh vừa cộng toàn bộ khoản phải thu mới mà không có quy tắc chuyển đổi, hạn mức có thể bị chiếm dụng hai lần.

## 7. Cam kết chưa giải ngân và khoản đặt chỗ

Cam kết chưa giải ngân có thể được tính vào hạn mức nội bộ ngay cả khi chưa phát sinh dư nợ. Ngân hàng phải xác định sự kiện nào làm cam kết bắt đầu chiếm dụng và khi nào được giải phóng.

### Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Cách tính hạn mức tham khảo |
|---|---|---|
| Đề nghị vay | Khách hàng mới nộp yêu cầu | Chưa chiếm dụng hạn mức được duyệt nếu chưa có phê duyệt/đặt chỗ |
| Đã phê duyệt, chưa có hiệu lực | Quyết định còn chờ điều kiện/hiệu lực | Có thể theo dõi như phê duyệt có điều kiện; chưa nhất thiết khả dụng |
| Cam kết chưa giải ngân có hiệu lực | Ngân hàng có nghĩa vụ cấp vốn theo điều kiện | Có thể chiếm dụng phần cam kết chưa giải ngân |
| Đã đặt chỗ cho lệnh cụ thể | Dành trước hạn mức cho một lệnh giải ngân | Giảm phần còn khả dụng để tránh hai lệnh cùng sử dụng |
| Đã giải ngân | Tiền đã giải ngân và dư nợ ghi sổ | Phần tương ứng chuyển từ cam kết/đặt chỗ sang dư nợ |
| Hủy phần chưa sử dụng | Cam kết đã bị hủy có hiệu lực | Giải phóng phần chưa giải ngân theo điều khoản |
| Hết hiệu lực | Cam kết hết thời hạn và không còn nghĩa vụ | Giải phóng khi xác minh không còn nghĩa vụ/claim |

Không giải phóng cam kết bảo lãnh chỉ vì ngày hết hạn trên giấy đã đến nếu còn thời hạn xuất trình yêu cầu thanh toán hoặc khiếu nại hợp lệ theo cam kết. Cũng không giải phóng khoản đặt chỗ giải ngân chỉ vì giao diện báo timeout; phải tra cứu xem lệnh đã được tiếp nhận hay chưa.

### Ví dụ chuyển từ cam kết sang dư nợ

Ngân hàng có cam kết cho vay chưa giải ngân 2.000.000.000 VND. Khách hàng giải ngân đợt đầu 800.000.000 VND:

| Trạng thái | Cam kết chưa giải ngân | Dư nợ đã giải ngân | Tổng mức sử dụng |
|---|---:|---:|---:|
| Trước giải ngân | 2.000.000.000 | 0 | 2.000.000.000 |
| Sau giải ngân đợt 1 | 1.200.000.000 | 800.000.000 | 2.000.000.000 |

Nếu lệnh giải ngân đã được đặt chỗ trước khi chuyển tiền, khi hoàn tất phải tiêu thụ khoản đặt chỗ đó và ghi nhận dư nợ tương ứng. Tổng sử dụng không tăng từ 2 tỷ lên 2,8 tỷ chỉ vì cùng một phần vốn được chuyển trạng thái.

## 8. Bảo lãnh, thư tín dụng và hệ số sử dụng hạn mức

Bảo lãnh và thư tín dụng là các cam kết có thể tạo nghĩa vụ thanh toán cho ngân hàng nếu điều kiện được đáp ứng. Chúng thường chiếm dụng hạn mức theo giá trị danh nghĩa hoặc cách tính nội bộ được phê duyệt.

### Giá trị danh nghĩa và giá trị rủi ro không giống nhau

Một bảo lãnh danh nghĩa 2 tỷ có thể được tính đủ 2 tỷ khi kiểm soát hạn mức nội bộ. Trong khi đó, báo cáo rủi ro/quy định có thể áp dụng hệ số chuyển đổi tín dụng (CCF) để tính giá trị phơi nhiễm ngoại bảng. Ví dụ nếu CCF minh họa là 50%, giá trị phơi nhiễm quy đổi là 1 tỷ. Hai con số phục vụ hai mục đích khác nhau:

- **Mức sử dụng hạn mức nội bộ:** theo chính sách phê duyệt, thường cần dành đủ khả năng đáp ứng toàn bộ nghĩa vụ danh nghĩa.
- **Giá trị phơi nhiễm quy đổi:** phục vụ tính toán rủi ro vốn/quy định theo hệ số được áp dụng.

Không dùng CCF 50% để cho khách hàng phát hành thêm bảo lãnh khi giới hạn nội bộ yêu cầu trừ đủ 100% giá trị cam kết. Cũng không mặc định mọi sản phẩm đều có cùng CCF.

### Ví dụ bảo lãnh

Hạn mức bảo lãnh 3.000.000.000 VND. Ngân hàng đã phát hành:

- Bảo lãnh dự thầu 500.000.000 VND.
- Bảo lãnh thực hiện hợp đồng 1.200.000.000 VND.
- Bảo lãnh tạm ứng 800.000.000 VND.

Tổng giá trị danh nghĩa đang có hiệu lực là 2.500.000.000 VND; phần hạn mức bảo lãnh còn lại là:

\[
3.000.000.000-2.500.000.000
=500.000.000\text{ VND}
\]

Nếu bảo lãnh thực hiện hợp đồng hết thời hạn nhưng vẫn còn thời gian xuất trình yêu cầu, chưa được giải phóng cho đến khi điều kiện hết nghĩa vụ được xác minh. Khi phát hành sửa đổi tăng giá trị thêm 300 triệu, mức sử dụng tăng tương ứng nếu sửa đổi đã có hiệu lực.

### Bút toán kiểm soát khi phát hành và thanh toán bảo lãnh

Giả sử ngân hàng phát hành bảo lãnh 1.500.000.000 VND. Việc phát hành tạo cam kết ngoại bảng và chiếm dụng hạn mức theo chính sách, nhưng chưa làm tăng dư nợ cho vay của khách hàng:

| Ghi nhận ngoại bảng minh họa | Tài khoản kiểm soát | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| MEM-GUA-01 | Cam kết bảo lãnh ngoại bảng | 1.500.000.000 |  |
| MEM-GUA-01 | Đối ứng cam kết bảo lãnh |  | 1.500.000.000 |

Tên tài khoản và chiều Nợ/Có của tài khoản ghi nhớ phụ thuộc hệ thống tài khoản của ngân hàng; bảng chỉ minh họa việc theo dõi đủ giá trị danh nghĩa. Không ghi tăng tiền gửi khách hàng hoặc dư nợ vay chỉ vì bảo lãnh đã được phát hành.

Nếu bên thụ hưởng gọi bảo lãnh hợp lệ và ngân hàng thanh toán 600.000.000 VND, ngân hàng giảm cam kết ngoại bảng tương ứng và ghi nhận khoản phải thu/cho vay bắt buộc đối với khách hàng theo hợp đồng:

| Bút toán tài chính minh họa | Tài khoản | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-GUA-CLAIM-01 | Phải thu khách hàng do thực hiện bảo lãnh | 600.000.000 |  |
| JRN-GUA-CLAIM-01 | Tiền thanh toán/nostro |  | 600.000.000 |

Đồng thời giảm giá trị cam kết ngoại bảng 600.000.000 VND theo cặp tài khoản ghi nhớ. Nếu chính sách hạn mức tiếp tục tính khoản phải thu do thực hiện bảo lãnh vào cùng hạn mức, mức sử dụng được chuyển từ 1,5 tỷ cam kết sang 900 triệu cam kết còn lại cộng 600 triệu phải thu, tổng vẫn là 1,5 tỷ. Không giữ nguyên 1,5 tỷ cam kết đã thanh toán rồi cộng thêm 600 triệu phải thu, trừ khi một quy tắc riêng yêu cầu cách tính đó.

### Thư tín dụng

Thư tín dụng có thể có giá trị danh nghĩa, số tiền đã sử dụng theo chứng từ, số tiền đã thanh toán và phần chưa sử dụng. Khi ngân hàng thanh toán bộ chứng từ hợp lệ:

- Phần cam kết LC tương ứng giảm/tất toán.
- Phát sinh khoản phải thu người nhập khẩu hoặc khoản tài trợ sau thanh toán theo sản phẩm.
- Mức sử dụng chuyển từ cam kết ngoại bảng sang dư nợ/tài trợ nếu có.
- Không giữ nguyên toàn bộ LC đã thanh toán và cộng thêm toàn bộ khoản tài trợ nếu quy tắc không yêu cầu.

Phần LC chưa sử dụng có thể tiếp tục chiếm dụng hạn mức đến khi hủy/hết hiệu lực đúng quy tắc.

## 9. Hạn mức thẻ tín dụng và thấu chi

Hạn mức thẻ tín dụng và thấu chi thường có trạng thái sử dụng liên tục, có thể thay đổi theo giao dịch và thanh toán trong ngày.

### Hạn mức thẻ tín dụng

Ví dụ hạn mức thẻ 100.000.000 VND:

| Thành phần | Số tiền |
|---|---:|
| Hạn mức được cấp | 100.000.000 |
| Dư nợ đã ghi sổ | 42.000.000 |
| Giao dịch đang giữ chưa clearing | 8.000.000 |
| Khoản trả góp/chiếm dụng khác theo sản phẩm | 10.000.000 |
| **Hạn mức khả dụng** | **40.000.000** |

Hạn mức khả dụng:

\[
100.000.000-42.000.000-8.000.000-10.000.000
=40.000.000\text{ VND}
\]

Khi giao dịch 8 triệu được clearing và ghi sổ, dư nợ tăng từ 42 lên 50 triệu và khoản hold tương ứng được giải phóng. Hạn mức khả dụng vẫn là 40 triệu nếu không có thay đổi khác. Không vừa giữ hold 8 triệu vừa cộng dư nợ 8 triệu sau posting.

Khi chủ thẻ thanh toán 5 triệu và khoản thanh toán được ghi nhận để khôi phục hạn mức, khả dụng có thể tăng lên 45 triệu. Nếu tiền mới chỉ được nhận nhưng chưa được phân bổ/ghi nhận theo quy tắc, không cập nhật khả dụng sớm.

### Hạn mức thấu chi

Tài khoản thanh toán có số dư tiền gửi 200.000.000 VND và hạn mức thấu chi 100.000.000 VND. Nếu khách hàng chi 260.000.000 VND:

- Số dư tiền gửi 200 triệu đã được sử dụng hết.
- Thấu chi đã sử dụng 60 triệu.
- Phần thấu chi còn lại 40 triệu.
- Khả năng chi thêm phụ thuộc cả hạn mức thấu chi, phí/lãi và các giới hạn tài khoản.

Khi khách hàng nộp 30 triệu và tiền được ghi Có, số dư thấu chi giảm từ 60 xuống 30 triệu; phần thấu chi khả dụng tăng từ 40 lên 70 triệu nếu không có khoản chiếm dụng khác. Không ghi giảm hạn mức được duyệt chỉ vì khách hàng đã sử dụng thấu chi.

## 10. Hạn mức đa tiền tệ và quy đổi

Hạn mức có thể được phê duyệt bằng VND nhưng sử dụng cho khoản vay/cam kết bằng USD, EUR hoặc đồng tiền khác. Ngân hàng cần xác định tỷ giá quy đổi, thời điểm đánh giá và biên an toàn.

### Ví dụ

Hạn mức tổng là 10.000.000.000 VND. Khách hàng có:

- Dư nợ VND: 3.000.000.000 VND.
- Cam kết USD: 100.000 USD.
- Tỷ giá quy đổi quản trị: 25.000 VND/USD.

Giá trị cam kết USD quy đổi:

\[
100.000\times25.000=2.500.000.000\text{ VND}
\]

Tổng mức sử dụng là 5.500.000.000 VND và phần còn lại là 4.500.000.000 VND, nếu không có khoản chiếm dụng khác.

Nếu tỷ giá quản trị tăng lên 26.000 VND/USD, giá trị quy đổi cam kết thành 2.600.000.000 VND; tổng mức sử dụng tăng lên 5.600.000.000 VND và phần còn lại giảm còn 4.400.000.000 VND. Số tiền danh nghĩa cam kết vẫn là 100.000 USD.

### Quy tắc cần xác định

- Tỷ giá dùng để kiểm tra hạn mức là tỷ giá nào: tỷ giá bán, tỷ giá kế toán, tỷ giá quản trị hay tỷ giá phòng ngừa.
- Thời điểm quy đổi: lúc phê duyệt, phát hành, giải ngân, cuối ngày hay theo lịch định giá.
- Biên an toàn/haircut cho biến động tỷ giá.
- Cách xử lý khi tỷ giá làm tổng mức sử dụng vượt hạn mức.
- Thứ tự ưu tiên khi nhiều giao dịch ngoại tệ cùng yêu cầu sử dụng.
- Đồng tiền nào được dùng để thanh toán và thu nợ.

Không dùng tỷ giá báo khách hàng để tự động tính hạn mức nội bộ nếu chính sách quy định tỷ giá quản trị khác. Cũng không đổi số tiền danh nghĩa của cam kết chỉ vì tỷ giá VND thay đổi.

## 11. Hạn mức nhóm khách hàng và giới hạn tập trung

Một khách hàng có thể có hạn mức riêng, nhưng ngân hàng còn phải kiểm tra tổng phơi nhiễm với nhóm liên quan hoặc giới hạn tập trung theo ngành, quốc gia, sản phẩm và bên bảo lãnh.

### Ví dụ nhóm khách hàng

Ngân hàng phê duyệt giới hạn nhóm 20 tỷ VND cho Công ty mẹ P và hai công ty con A, B:

| Thành viên | Mức sử dụng hiện tại |
|---|---:|
| Công ty P | 6.000.000.000 |
| Công ty A | 5.000.000.000 |
| Công ty B | 4.000.000.000 |
| **Tổng nhóm** | **15.000.000.000** |

Phần còn lại của giới hạn nhóm là 5 tỷ. Công ty A có hạn mức riêng còn 3 tỷ nhưng nếu đề nghị sử dụng thêm 6 tỷ, giao dịch vẫn bị giới hạn bởi phần còn lại 5 tỷ của nhóm và các tiểu hạn mức khác.

Nếu hai công ty con cùng yêu cầu giải ngân, ngân hàng phải tính tổng sử dụng nhóm sau từng giao dịch. Không kiểm tra riêng từng CIF rồi cho cả hai dùng cùng một phần giới hạn nhóm.

### Các lớp giới hạn có thể áp dụng

- Giới hạn một khách hàng.
- Giới hạn nhóm khách hàng liên quan.
- Giới hạn một ngành hoặc lĩnh vực.
- Giới hạn một quốc gia/đối tác/ngân hàng đại lý.
- Giới hạn sản phẩm và loại cam kết.
- Giới hạn ngoại tệ.
- Giới hạn tài sản bảo đảm hoặc mức cho vay không bảo đảm.
- Giới hạn theo kỳ hạn hoặc mức tập trung đáo hạn.

Hạn mức khả dụng cho một giao dịch là phần nhỏ nhất còn lại trong các giới hạn ràng buộc giao dịch đó, sau khi xét mức sử dụng tương ứng.

## 12. Đặt chỗ và giải phóng hạn mức

Đặt chỗ hạn mức ngăn hai yêu cầu cùng sử dụng một phần khả dụng trong khi giao dịch đang chờ duyệt hoặc thực hiện. Cần phân biệt đặt chỗ với dư nợ và cam kết đã phát hành.

### Các sự kiện đặt chỗ

- Lệnh giải ngân đã được duyệt nhưng chưa ghi Nợ/chuyển tiền.
- Yêu cầu phát hành bảo lãnh đã qua phê duyệt và đang hoàn tất phát hành.
- Yêu cầu phát hành LC đang chờ ký/điều kiện phát hành.
- Giao dịch thẻ đã được cấp phép nhưng chưa clearing.
- Khoản vay được duyệt theo từng đợt và phần đợt đã được dành chỗ.

### Khi nào được giải phóng?

| Sự kiện | Cách xử lý hạn mức |
|---|---|
| Lệnh bị từ chối trước khi tạo nghĩa vụ | Giải phóng đặt chỗ theo kết quả từ chối |
| Khách hàng hủy lệnh và ngân hàng xác nhận chưa thực hiện | Giải phóng phần đặt chỗ chưa sử dụng |
| Lệnh giải ngân hoàn tất | Chuyển đặt chỗ thành dư nợ; tổng mức sử dụng không đổi do riêng sự kiện chuyển trạng thái |
| Bảo lãnh được phát hành | Chuyển đặt chỗ sang cam kết đã phát hành |
| Bảo lãnh được hủy hợp lệ | Giải phóng cam kết sau khi không còn nghĩa vụ/claim |
| Hold thẻ bị reversal | Giải phóng khoản hold; nếu presentment đã ghi sổ thì mức sử dụng chuyển sang dư nợ |
| Giao dịch timeout, chưa rõ kết quả | Giữ trạng thái chờ tra soát; không giải phóng hoặc đặt chỗ lần hai khi chưa rõ |
| Cam kết hết hạn | Chỉ giải phóng khi hết cả thời hạn yêu cầu/claim và điều kiện chấm dứt |

Giải phóng quá sớm có thể làm ngân hàng cấp vượt hạn mức. Giữ quá lâu có thể khiến khách hàng không sử dụng được hạn mức dù giao dịch đã hủy. Mỗi khoản đặt chỗ phải có mã giao dịch, số tiền, thời điểm tạo, thời hạn, trạng thái và sự kiện kết thúc.

## 13. Tác động của giải ngân và thu nợ đến dư nợ/hạn mức

Khi giải ngân, khoản vay và số dư tài khoản thay đổi. Khi thu nợ, số dư tiền gửi giảm và dư nợ giảm theo phần gốc/lãi/phí được phân bổ. Khả năng khôi phục hạn mức phụ thuộc tính quay vòng.

### Bút toán giải ngân minh họa

Ngân hàng giải ngân 1.000.000.000 VND vào tài khoản thanh toán khách hàng:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-DRAW-01 | Cho vay khách hàng | 1.000.000.000 |  |
| JRN-DRAW-01 | Tiền gửi thanh toán khách hàng |  | 1.000.000.000 |

Khi giải ngân được ghi sổ:

- Dư nợ gốc tăng 1 tỷ.
- Cam kết chưa giải ngân hoặc khoản đặt chỗ giảm tương ứng nếu cùng hạn mức.
- Hạn mức còn khả dụng giảm hoặc giữ nguyên tổng mức sử dụng nếu chuyển trạng thái từ cam kết sang dư nợ.
- Số dư tiền gửi khách hàng tăng nếu tiền được ghi Có vào tài khoản; nếu chuyển thẳng cho nhà cung cấp, tài khoản đối ứng là tài khoản thanh toán/clearing phù hợp.

### Bút toán thu nợ minh họa

Khách hàng trả 200.000.000 VND tiền gốc từ tài khoản thanh toán:

| Bút toán | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REPAY-01 | Tiền gửi thanh toán khách hàng | 200.000.000 |  |
| JRN-REPAY-01 | Cho vay khách hàng |  | 200.000.000 |

Nếu khách hàng trả tổng 220 triệu, trong đó 200 triệu gốc và 20 triệu lãi, cần tách bút toán gốc và lãi theo hệ thống tài khoản:

| Thành phần | Nợ tiền gửi | Có tài khoản đối ứng |
|---|---:|---|
| Thu gốc | 200.000.000 | Giảm dư nợ cho vay |
| Thu lãi | 20.000.000 | Thu lãi/giảm lãi phải thu theo chính sách |

Chỉ phần gốc đã được ghi nhận làm giảm dư nợ gốc. Phần lãi không được coi là đã trả gốc để khôi phục hạn mức nếu hợp đồng không quy định khác.

### Thu nợ nhưng không khôi phục hạn mức

Với khoản vay không quay vòng, dư nợ giảm nhưng phần đã giải ngân không trở thành hạn mức có thể sử dụng lại. Với khoản vay quay vòng, phần gốc thu được có thể khôi phục khả dụng sau khi tiền được ghi nhận và mọi điều kiện vẫn còn hiệu lực.

## 14. Phê duyệt hạn mức, thay đổi và vượt hạn mức

Hạn mức là quyết định tín dụng có thẩm quyền. Người vận hành không được tự tăng hạn mức hoặc giải phóng cam kết để cho phép giao dịch vượt giới hạn.

| Hành động | Kiểm soát |
|---|---|
| Phê duyệt hạn mức mới | Đúng cấp tín dụng, khách hàng, sản phẩm, thời hạn và điều kiện |
| Tăng hạn mức | Thẩm định lại nhu cầu, khả năng trả nợ, tài sản/bảo lãnh và giới hạn nhóm |
| Giảm hạn mức | Xác định dư nợ/cam kết đang sử dụng và cách xử lý phần vượt |
| Gia hạn | Đánh giá lại hiệu lực, điều kiện và cam kết còn tồn tại |
| Chuyển hạn mức giữa sản phẩm | Kiểm tra tiểu hạn mức, mục đích và phê duyệt thay đổi |
| Miễn/ngoại lệ hạn mức | Có căn cứ, người duyệt đúng thẩm quyền và thời hạn ngoại lệ |
| Giải phóng cam kết | Có bằng chứng hủy/hết nghĩa vụ hợp lệ |
| Vượt hạn mức | Xử lý theo hợp đồng/chính sách; không tự động hợp thức hóa |

### Giảm hạn mức thấp hơn mức đã sử dụng

Ví dụ hạn mức đang là 10 tỷ, mức sử dụng là 8 tỷ. Ngân hàng phê duyệt giảm hạn mức xuống 7 tỷ:

- Mức sử dụng hiện tại vẫn là 8 tỷ.
- Phần vượt so với hạn mức mới là 1 tỷ.
- Không tự xóa dư nợ hoặc cam kết đã phát hành.
- Ngừng cấp mới/giải ngân thêm theo phạm vi bị giảm.
- Lập kế hoạch xử lý phần vượt: thu nợ, giảm cam kết, chờ nghĩa vụ kết thúc hoặc áp dụng điều kiện chuyển tiếp được phê duyệt.

Hạn mức mới không thể có phần khả dụng âm để khách hàng tiếp tục sử dụng. Hệ thống cần thể hiện rõ trạng thái vượt hạn mức và ngăn phát sinh mới cho đến khi mức sử dụng trở lại trong giới hạn hoặc có quyết định ngoại lệ hợp lệ.

## 15. Quyền sử dụng và quyền phê duyệt theo vai trò

Hạn mức có thể thuộc khách hàng nhưng quyền lập yêu cầu và quyền phê duyệt được phân bổ cho nhiều người. Đặc biệt với doanh nghiệp, cần phân biệt người sử dụng hạn mức, người lập lệnh và người có quyền cam kết nghĩa vụ.

| Vai trò | Quyền thường gặp | Giới hạn cần kiểm soát |
|---|---|---|
| Chủ thể vay/đại diện hợp lệ | Đề nghị cấp, sử dụng và thay đổi hạn mức theo hợp đồng | Đúng phạm vi đại diện và ủy quyền |
| Người lập lệnh | Tạo đề nghị giải ngân/phát hành cam kết | Không tự phê duyệt vượt quyền |
| Người duyệt giao dịch | Duyệt theo hạn mức cá nhân và ma trận ủy quyền | Không vượt cấp hoặc tự duyệt giao dịch của mình nếu bị cấm |
| Cấp phê duyệt tín dụng | Duyệt hạn mức, thay đổi và ngoại lệ | Theo thẩm quyền giá trị/rủi ro |
| Bộ phận vận hành | Kiểm tra điều kiện, ghi nhận phát hành/giải ngân | Không thay đổi quyết định tín dụng |
| Bộ phận quản lý hạn mức | Theo dõi sử dụng, cảnh báo và giải phóng | Chỉ điều chỉnh khi có căn cứ và quyền |
| Kiểm soát/tuân thủ | Rà soát hạn chế, điều kiện và dấu hiệu vi phạm | Có quyền chặn/escalate theo quy định |

### Kiểm tra quyền trước khi sử dụng

- Hạn mức còn hiệu lực tại thời điểm yêu cầu không?
- Người yêu cầu có quyền trên khách hàng/tài khoản/hợp đồng không?
- Người duyệt có đủ thẩm quyền theo số tiền và loại cam kết không?
- Mục đích sử dụng có phù hợp quyết định tín dụng không?
- Điều kiện trước giải ngân/phát hành đã hoàn tất chưa?
- Có giới hạn ngành, nhóm, quốc gia, ngoại tệ hoặc tài sản nào đang chặn không?
- Có giao dịch khác đang đặt chỗ cùng phần hạn mức không?

Không cho phép nhân viên vận hành dùng quyền quản trị kỹ thuật để bỏ qua hạn mức hoặc điều kiện tín dụng.

## 16. Hạn mức hết hạn, đình chỉ, hủy và đóng

Hạn mức có thể được phê duyệt nhưng chưa kích hoạt, đang hoạt động, bị đình chỉ, hết hạn hoặc đóng. Trạng thái phải tách khỏi dư nợ/cam kết còn tồn tại.

| Trạng thái | Ý nghĩa | Tác động đến khả năng sử dụng |
|---|---|---|
| Đề xuất | Chưa có quyết định | Không được sử dụng |
| Đã phê duyệt có điều kiện | Có quyết định nhưng còn điều kiện | Chỉ sử dụng phần đủ điều kiện theo quyết định |
| Có hiệu lực | Đã hoàn tất điều kiện kích hoạt | Được sử dụng trong giới hạn |
| Đang hoạt động | Có thể phát sinh sử dụng mới | Kiểm tra số dư khả dụng và điều kiện |
| Tạm đình chỉ | Tạm ngừng sử dụng mới | Dư nợ/cam kết hiện hữu vẫn phải được quản lý |
| Giảm/hạn chế | Hạn mức bị giảm hoặc một số sản phẩm bị chặn | Kiểm tra phần vượt và các nghĩa vụ còn hiệu lực |
| Hết hạn | Không được tạo sử dụng mới sau thời điểm hết hiệu lực | Cam kết đã phát hành vẫn có thể còn nghĩa vụ |
| Hủy phần chưa sử dụng | Phần chưa cam kết bị hủy hợp lệ | Giải phóng phần đó; không xóa dư nợ |
| Đóng | Không còn hạn mức hoạt động | Chỉ đóng hoàn toàn khi dư nợ/cam kết và nghĩa vụ liên quan đã được xử lý |

Nếu hạn mức hết hạn nhưng bảo lãnh đã phát hành vẫn còn thời gian yêu cầu thanh toán, ngân hàng phải tiếp tục theo dõi cam kết đó. Không đóng hồ sơ hạn mức bằng cách xóa nghĩa vụ ngoại bảng.

## 17. Phân biệt một lệnh sử dụng hạn mức bị gửi lại với hai giao dịch độc lập

Khi khách hàng gửi lệnh giải ngân hoặc phát hành cam kết, timeout có thể khiến họ gửi lại. Ngân hàng phải tra cứu chỉ thị gốc trước khi đặt chỗ hoặc ghi nhận thêm. Đồng thời, không được gộp hai nhu cầu độc lập chỉ vì cùng khách hàng, cùng tài khoản nguồn hoặc cùng số tiền.

### Một lệnh giải ngân bị gửi lại

Hạn mức quay vòng của Công ty ABC là 5.000.000.000 VND. Khách hàng gửi lệnh DRAW-001 giải ngân 1.000.000.000 VND. Ngân hàng đã đặt chỗ và ghi nhận giải ngân, nhưng kênh bị timeout nên khách hàng gửi lại cùng lệnh:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã hạn mức | FAC-ABC-01 | FAC-ABC-01 |
| Mã đợt/lệnh | DRAW-001 | DRAW-001 |
| Khóa chống gửi trùng | IDEM-DRAW-001 | IDEM-DRAW-001 |
| Mã request | REQ-01 | REQ-02 |
| Số tiền | 1.000.000.000 VND | 1.000.000.000 VND |
| Journal giải ngân | JRN-DRAW-001 | Trả trạng thái JRN-DRAW-001 |
| Mức sử dụng tăng thêm | 1 tỷ một lần | 0 VND |

Lần gửi lại phải trả về trạng thái của lệnh gốc. Không tạo thêm khoản đặt chỗ, dư nợ hoặc chuyển tiền.

### Hai giao dịch độc lập cùng dùng một hạn mức

Khách hàng có hai nghĩa vụ thanh toán riêng:

- DRAW-001: giải ngân 1.000.000.000 VND cho nhà cung cấp A.
- DRAW-002: giải ngân 1.000.000.000 VND cho nhà cung cấp B.

Hai lệnh có chứng từ, người thụ hưởng, mã lệnh và phê duyệt riêng. Nếu hạn mức còn đủ và điều kiện hoàn tất, cả hai được ghi nhận riêng; tổng mức sử dụng tăng 2 tỷ.

### Nguyên tắc nhận diện

- Mã lệnh nghiệp vụ và khóa chống gửi trùng.
- Mã đợt giải ngân hoặc mã cam kết.
- Mã request truyền nhận.
- Tài khoản/hạn mức và sản phẩm liên quan.
- Số tiền, loại tiền, mục đích và người thụ hưởng.
- Chứng từ/nghĩa vụ và phê duyệt riêng.
- Journal, mã phát hành bảo lãnh/LC hoặc tham chiếu thanh toán.

Mã request khác nhau không đủ chứng minh hai giao dịch độc lập. Hai lệnh có mã nghiệp vụ riêng cũng cần kiểm tra mục đích và chứng từ để tránh chia nhỏ hoặc thanh toán trùng một nghĩa vụ.

## 18. Tải cao, giao dịch đồng thời và tính đúng của hạn mức

Khi nhiều yêu cầu cùng sử dụng một hạn mức, kiểm tra từng yêu cầu trên cùng một số khả dụng cũ có thể làm vượt hạn mức. Ngân hàng cần tính cả khoản đã dùng và khoản đang đặt chỗ, đồng thời cập nhật phần còn lại theo từng giao dịch được chấp thuận.

### Ví dụ hai yêu cầu giải ngân đồng thời

Hạn mức khả dụng trước giao dịch là 3.000.000.000 VND. Hai yêu cầu độc lập đến gần như đồng thời:

- DRAW-A: 2.000.000.000 VND.
- DRAW-B: 1.500.000.000 VND.

Tổng yêu cầu 3,5 tỷ vượt khả dụng 3 tỷ. Nếu DRAW-A được đặt chỗ trước, phần còn lại là 1 tỷ; DRAW-B chỉ có thể được chấp thuận tối đa 1 tỷ nếu cho phép giải ngân một phần và có phê duyệt phù hợp, hoặc bị từ chối/chờ xử lý. Không thể chấp thuận cả 2 tỷ và 1,5 tỷ dựa trên cùng số dư hạn mức cũ.

Nếu hai yêu cầu thực chất là cùng một DRAW-A bị gửi lại, chỉ tạo một khoản đặt chỗ 2 tỷ và trả trạng thái của giao dịch gốc.

### Độ trễ cần đo

- Thời gian đọc hạn mức và mức sử dụng hiện tại.
- Thời gian kiểm tra tiểu hạn mức, nhóm khách hàng và giới hạn ngoại tệ.
- Thời gian đặt chỗ/giải phóng hạn mức.
- Thời gian kiểm tra điều kiện và phê duyệt.
- Thời gian ghi nhận giải ngân hoặc phát hành cam kết.
- Thời gian cập nhật dư nợ và phần còn khả dụng.
- Thời gian đối soát giao dịch timeout, retry và cam kết hết hạn.

SLA nên được đo theo loại giao dịch và tải. Ví dụ minh họa, kiểm tra/đặt chỗ hạn mức nội bộ cho một yêu cầu có thể đặt mục tiêu P95 không quá 2 giây và P99 không quá 5 giây ở tải mục tiêu; tra cứu dữ liệu bên ngoài hoặc phê duyệt con người có SLA riêng. Đây là ngưỡng ví dụ, không phải chuẩn chung cho mọi ngân hàng.

### Quy tắc giữ đúng hạn mức

- Không chấp thuận tổng các yêu cầu đồng thời vượt hạn mức còn lại.
- Mỗi lệnh được duyệt phải có khoản đặt chỗ hoặc hiệu ứng sử dụng duy nhất.
- Retry cùng lệnh không tạo thêm mức sử dụng.
- Hai lệnh độc lập phải có mã và chứng từ riêng, được tính riêng.
- Khi giải ngân, chuyển đặt chỗ sang dư nợ thay vì cộng cả hai.
- Khi thu gốc, chỉ khôi phục hạn mức nếu sản phẩm quay vòng và khoản thu đã ghi nhận.
- Khi hủy cam kết, chỉ giải phóng phần nghĩa vụ đã chấm dứt hợp lệ.
- Khi tỷ giá thay đổi, cập nhật giá trị quy đổi theo chính sách nhưng giữ nguyên số tiền danh nghĩa ngoại tệ.
- Không giải phóng cam kết còn thời hạn claim hoặc nghĩa vụ chưa được xác nhận kết thúc.

## 19. Đối soát hạn mức cuối ngày

Đối soát phải giải thích được hạn mức được duyệt, các khoản đã sử dụng, các khoản đang đặt chỗ, cam kết còn hiệu lực, các khoản đã giải phóng và phần khả dụng.

### Dữ liệu cần đối chiếu

1. Quyết định phê duyệt hạn mức và các lần thay đổi.
2. Thời hạn hiệu lực, trạng thái và điều kiện sử dụng.
3. Hạn mức tổng, tiểu hạn mức, giới hạn nhóm và giới hạn ngoại tệ.
4. Dư nợ gốc theo sổ cái.
5. Lịch giải ngân và các khoản đặt chỗ chưa hoàn tất.
6. Hạn mức thấu chi đã sử dụng.
7. Dư nợ thẻ tín dụng và giao dịch đang giữ.
8. Danh sách bảo lãnh/LC đã phát hành, sửa đổi, thanh toán, hủy và hết hạn.
9. Cam kết cho vay chưa giải ngân.
10. Tỷ giá quy đổi và thời điểm định giá cam kết ngoại tệ.
11. Các khoản trả nợ gốc đã hạch toán và điều kiện khôi phục hạn mức.
12. Journal giải ngân, thu nợ, phát hành, thanh toán và giải phóng cam kết.
13. Giao dịch timeout, retry, reversal hoặc chưa rõ kết quả.
14. Cảnh báo vượt hạn mức, hết hạn và điều kiện chưa hoàn tất.

### Câu hỏi đối soát

- Hạn mức được duyệt và có hiệu lực có khớp quyết định tín dụng không?
- Dư nợ trên sổ cái có khớp mức sử dụng khoản vay không?
- Có lệnh giải ngân nào đang đặt chỗ nhưng đã ghi sổ hoặc đã hủy không?
- Cam kết bảo lãnh/LC nào còn hiệu lực và giá trị danh nghĩa bao nhiêu?
- Có cam kết nào đã thanh toán nhưng chưa chuyển trạng thái sang khoản phải thu/dư nợ?
- Khoản thu nợ nào đã được ghi nhận và có khôi phục hạn mức theo hợp đồng không?
- Hạn mức quay vòng và không quay vòng có được xử lý khác nhau không?
- Tiểu hạn mức và giới hạn nhóm có bị vượt dù tổng khách hàng còn khả dụng không?
- Tỷ giá quy đổi cam kết ngoại tệ có đúng ngày/nguồn không?
- Có khoản đặt chỗ trùng do retry không?
- Có hai giao dịch độc lập bị gộp nhầm không?
- Cam kết hết hạn có còn thời hạn claim hoặc nghĩa vụ chưa giải quyết không?

### Bảng cầu nối hạn mức

Mỗi hạn mức nên có bảng cầu nối tối thiểu:

| Thành phần | Giá trị | Bằng chứng |
|---|---:|---|
| Hạn mức có hiệu lực | 10.000.000.000 VND | Quyết định phê duyệt |
| Dư nợ vay đã ghi sổ | 3.000.000.000 VND | Sổ cái cho vay |
| Lệnh giải ngân đặt chỗ | 700.000.000 VND | Danh sách reservation |
| Bảo lãnh còn hiệu lực | 1.500.000.000 VND | Sổ cam kết/bảo lãnh |
| LC chưa thanh toán | 1.000.000.000 VND | Sổ LC/clearing |
| Thấu chi đã sử dụng | 300.000.000 VND | Sổ tài khoản |
| Tổng mức sử dụng | 6.500.000.000 VND | Tổng hợp theo quy tắc |
| Hạn mức còn lại | 3.500.000.000 VND | Hạn mức có hiệu lực trừ mức sử dụng |

Nếu có khoản sử dụng bằng ngoại tệ hoặc hệ số nội bộ khác, bảng phải lưu cả số tiền danh nghĩa, tỷ giá, giá trị quy đổi và quy tắc tính.

## 20. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| LIM-01 | Phê duyệt hạn mức mới | Lưu khách hàng/nhóm, sản phẩm, số tiền, loại tiền, thời hạn, mục đích và điều kiện |
| LIM-02 | Hạn mức được duyệt nhưng chưa có hiệu lực | Không cho sử dụng phần chưa hoàn tất điều kiện |
| LIM-03 | Tính hạn mức đã dùng | Bao gồm đúng dư nợ, cam kết và khoản đặt chỗ theo chính sách |
| LIM-04 | Tính phần còn lại | Hạn mức có hiệu lực trừ mức sử dụng; không chỉ trừ dư nợ nếu có cam kết |
| LIM-05 | Hạn mức tổng và tiểu hạn mức | Giao dịch phải thỏa cả giới hạn tổng và giới hạn sản phẩm |
| LIM-06 | Nhiều sản phẩm cùng dùng hạn mức tổng | Tổng mức sử dụng không vượt hạn mức tổng |
| LIM-07 | Hạn mức quay vòng | Gốc thu được khôi phục khả dụng khi đã hạch toán và đủ điều kiện |
| LIM-08 | Hạn mức không quay vòng | Thu gốc giảm dư nợ nhưng không tự khôi phục quyền giải ngân |
| LIM-09 | Giải ngân từ cam kết chưa sử dụng | Chuyển phần cam kết/đặt chỗ thành dư nợ, không tính hai lần |
| LIM-10 | Cam kết chưa giải ngân | Chiếm dụng hạn mức theo trạng thái và quy tắc đã cấu hình |
| LIM-11 | Bảo lãnh/LC phát hành | Tăng mức sử dụng theo giá trị danh nghĩa/quy tắc nội bộ |
| LIM-12 | CCF phục vụ báo cáo rủi ro | Tách giá trị phơi nhiễm quy đổi khỏi mức sử dụng hạn mức nội bộ |
| LIM-13 | Bảo lãnh/LC hết hạn | Chỉ giải phóng khi hết cả nghĩa vụ và thời hạn claim theo điều kiện |
| LIM-14 | Thấu chi | Tính phần đã sử dụng theo số dư âm; tiền vào làm giảm mức sử dụng theo quy tắc |
| LIM-15 | Thẻ tín dụng | Tính dư nợ và hold còn hiệu lực; posting không giữ hold và cộng dư nợ hai lần |
| LIM-16 | Hạn mức đa tiền tệ | Quy đổi theo đúng tỷ giá/nguồn/thời điểm và giữ số tiền danh nghĩa |
| LIM-17 | Hạn mức nhóm khách hàng | Tổng sử dụng các thành viên không vượt giới hạn nhóm |
| LIM-18 | Giới hạn tập trung/ngành/sản phẩm | Kiểm tra tất cả giới hạn ràng buộc giao dịch |
| LIM-19 | Đặt chỗ hạn mức | Mỗi lệnh được duyệt chỉ tạo một reservation; có thời điểm và điều kiện giải phóng |
| LIM-20 | Hủy lệnh chưa thực hiện | Giải phóng đúng phần đặt chỗ khi có xác nhận hủy |
| LIM-21 | Thu nợ gốc | Giảm dư nợ đúng số tiền gốc; tách lãi/phí |
| LIM-22 | Giảm hạn mức dưới mức sử dụng | Hiển thị phần vượt, chặn sử dụng mới và không xóa dư nợ/cam kết |
| LIM-23 | Thay đổi/gia hạn hạn mức | Có phê duyệt đúng thẩm quyền và lưu lịch sử hiệu lực |
| LIM-24 | Một lệnh sử dụng hạn mức bị gửi lại | Trả trạng thái gốc; không đặt chỗ, ghi nợ hoặc phát hành cam kết lần hai |
| LIM-25 | Hai giao dịch độc lập | Có mã/chứng từ/phê duyệt riêng; tính mức sử dụng riêng |
| LIM-26 | Nhiều yêu cầu đồng thời | Không chấp thuận tổng yêu cầu vượt phần khả dụng |
| LIM-27 | Đối soát cuối ngày | Quyết định, dư nợ, cam kết, đặt chỗ, journal và phần còn lại khớp hoặc có ngoại lệ |
| LIM-28 | Tải cao/timeout | P95/P99 đạt SLA; retry không tạo mức sử dụng trùng; giao dịch chưa rõ có người phụ trách |
| LIM-29 | Đóng hạn mức | Không đóng hoàn toàn khi còn dư nợ, cam kết hoặc thời hạn claim |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — hạn mức tổng có nhiều loại sử dụng**

- Hạn mức tổng 10 tỷ VND.
- Dư nợ vay 3 tỷ; lệnh giải ngân đặt chỗ 700 triệu; bảo lãnh 1,5 tỷ; LC 1 tỷ; thấu chi đã dùng 300 triệu.
- Kết quả đạt: mức sử dụng 6,5 tỷ; phần còn lại 3,5 tỷ; từng sản phẩm vẫn phải kiểm tra tiểu hạn mức riêng.

**Tình huống 2 — quay vòng và không quay vòng**

- Hạn mức 5 tỷ; đã giải ngân 3,2 tỷ; trả gốc 500 triệu.
- Kết quả đạt: dư nợ còn 2,7 tỷ. Với hạn mức quay vòng, khả dụng có thể là 2,3 tỷ; với hạn mức không quay vòng, 500 triệu đã trả không tự khôi phục quyền giải ngân.

**Tình huống 3 — cam kết chuyển thành dư nợ**

- Cam kết cho vay chưa giải ngân 2 tỷ; giải ngân đợt đầu 800 triệu.
- Kết quả đạt: cam kết còn 1,2 tỷ, dư nợ 800 triệu, tổng mức sử dụng vẫn 2 tỷ.

**Tình huống 4 — hạn mức ngoại tệ**

- Hạn mức 10 tỷ VND; dư nợ VND 3 tỷ; cam kết 100.000 USD.
- Kết quả đạt: ở tỷ giá 25.000, mức sử dụng 5,5 tỷ và còn 4,5 tỷ; ở tỷ giá 26.000, mức sử dụng 5,6 tỷ và còn 4,4 tỷ.

**Tình huống 5 — retry cùng lệnh**

- DRAW-001 trị giá 1 tỷ đã đặt chỗ/ghi nhận; khách hàng gửi lại do timeout cùng mã và khóa.
- Kết quả đạt: trả trạng thái lệnh gốc; mức sử dụng không tăng thêm.

**Tình huống 6 — hai yêu cầu độc lập đồng thời**

- Khả dụng 3 tỷ; DRAW-A yêu cầu 2 tỷ và DRAW-B yêu cầu 1,5 tỷ, có hai chứng từ riêng.
- Kết quả đạt: tổng yêu cầu 3,5 tỷ không được cùng chấp thuận; sau khi đặt chỗ 2 tỷ cho DRAW-A, DRAW-B chỉ còn tối đa 1 tỷ nếu được phép giải ngân một phần và phê duyệt phù hợp.

## 21. Checklist rà soát hạn mức

Khi kiểm tra một giao dịch sử dụng hạn mức, cần xác nhận:

1. Hạn mức thuộc khách hàng hay nhóm khách hàng nào?
2. Hạn mức đã được phê duyệt và có hiệu lực chưa?
3. Sản phẩm, loại tiền, mục đích và thời hạn có nằm trong phạm vi không?
4. Hạn mức tổng và tiểu hạn mức còn bao nhiêu?
5. Dư nợ đã ghi sổ là bao nhiêu?
6. Cam kết chưa giải ngân/bảo lãnh/LC/thẻ/thấu chi nào đang chiếm dụng?
7. Có khoản đặt chỗ cho lệnh đang chờ không?
8. Sản phẩm quay vòng hay không quay vòng?
9. Khoản thu nợ đã được hạch toán và có khôi phục hạn mức không?
10. Cam kết đã hủy/hết hạn có còn thời hạn claim hoặc nghĩa vụ chưa xử lý không?
11. Tỷ giá và thời điểm quy đổi ngoại tệ có đúng chính sách không?
12. Giới hạn nhóm, ngành, quốc gia và tài sản bảo đảm có còn đủ không?
13. Người lập/người duyệt có đúng quyền và hạn mức phê duyệt không?
14. Giao dịch có phải retry cùng lệnh hay là nghĩa vụ độc lập?
15. Có yêu cầu đồng thời nào đang sử dụng cùng phần hạn mức không?
16. Sau giải ngân/phát hành/thu nợ, dư nợ, cam kết, đặt chỗ và phần còn lại có khớp không?
17. Nếu timeout, đã tra cứu journal và trạng thái đối tác trước khi gửi lại chưa?
18. Hồ sơ ngoại lệ có mã tham chiếu, người phụ trách và thời hạn xử lý không?

Một hạn mức được quản lý đúng khi ngân hàng xác định được **số tiền được phê duyệt và có hiệu lực, phần đã giải ngân, phần cam kết/đặt chỗ còn chiếm dụng, quy tắc quay vòng, các tiểu hạn mức và giới hạn nhóm, cùng số tiền thực sự còn khả dụng**. Mọi sự kiện giải ngân, thu nợ, phát hành, hủy và hết hạn phải cập nhật mức sử dụng đúng một lần; retry không tạo thêm mức sử dụng, còn hai nghĩa vụ độc lập hợp lệ phải được tính riêng.
