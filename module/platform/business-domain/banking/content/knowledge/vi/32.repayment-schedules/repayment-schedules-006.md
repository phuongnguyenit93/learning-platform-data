# Khoản giải ngân bổ sung ảnh hưởng đến lịch đang áp dụng

Khi một khoản vay đã phát sinh dư nợ và đang có lịch trả nợ, khách hàng có thể được giải ngân bổ sung trong cùng hợp đồng hoặc hạn mức. Khoản giải ngân mới làm tăng dư nợ gốc tại ngày giá trị thực tế, phát sinh lãi theo thời gian sử dụng vốn và có thể làm thay đổi số tiền phải trả ở các kỳ còn lại. Mức thay đổi phụ thuộc vào điều khoản khoản vay: theo dõi lịch riêng cho từng lần rút, cộng khoản rút mới vào lịch chung, tính lại số tiền trả định kỳ hoặc điều chỉnh kỳ hạn.

Ngân hàng không được tự động viết lại toàn bộ lịch trả nợ chỉ vì có thêm một lần giải ngân. Phải xác định trước hợp đồng cho phép cấu trúc nào, ngày nào khoản rút mới có hiệu lực, phần gốc nào còn lại của khoản vay cũ, số kỳ chưa đến hạn, ngày đáo hạn cuối cùng và cấp nào được quyền phê duyệt thay đổi. Các kỳ đã thanh toán phải giữ nguyên lịch sử; lịch mới chỉ áp dụng cho các nghĩa vụ tương lai theo ngày hiệu lực đã thỏa thuận.

Bài này tập trung vào tác động của khoản giải ngân bổ sung lên lịch trả nợ đang áp dụng: điều kiện rút thêm, cách lập lịch riêng hoặc lịch hợp nhất, cách tính lại gốc/lãi, kỳ trả gần nhất, ngày đáo hạn, bút toán dư nợ, thông báo khách hàng, retry và đối soát. Mọi con số và cấu trúc trong ví dụ là giả định học tập; hợp đồng tín dụng, khế ước nhận nợ và chính sách sản phẩm là căn cứ quyết định thực tế.

## 1. Khoản giải ngân bổ sung là gì?

Khoản giải ngân bổ sung là số tiền được ngân hàng cung cấp thêm sau lần giải ngân trước, trong phạm vi hợp đồng/hạn mức còn hiệu lực và còn đủ điều kiện. Khoản này có thể là:

- Lần rút tiếp theo của một hạn mức tín dụng quay vòng.
- Đợt tiếp theo trong hợp đồng vay giải ngân theo tiến độ.
- Phần giải ngân còn lại của một khoản vay đã được phê duyệt nhưng chưa rút hết.
- Khoản bổ sung theo phụ lục/hợp đồng sửa đổi đã được phê duyệt.

Khoản giải ngân bổ sung làm phát sinh dư nợ mới khi tiền thực sự được giải ngân theo hợp đồng. Việc khách hàng gửi yêu cầu, ngân hàng phê duyệt hoặc giữ chỗ hạn mức chưa tự làm tăng dư nợ gốc đã giải ngân.

Phải phân biệt khoản giải ngân bổ sung hợp lệ với:

- Retry cùng một yêu cầu giải ngân do timeout hoặc không nhận được phản hồi.
- Hai yêu cầu giải ngân độc lập, mỗi yêu cầu có chỉ thị và mục đích riêng.
- Tăng hạn mức tín dụng chưa giải ngân.
- Điều chỉnh lịch trả nợ nhưng không cấp thêm tiền.
- Khoản tiền hoàn trả/đảo giao dịch trước đó.

Những sự kiện này có thể tạo trạng thái và tác động khác nhau đến dư nợ, hạn mức và lịch trả nợ.

## 2. Các cấu trúc lịch có thể áp dụng

Hợp đồng cần chỉ rõ khoản giải ngân bổ sung được xử lý theo cấu trúc nào:

| Cấu trúc | Cách xử lý | Tác động đến lịch đang áp dụng |
|---|---|---|
| Lịch riêng cho từng drawdown | Mỗi lần rút có lịch gốc/lãi, ngày đáo hạn và mã khoản vay con riêng. | Lịch cũ giữ nguyên; lịch mới được tạo cho khoản rút bổ sung. |
| Lịch chung, cộng thêm khoản rút | Khoản rút mới được thêm vào các kỳ còn lại theo quy tắc đã thỏa thuận. | Các kỳ tương lai có thể tăng số tiền gốc/lãi; kỳ đã thanh toán không đổi. |
| Tính lại khoản trả định kỳ | Tổng dư nợ sau giải ngân được tính lại trên số kỳ còn lại và lãi suất áp dụng. | Số tiền trả định kỳ thay đổi; ngày đáo hạn có thể giữ nguyên. |
| Giữ số tiền trả, điều chỉnh kỳ hạn | Số tiền trả định kỳ giữ nguyên; khoản rút bổ sung được phân bổ vào các kỳ và có thể kéo dài thời hạn. | Ngày đáo hạn thay đổi; cần phê duyệt và thỏa thuận nếu vượt lịch ban đầu. |
| Giữ lịch gốc, khoản mới trả cuối kỳ | Khoản giải ngân bổ sung được theo dõi riêng và trả theo một khoản gốc cuối kỳ hoặc lịch riêng. | Lịch cũ không đổi; nghĩa vụ bổ sung có ngày trả riêng. |
| Cơ cấu/sửa đổi khoản vay | Ngân hàng và khách hàng sửa đổi lịch, kỳ hạn, lãi suất hoặc điều kiện theo phê duyệt. | Lịch mới thay thế lịch cũ từ ngày hiệu lực; lịch cũ vẫn được lưu để truy vết. |

Không tự chọn cấu trúc theo khả năng hệ thống. Nếu hợp đồng không cho phép giải ngân thêm hoặc không quy định cách xử lý lịch, phải làm rõ và phê duyệt sửa đổi trước khi cấp tiền.

## 3. Những dữ kiện phải kiểm tra trước khi giải ngân bổ sung

Trước khi chấp thuận lần rút mới, ngân hàng cần xác định:

1. Hợp đồng/hạn mức còn hiệu lực và còn trong thời gian được rút vốn không.
2. Tổng số tiền đã giải ngân, đã giữ chỗ và phần cam kết chưa sử dụng.
3. Khoản giải ngân mới có nằm trong số tiền và mục đích được phê duyệt không.
4. Khách hàng còn đáp ứng điều kiện tiên quyết và điều kiện duy trì không.
5. Có khoản gốc/lãi quá hạn, sự kiện vi phạm hoặc điều kiện dừng giải ngân không.
6. Tài sản bảo đảm còn đủ giá trị và phạm vi bảo đảm có bao gồm khoản rút mới không.
7. Người thụ hưởng, chứng từ và mục đích thanh toán có hợp lệ không.
8. Lãi suất, phí và ngày giá trị áp dụng cho khoản rút mới.
9. Cấu trúc lịch trả nợ cho khoản rút bổ sung đã được hợp đồng quy định chưa.
10. Số tiền và kỳ hạn mới có vượt thẩm quyền hoặc giới hạn tập trung tín dụng không.
11. Việc thay đổi lịch có cần khách hàng chấp thuận, ký phụ lục hoặc ký khế ước mới không.
12. Hệ thống đã cập nhật lịch hiện tại và trạng thái các khoản thanh toán đang chờ chưa.

Nếu có khoản thanh toán đang pending hoặc giao dịch giải ngân trước chưa rõ kết quả, phải đối soát trước khi xác định số dư và phần hạn mức còn được sử dụng. Không cấp thêm dựa trên số liệu chưa xác nhận.

## 4. Phân biệt phê duyệt bổ sung, giữ chỗ và giải ngân thực tế

| Trạng thái | Ý nghĩa | Tác động đến dư nợ gốc | Tác động đến lịch |
|---|---|---|---|
| Yêu cầu giải ngân | Khách hàng đề nghị rút thêm tiền. | Chưa tăng. | Chưa sửa lịch; có thể tạo bản dự kiến. |
| Được phê duyệt | Cấp có thẩm quyền chấp thuận số tiền/điều kiện. | Chưa tăng nếu chưa giải ngân. | Có thể tính trước lịch dự kiến, chưa phải lịch nghĩa vụ thực tế. |
| Đã giữ chỗ hạn mức | Phần cam kết được dành cho yêu cầu đó. | Chưa tăng dư nợ gốc. | Lịch chính thức chưa tăng nếu tiền chưa được cung cấp. |
| Đã giải ngân | Tiền đã được cung cấp/chuyển theo hợp đồng và có ngày giá trị. | Tăng theo số tiền thực giải ngân. | Tạo hoặc cập nhật lịch theo cấu trúc hợp đồng. |
| Bị từ chối/hủy | Yêu cầu không tiếp tục. | Không tăng; giải phóng phần giữ chỗ nếu có. | Không tạo kỳ trả mới; lịch cũ giữ nguyên. |
| Chưa rõ kết quả | Chưa xác định đã giải ngân hay chưa. | Không tự tăng hoặc giảm lần nữa; phải tra cứu sổ và thanh toán. | Giữ trạng thái chờ đối soát; không tạo drawdown thay thế. |

Một lịch dự kiến sau phê duyệt không phải lịch thanh toán có hiệu lực nếu điều kiện giải ngân chưa hoàn tất. Khi giải ngân thực tế có số tiền hoặc ngày giá trị khác dự kiến, phải cập nhật lịch theo hợp đồng và lưu phiên bản.

## 5. Tình huống thực hành: giải ngân bổ sung vào khoản vay đang trả đều gốc

Công ty Minh Phát vay Ngân hàng A 600.000.000 VND ngày 01/01/2027 để mua thiết bị. Hợp đồng giả định quy định trả gốc đều trong 12 kỳ hàng tháng, từ ngày 31/01/2027 đến 31/12/2027; mỗi kỳ trả 50.000.000 VND gốc. Lãi suất 9%/năm, Actual/365 Fixed. Sau khi thanh toán ba kỳ đầu, khách hàng được chấp thuận giải ngân bổ sung 240.000.000 VND vào ngày giá trị 01/04/2027.

| Dữ kiện | Giá trị giả định |
|---|---|
| Bên vay | Công ty Minh Phát |
| Mã hợp đồng | LN-2027-0600 |
| Khoản giải ngân ban đầu | 600.000.000 VND |
| Ngày giá trị giải ngân ban đầu | 01/01/2027 |
| Phương thức trả gốc ban đầu | Gốc đều 12 kỳ |
| Gốc mỗi kỳ ban đầu | 50.000.000 VND |
| Lịch trả | Ngày cuối mỗi tháng, từ 31/01 đến 31/12/2027 |
| Lãi suất giả định | 9%/năm |
| Quy ước tính lãi | Actual/365 Fixed |
| Ba kỳ đã trả | 31/01, 28/02 và 31/03/2027 |
| Dư nợ sau kỳ 31/03 | 450.000.000 VND |
| Giải ngân bổ sung | 240.000.000 VND |
| Ngày giá trị khoản bổ sung | 01/04/2027 |
| Số kỳ còn lại | 9 kỳ, từ 30/04 đến 31/12/2027 |

Để minh họa cách tính lại lịch chung, giả định hợp đồng cho phép cộng dư nợ bổ sung vào lịch còn lại và phân bổ đều gốc trên chín kỳ chưa đến hạn. Các kỳ đã trả không bị thay đổi.

## 6. Xác định dư nợ trước và sau khoản giải ngân bổ sung

Sau ba kỳ trả gốc:

| Sự kiện | Dư nợ đầu kỳ | Gốc đã trả | Dư nợ sau sự kiện |
|---|---:|---:|---:|
| Giải ngân ban đầu | 0 VND | 0 VND | 600.000.000 VND |
| Kỳ 31/01 | 600.000.000 VND | 50.000.000 VND | 550.000.000 VND |
| Kỳ 28/02 | 550.000.000 VND | 50.000.000 VND | 500.000.000 VND |
| Kỳ 31/03 | 500.000.000 VND | 50.000.000 VND | 450.000.000 VND |

Ngày 01/04/2027, khoản giải ngân bổ sung 240.000.000 VND được ghi nhận:

\[
\text{Dư nợ sau giải ngân bổ sung}
= 450.000.000 + 240.000.000
= 690.000.000\text{ VND}
\]

Số dư gốc tăng 240.000.000 VND tại ngày giá trị 01/04. Ba kỳ trả đã hoàn tất vẫn giữ nguyên số gốc 50.000.000 VND/kỳ và trạng thái đã thanh toán.

## 7. Phương án A: giữ lịch cũ và tạo lịch riêng cho khoản bổ sung

Nếu hợp đồng cho phép theo dõi từng drawdown riêng:

- Khoản vay ban đầu tiếp tục với dư nợ 450.000.000 VND và chín kỳ gốc còn lại, mỗi kỳ 50.000.000 VND.
- Khoản giải ngân bổ sung 240.000.000 VND có mã drawdown riêng.
- Lịch khoản bổ sung được lập theo kỳ hạn riêng được phê duyệt.
- Nếu khoản bổ sung cũng trả gốc đều trong chín kỳ từ 30/04 đến 31/12, phần gốc mỗi kỳ là 26.666.666 VND trong tám kỳ đầu và 26.666.672 VND ở kỳ cuối để tổng đúng 240.000.000 VND.
- Tổng số gốc phải trả mỗi kỳ là tổng nghĩa vụ của hai lịch.

| Kỳ | Gốc khoản ban đầu | Gốc khoản bổ sung | Tổng gốc đến hạn |
|---|---:|---:|---:|
| 30/04/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 31/05/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 30/06/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 31/07/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 31/08/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 30/09/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 31/10/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 30/11/2027 | 50.000.000 | 26.666.666 | 76.666.666 |
| 31/12/2027 | 50.000.000 | 26.666.672 | 76.666.672 |

Lịch cũ không bị sửa; lịch mới gắn với drawdown mới. Khi thu nợ, ngân hàng phải phân bổ đúng phần gốc của từng khoản và tính lãi theo dư nợ riêng của từng drawdown.

## 8. Phương án B: hợp nhất dư nợ và tính lại lịch chung

Nếu hợp đồng cho phép hợp nhất phần dư nợ còn lại với khoản bổ sung, tổng gốc sau giải ngân là 690.000.000 VND. Chia đều cho chín kỳ còn lại:

\[
\text{Gốc mỗi kỳ bình quân}
= \frac{690.000.000}{9}
= 76.666.666,67\text{ VND}
\]

Do đơn vị tiền thanh toán là VND nguyên, ngân hàng có thể thu 76.666.667 VND trong tám kỳ đầu và điều chỉnh kỳ cuối thành 76.666.664 VND, theo quy tắc làm tròn được quy định. Tổng gốc thu đúng 690.000.000 VND.

| Kỳ | Gốc đầu kỳ | Gốc đến hạn | Gốc cuối kỳ |
|---|---:|---:|---:|
| 30/04/2027 | 690.000.000 | 76.666.667 | 613.333.333 |
| 31/05/2027 | 613.333.333 | 76.666.667 | 536.666.666 |
| 30/06/2027 | 536.666.666 | 76.666.667 | 459.999.999 |
| 31/07/2027 | 459.999.999 | 76.666.667 | 383.333.332 |
| 31/08/2027 | 383.333.332 | 76.666.667 | 306.666.665 |
| 30/09/2027 | 306.666.665 | 76.666.667 | 229.999.998 |
| 31/10/2027 | 229.999.998 | 76.666.667 | 153.333.331 |
| 30/11/2027 | 153.333.331 | 76.666.667 | 76.666.664 |
| 31/12/2027 | 76.666.664 | 76.666.664 | 0 |

Đây là một cách phân bổ minh họa. Ngân hàng chỉ được áp dụng nếu hợp đồng cho phép hoặc khách hàng đã chấp thuận sửa đổi. Nếu hợp đồng yêu cầu lịch riêng, không được tự hợp nhất hai khoản chỉ để đơn giản hóa hệ thống.

## 9. Tác động đến tiền lãi của kỳ gần nhất

Giả định:

- Dư nợ cũ 450.000.000 VND tồn tại từ đầu ngày 01/04/2027.
- Khoản bổ sung 240.000.000 VND có ngày giá trị 01/04/2027.
- Lãi suất 9%/năm.
- Kỳ tính lãi từ 01/04 đến 01/05/2027, khoảng \([01/04, 01/05)\), có 30 ngày.
- Cơ sở Actual/365 Fixed.

Lãi kỳ trên dư nợ cũ:

\[
450.000.000 \times 9\% \times \frac{30}{365}
\approx 3.328.767\text{ VND}
\]

Lãi kỳ trên khoản giải ngân bổ sung:

\[
240.000.000 \times 9\% \times \frac{30}{365}
\approx 1.775.342\text{ VND}
\]

Tổng lãi trước khi áp dụng quy tắc làm tròn:

\[
690.000.000 \times 9\% \times \frac{30}{365}
\approx 5.104.110\text{ VND}
\]

Con số tổng được tính trên số lãi chưa làm tròn của toàn bộ dư nợ rồi làm tròn một lần. Nếu sản phẩm làm tròn riêng theo từng drawdown, tổng số có thể chênh 1 VND; phải áp dụng nhất quán chính sách làm tròn đã công bố.

Nếu chỉ tính lãi trên dư nợ cũ, ngân hàng sẽ bỏ sót lãi của 240.000.000 VND đã giải ngân bổ sung. Nếu tính lãi trên 690.000.000 VND trước ngày giá trị 01/04, ngân hàng sẽ thu lãi trước thời điểm khoản tiền mới có hiệu lực. Mỗi drawdown phải bắt đầu tính lãi từ đúng ngày giá trị.

Nếu ngày giải ngân bổ sung là 15/04 thay vì 01/04, phần 240.000.000 VND chỉ tính lãi từ 15/04 theo quy ước ngày trong hợp đồng; không tính trọn tháng trên phần này. Phần dư nợ cũ vẫn tính lãi từ đầu kỳ theo số dư của nó.

## 10. Ảnh hưởng đến số tiền kỳ trả và khả năng trả nợ

Trong phương án hợp nhất, kỳ 30/04 có:

| Thành phần | Trước giải ngân bổ sung | Sau giải ngân bổ sung |
|---|---:|---:|
| Gốc đến hạn | 50.000.000 VND | 76.666.667 VND |
| Lãi kỳ minh họa | 3.328.767 VND | 5.104.110 VND |
| Tổng gốc và lãi | 53.328.767 VND | 81.770.777 VND |

Khoản giải ngân bổ sung làm tăng nghĩa vụ thanh toán kỳ gần nhất khoảng 28.442.010 VND trong ví dụ. Trước khi giải ngân, ngân hàng phải kiểm tra nguồn trả nợ và khả năng đáp ứng khoản trả mới. Nếu khách hàng không đủ dòng tiền, cần điều chỉnh số tiền/tenor hoặc từ chối giải ngân; không tự giảm kỳ trả mà không có phê duyệt.

Nếu sản phẩm dùng phương thức trả góp đều (annuity), số tiền kỳ có thể được tính lại từ dư nợ sau giải ngân, lãi suất và số kỳ còn lại. Nếu hợp đồng giữ nguyên số tiền trả định kỳ, khoản giải ngân mới có thể kéo dài kỳ hạn hoặc tạo khoản thanh toán cuối kỳ lớn hơn. Cả hai đều là thay đổi nghĩa vụ quan trọng, phải có căn cứ trong hợp đồng/phụ lục.

## 11. Phương thức trả góp đều và cách tính lại khoản trả

Với khoản vay trả góp đều theo tháng, số tiền trả định kỳ thường được xác định từ dư nợ, lãi suất kỳ và số kỳ còn lại theo công thức sản phẩm. Nếu giải ngân bổ sung và hợp đồng cho phép tính lại:

- Lấy dư nợ gốc còn lại trước giải ngân.
- Cộng số tiền giải ngân bổ sung tại ngày giá trị.
- Xác định lãi suất áp dụng và số kỳ còn lại.
- Xác định ngày trả đầu tiên sau ngày giải ngân và quy tắc lãi kỳ lẻ.
- Tính lại số tiền trả định kỳ theo công thức đã thỏa thuận.
- Đối chiếu số tiền mới với giới hạn khả năng trả nợ và điều kiện tín dụng.

Nếu lãi suất thay đổi cùng lúc với giải ngân bổ sung, phải xác định thứ tự/ngày hiệu lực của hai sự kiện. Không dùng lãi suất mới cho các ngày trước ngày hiệu lực. Nếu ngày giải ngân nằm giữa hai kỳ, lãi kỳ đầu có thể gồm phần lãi trên dư nợ cũ cho cả kỳ và phần lãi khoản mới cho số ngày sử dụng thực tế.

## 12. Khi lịch cũ được giữ nguyên

Hợp đồng có thể quy định khoản bổ sung có lịch riêng hoặc lịch trả gốc cuối kỳ, trong khi lịch ban đầu không đổi. Khi đó:

- Không thay số gốc đã đến hạn hoặc đã thanh toán của khoản cũ.
- Không thay ngày đáo hạn của khoản cũ.
- Khoản bổ sung có lịch trả và ngày đáo hạn riêng.
- Tổng nghĩa vụ khách hàng phải trả tại mỗi ngày là tổng các nghĩa vụ đến hạn của mọi drawdown.
- Báo cáo khoản vay phải hiển thị cả lịch từng drawdown và lịch tổng hợp.

Việc lịch cũ giữ nguyên không có nghĩa số tiền khách hàng phải trả mỗi tháng không đổi. Nếu khoản bổ sung có kỳ trả trùng với lịch cũ, tổng số tiền thu kỳ đó sẽ tăng.

## 13. Kỳ trả gần nhất và khoản trả đã được tạo trước khi giải ngân bổ sung

Một khoản giải ngân bổ sung có thể xảy ra gần ngày chốt kỳ hoặc ngày đến hạn. Ngân hàng phải xác định:

- Bảng lịch kỳ gần nhất đã được tạo/chốt hay chưa.
- Khoản bổ sung có ngày giá trị trước hay sau ngày chốt.
- Hợp đồng quy định khoản bổ sung có được tính vào kỳ đang mở hay kỳ kế tiếp.
- Phần lãi phát sinh trong kỳ lẻ có được thu cùng kỳ gần nhất hay chuyển kỳ.
- Gốc của khoản bổ sung bắt đầu trả từ kỳ nào.
- Có cần tạo lịch phụ hoặc thông báo điều chỉnh cho kỳ sắp đến hạn không.

Không sửa một kỳ đã thu hoặc đã quyết toán chỉ vì khoản bổ sung được giải ngân sau đó. Nếu khoản bổ sung có ngày giá trị hồi tố do điều chỉnh hợp lệ, phải tính lại phần bị ảnh hưởng, ghi nhận điều chỉnh có căn cứ và thông báo rõ cho khách hàng.

## 14. Thời hạn giải ngân bổ sung và ngày đáo hạn cuối cùng

Khoản bổ sung phải nằm trong thời hạn rút vốn và không làm vượt ngày đáo hạn cuối cùng nếu hợp đồng không cho phép. Trước khi giải ngân, kiểm tra:

- Ngày cuối được phép gửi/chấp nhận yêu cầu rút vốn.
- Kỳ hạn tối đa của drawdown mới.
- Ngày đáo hạn cuối cùng của hợp đồng/hạn mức.
- Số kỳ còn lại có đủ để phân bổ gốc và lãi không.
- Có cần gia hạn hợp đồng hoặc sửa đổi lịch không.
- Tài sản bảo đảm có tiếp tục bao phủ khoản bổ sung đến ngày đáo hạn mới không.

Nếu hợp đồng hết thời hạn rút vốn, khách hàng không được rút thêm chỉ vì còn dư nợ chưa trả hoặc lịch trả vẫn còn. Nếu muốn vay tiếp, phải gia hạn/tái cấp hoặc ký hợp đồng mới theo thẩm quyền. Hết thời hạn rút vốn không tự động xóa các kỳ trả nợ đã phát sinh.

## 15. Thay đổi lãi suất, phí và điều kiện bảo đảm

Khoản giải ngân bổ sung có thể:

- Áp dụng cùng lãi suất với dư nợ hiện tại.
- Áp dụng lãi suất riêng theo drawdown.
- Bắt đầu kỳ cố định lãi suất mới.
- Phát sinh phí rút vốn, phí cam kết hoặc phí sửa đổi.
- Yêu cầu bổ sung tài sản bảo đảm hoặc điều chỉnh tỷ lệ bảo đảm.

Hợp đồng phải nêu cách áp dụng. Nếu drawdown mới có lãi suất riêng, hệ thống cần theo dõi lãi riêng rồi cộng nghĩa vụ thu theo kỳ. Không gộp hai mức lãi suất thành một mức bình quân tùy ý nếu hợp đồng không quy định.

Nếu tài sản bảo đảm không bao gồm khoản giải ngân bổ sung, phải hoàn tất bổ sung phạm vi bảo đảm trước khi giải ngân nếu đây là điều kiện tiên quyết. Việc tăng dư nợ không tự mở rộng phạm vi bảo đảm chỉ vì tài sản đang liên kết với hợp đồng.

## 16. Bút toán khi giải ngân bổ sung

Việc cập nhật lịch trả nợ không tự tạo bút toán tiền. Bút toán dư nợ chỉ phát sinh khi khoản bổ sung thực sự được giải ngân.

Giả định ngày 01/04/2027, ngân hàng giải ngân bổ sung 240.000.000 VND vào tài khoản thanh toán của Minh Phát:

| Bút toán khái quát | Nợ | Có |
|---|---:|---:|
| Ghi nhận khoản cho vay bổ sung | Cho vay khách hàng – gốc: 240.000.000 | — |
| Ghi có tiền gửi khách hàng | — | Tiền gửi khách hàng: 240.000.000 |
| **Tổng** | **240.000.000** | **240.000.000** |

Sau bút toán, dư nợ gốc của hợp đồng tăng từ 450.000.000 lên 690.000.000 VND. Nếu tiền chuyển thẳng cho nhà cung cấp, tài khoản Có phải phản ánh đúng tài khoản thanh toán/clearing hoặc bên thụ hưởng, không mặc định ghi Có tài khoản tiền gửi khách hàng.

Phê duyệt hoặc giữ chỗ 240.000.000 VND chưa tạo bút toán tăng dư nợ gốc. Nếu khoản chuyển tiền thất bại và tiền chưa được cung cấp cho khách hàng/người thụ hưởng, phải xử lý theo trạng thái thanh toán và quy tắc ghi nhận; không để dư nợ tăng vĩnh viễn khi khoản giải ngân chưa hoàn tất.

## 17. Thu gốc và lãi sau khi lịch được cập nhật

Khi khách hàng trả tiền, ngân hàng phải phân bổ vào đúng nghĩa vụ theo hợp đồng và lịch mới:

- Khoản phải thu đến hạn của drawdown cũ.
- Khoản phải thu đến hạn của drawdown bổ sung.
- Lãi trong hạn, lãi quá hạn và phí hợp lệ.
- Gốc của từng drawdown hoặc gốc hợp nhất theo thứ tự phân bổ đã thỏa thuận.

Nếu lịch theo dõi riêng, một khoản thanh toán 82.000.000 VND có thể được phân bổ 50.000.000 VND vào gốc khoản cũ và 26.666.666 VND vào gốc khoản mới; phần còn lại 5.333.334 VND đủ thanh toán lãi kỳ minh họa khoảng 5.104.110 VND, còn 229.224 VND để thanh toán phí hợp lệ hoặc phân bổ tiếp theo thứ tự trong hợp đồng. Hệ thống phải lưu rõ số tiền và mã nghĩa vụ nhận từng phần.

Nếu lịch đã hợp nhất, khoản trả gốc được phân bổ theo lịch chung; vẫn cần truy ngược được phần gốc nào thuộc khoản vay ban đầu và phần nào thuộc khoản bổ sung nếu báo cáo quản trị hoặc hợp đồng yêu cầu.

Không dùng một khoản thu để giảm gốc ở cả lịch cũ và lịch mới. Một giao dịch thu phải có tổng số tiền phân bổ không vượt số tiền thực nhận.

## 18. Phân biệt retry cùng lệnh với hai lần giải ngân bổ sung hợp lệ

Khi khách hàng gửi yêu cầu giải ngân bổ sung, kết nối có thể timeout sau khi ngân hàng đã ghi nhận hoặc chuyển tiền. Ngân hàng phải tra cứu mã yêu cầu/drawdown gốc trước khi thực hiện lại.

| Tiêu chí | Retry cùng lệnh giải ngân | Hai lần giải ngân độc lập |
|---|---|---|
| Mã yêu cầu | Cùng mã gốc hoặc định danh idempotency. | Hai mã yêu cầu riêng. |
| Chỉ thị khách hàng | Một chỉ thị được gửi lại. | Hai chỉ thị có xác nhận riêng. |
| Chứng từ | Cùng bộ chứng từ/nhu cầu gốc. | Có thể có chứng từ và nhu cầu riêng. |
| Giữ chỗ hạn mức | Chỉ giữ một lần cho yêu cầu gốc. | Mỗi lần giữ chỗ phần hạn mức riêng. |
| Bút toán dư nợ | Tối đa một lần cho khoản giải ngân gốc. | Mỗi khoản phát sinh dư nợ một lần khi thực giải ngân. |
| Lịch trả nợ | Không tạo lịch mới lần hai. | Tạo/cập nhật lịch theo cấu trúc đã thỏa thuận cho từng khoản. |
| Kết quả | Trả trạng thái giao dịch gốc. | Hai khoản có mã, ngày giá trị và lịch theo dõi riêng. |

Ví dụ, yêu cầu DD-002 trị giá 240.000.000 VND đã giải ngân thành công nhưng phản hồi cho khách hàng bị timeout. Khách hàng gửi lại DD-002: ngân hàng phải trả trạng thái và biên nhận gốc, không tăng dư nợ thêm 240 triệu VND. Nếu khách hàng có yêu cầu DD-003 độc lập trị giá 100.000.000 VND, ngân hàng kiểm tra hạn mức, điều kiện và phê duyệt riêng trước khi giải ngân.

Hai lệnh khác mã nhưng cùng hóa đơn/nhà cung cấp và cùng nghĩa vụ thanh toán có thể là thanh toán trùng. Ngược lại, hai lệnh cùng ngày và cùng tài khoản nhận vẫn có thể là hai khoản hợp lệ nếu có hai chỉ thị và nghĩa vụ riêng. Cần đối chiếu mã drawdown, chứng từ, người thụ hưởng, bút toán và trạng thái clearing.

## 19. Xử lý timeout khi lịch và dư nợ chưa rõ

Timeout có thể xảy ra sau khi nhận yêu cầu, phê duyệt, giữ chỗ, ghi nhận dư nợ, chuyển tiền hoặc cập nhật lịch. Không được coi timeout là thất bại.

Quy trình đối soát:

1. Tra cứu mã hợp đồng, mã yêu cầu và mã drawdown.
2. Kiểm tra trạng thái phê duyệt, điều kiện và khoản giữ chỗ.
3. Kiểm tra bút toán ghi Nợ khoản cho vay và số dư gốc hiện tại.
4. Kiểm tra mã lệnh chuyển tiền, tài khoản thụ hưởng và trạng thái ngân hàng nhận.
5. Kiểm tra tiền có bị trả về, đảo hoặc đang treo ở clearing không.
6. Kiểm tra ngày giá trị thực tế và số tiền đã được cung cấp.
7. Kiểm tra lịch trả nợ đã tạo/cập nhật phiên bản nào.
8. Đối chiếu tổng dư nợ, tổng gốc phải trả và phần cam kết chưa sử dụng.
9. Trả lại trạng thái gốc nếu giao dịch đã thành công; không tạo drawdown thay thế.
10. Chỉ tạo lịch mới hoặc điều chỉnh lịch khi có căn cứ giải ngân và điều khoản áp dụng.

Nếu tiền đã được ghi có cho khách hàng nhưng tác vụ cập nhật lịch bị lỗi, cần khôi phục/cập nhật lịch gắn với chính drawdown đã giải ngân. Không giải ngân lại để làm cho lịch được tạo. Nếu tiền chưa đến người thụ hưởng và đã được hoàn trả hợp lệ, xử lý bút toán đảo và trạng thái drawdown trước khi giải phóng hạn mức.

## 20. Tải cao, nhiều khoản bổ sung và độ trễ

Khi nhiều yêu cầu giải ngân bổ sung phát sinh cùng ngày, ngân hàng cần theo dõi mục tiêu độ trễ p95/p99 riêng cho kiểm tra hạn mức, xác minh điều kiện, ghi nhận drawdown, tính lại lịch, tạo nghĩa vụ đến hạn và thông báo khách hàng.

Các yêu cầu nghiệp vụ cần bảo đảm:

- Tổng dư nợ sau giải ngân không vượt hạn mức và số tiền được phê duyệt.
- Hai yêu cầu đồng thời không được cùng sử dụng một phần hạn mức chưa giữ chỗ.
- Mỗi khoản giải ngân bổ sung chỉ làm tăng dư nợ một lần.
- Ngày giá trị của khoản bổ sung được lưu và dùng nhất quán cho lãi/lịch.
- Lịch cũ và lịch mới có phiên bản, ngày hiệu lực và liên kết với drawdown.
- Các kỳ đã thanh toán không bị viết lại khi tạo lịch mới.
- Không tự động kéo dài ngày đáo hạn hoặc giảm số tiền kỳ nếu chưa có phê duyệt/thỏa thuận.
- Khoản trả đang pending không được tính như đã giảm dư nợ khi tính lịch bổ sung.
- Lịch tổng hợp phải khớp tổng lịch riêng của các drawdown.
- Lệnh retry không tạo thêm dư nợ, lịch hoặc khoản phải thu.
- Timeout giữ trạng thái chưa rõ để đối soát theo mã gốc.
- Báo cáo số dư, số kỳ còn lại, gốc/lãi đến hạn và tổng nghĩa vụ phải nhất quán giữa các kênh.

## 21. Đối soát cuối ngày sau giải ngân bổ sung

Đối chiếu ít nhất:

- Hạn mức/hợp đồng và số tiền còn được phép rút.
- Quyết định phê duyệt bổ sung và điều kiện giải ngân.
- Mã drawdown, số tiền, ngày giá trị và người thụ hưởng.
- Bút toán tăng dư nợ và bút toán Có tài khoản nhận/clearing.
- Tổng dư nợ trước và sau khoản bổ sung.
- Phần cam kết/giữ chỗ chưa giải ngân.
- Lịch cũ, lịch mới, phiên bản và ngày hiệu lực.
- Các kỳ đã thanh toán và kỳ tiếp theo đến hạn.
- Lãi phát sinh trên dư nợ cũ và khoản bổ sung.
- Số tiền gốc/lãi kỳ gần nhất và ngày đáo hạn cuối.
- Phí giải ngân, phí cam kết và phí sửa đổi.
- Giao dịch timeout, trả về, đảo hoặc chưa rõ kết quả.

Với tình huống Minh Phát:

| Chỉ tiêu | Trước bổ sung | Sau bổ sung |
|---|---:|---:|
| Dư nợ gốc | 450.000.000 VND | 690.000.000 VND |
| Gốc kỳ 30/04 theo phương án hợp nhất | 50.000.000 VND | 76.666.667 VND |
| Lãi kỳ 30/04 minh họa | 3.328.767 VND | 5.104.110 VND |
| Tổng gốc và lãi kỳ gần nhất | 53.328.767 VND | 81.770.777 VND |
| Số kỳ còn lại | 9 | 9 |
| Ngày đáo hạn cuối cùng | 31/12/2027 | 31/12/2027 nếu không sửa đổi |

Nếu hợp đồng dùng lịch riêng cho drawdown mới, bảng tổng hợp vẫn phải cho thấy tổng nghĩa vụ đến hạn của cả hai lịch. Nếu dùng lịch hợp nhất, số liệu phải khớp tổng gốc và lãi của từng phần dư nợ.

## 22. Ngoại lệ nghiệp vụ

| Tình huống | Cách xử lý |
|---|---|
| Hợp đồng không cho phép rút bổ sung | Không giải ngân; yêu cầu sửa đổi/phê duyệt hợp lệ hoặc hợp đồng mới. |
| Hết thời hạn rút vốn | Từ chối drawdown mới; không dùng lịch còn kỳ trả làm căn cứ mở quyền rút. |
| Còn dư nợ quá hạn | Kiểm tra điều kiện dừng giải ngân; chỉ tiếp tục nếu hợp đồng/chính sách và cấp có quyền cho phép. |
| Tài sản bảo đảm không bao gồm phần bổ sung | Hoàn tất bổ sung phạm vi bảo đảm nếu là điều kiện tiên quyết. |
| Khoản bổ sung vượt số tiền còn lại | Từ chối phần vượt hoặc trình tăng hạn mức trước khi giải ngân. |
| Giải ngân bổ sung giữa kỳ | Tính lãi từ ngày giá trị; xử lý kỳ lẻ theo hợp đồng. |
| Khoản bổ sung đến sau khi lịch kỳ gần nhất đã chốt | Không sửa kỳ đã quyết toán; áp dụng quy tắc kỳ hiện tại/kỳ tiếp theo và lưu điều chỉnh nếu cần. |
| Khách hàng muốn giữ nguyên số tiền trả | Kiểm tra khả năng kéo dài kỳ hạn hoặc tạo khoản trả cuối kỳ; cần phê duyệt/thỏa thuận. |
| Khách hàng muốn giữ nguyên ngày đáo hạn | Tính lại nghĩa vụ các kỳ còn lại; đánh giá khả năng trả nợ và phê duyệt. |
| Lãi suất drawdown mới khác khoản cũ | Theo dõi lãi riêng; không tự bình quân lãi suất. |
| Một khoản trả cũ đang pending | Đối soát ngày giá trị và phân bổ trước khi xác định dư nợ để lập lịch mới. |
| Một yêu cầu giải ngân bị timeout | Tra cứu mã gốc; không tạo lần giải ngân hoặc lịch thứ hai. |
| Hai yêu cầu cùng tài khoản nhận | Xác minh mã drawdown/chứng từ; xử lý riêng nếu là hai khoản độc lập. |
| Tiền đã chuyển nhưng lịch chưa cập nhật | Cập nhật lịch theo drawdown đã ghi nhận; không chuyển tiền lại. |
| Tiền bị trả về sau khi đã ghi nhận dư nợ | Đối soát và đảo bút toán theo ngày hiệu lực; tính lại lịch sau khi trạng thái được xác nhận. |
| Số tiền kỳ cuối lệch do làm tròn | Điều chỉnh kỳ cuối theo quy tắc đã công bố để tổng gốc bằng dư nợ phải thu. |

## 23. Tiêu chí nghiệm thu nghiệp vụ

| Trường hợp kiểm tra | Kết quả mong đợi |
|---|---|
| Khoản vay ban đầu 600 triệu, trả ba kỳ gốc 50 triệu | Dư nợ còn 450 triệu sau ngày 31/03. |
| Giải ngân bổ sung 240 triệu ngày giá trị 01/04 | Dư nợ tăng lên 690 triệu tại ngày giá trị; không tăng trước ngày đó. |
| Hợp đồng yêu cầu lịch riêng cho drawdown mới | Lịch cũ giữ nguyên; lịch mới có mã và kỳ hạn riêng; tổng nghĩa vụ được tổng hợp. |
| Hợp đồng cho phép hợp nhất và phân bổ đều 9 kỳ còn lại | Gốc bình quân khoảng 76.666.666,67 VND/kỳ; điều chỉnh kỳ cuối theo quy tắc làm tròn. |
| Ba kỳ trước ngày bổ sung đã thanh toán | Không sửa số tiền, ngày thanh toán hoặc trạng thái các kỳ đã đóng. |
| Khoản bổ sung có ngày giá trị 01/04 | Lãi trên 240 triệu bắt đầu từ ngày giá trị theo quy ước hợp đồng. |
| Khoản bổ sung được duyệt nhưng chưa giải ngân | Chưa tăng dư nợ; chưa tạo nghĩa vụ trả gốc chính thức. |
| Hợp đồng không cho phép kéo dài kỳ hạn | Không tự dời ngày đáo hạn; trình phê duyệt sửa đổi hoặc từ chối cấu trúc không phù hợp. |
| Kỳ gần nhất đã chốt trước ngày giải ngân bổ sung | Giữ nguyên kỳ đã chốt; xử lý kỳ mới theo điều khoản và ngày giá trị. |
| Một khoản trả cũ pending | Không tính như đã giảm dư nợ cho đến khi ngày giá trị/phân bổ được xác nhận. |
| Retry cùng mã drawdown sau timeout | Trả trạng thái gốc; không ghi tăng dư nợ, giữ chỗ hoặc tạo lịch lần hai. |
| Hai drawdown độc lập cùng tài khoản nhận | Có hai mã, hai chỉ thị, hai lần kiểm tra và hai trạng thái; tổng tiền không vượt hạn mức. |
| Lịch hợp nhất được tạo | Tổng gốc các kỳ tương lai bằng dư nợ sau giải ngân; tổng lịch khớp các khoản phải thu. |
| Đối soát cuối ngày | Dư nợ, ngày giá trị, lịch phiên bản, gốc/lãi đến hạn, tiền chuyển và phần cam kết còn lại khớp hoặc có sai lệch được truy nguyên. |

Khoản giải ngân bổ sung ảnh hưởng đúng đến lịch đang áp dụng khi ngân hàng chỉ ghi tăng dư nợ theo số tiền thực giải ngân và ngày giá trị hợp lệ, chọn đúng cấu trúc lịch theo hợp đồng, giữ nguyên lịch sử các kỳ đã thanh toán, tính lại gốc/lãi của các kỳ tương lai theo quy tắc được duyệt, và thông báo rõ nghĩa vụ mới cho khách hàng. Lịch riêng, lịch hợp nhất hay điều chỉnh kỳ hạn đều phải có căn cứ. Retry cùng yêu cầu không tạo khoản vay hoặc lịch thứ hai; hai lần giải ngân độc lập phải được theo dõi riêng và tổng hợp đúng vào nghĩa vụ của khách hàng.
