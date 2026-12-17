# Thực hành đối chiếu chuỗi ghi nợ, ghi có với dư nợ thấu chi

Tài khoản thanh toán được cấp thấu chi có thể chuyển từ số dư dương sang số dư âm khi khách hàng chi vượt số tiền gửi khả dụng trong phạm vi hạn mức đã được phê duyệt. Phần chi vượt không còn được tài trợ bằng tiền gửi của khách hàng mà hình thành dư nợ thấu chi đối với ngân hàng. Khi tiền ghi có về tài khoản, khoản tiền đó thường được phân bổ để giảm dư nợ thấu chi trước; chỉ phần còn lại sau khi dư nợ được thanh toán mới tạo số dư tiền gửi dương, theo điều khoản sản phẩm.

Bài thực hành này tập trung đối chiếu ba lớp số liệu: số dư tài khoản thanh toán, dư nợ gốc thấu chi và hạn mức còn khả dụng. Cần tách thêm lãi, phí, khoản giữ và giao dịch chưa rõ kết quả để tránh kết luận sai khi số dư tài khoản và sổ khoản vay không khớp.

## 1. Các số liệu phải phân biệt

| Chỉ tiêu | Ý nghĩa | Cách hiểu khi thấu chi |
|---|---|---|
| Số dư sổ tài khoản | Số dư đã ghi sổ của tài khoản thanh toán. | Có thể dương, bằng 0 hoặc âm nếu sản phẩm thể hiện thấu chi trực tiếp trên tài khoản. |
| Số dư khả dụng | Số tiền khách hàng có thể sử dụng sau khi trừ khoản phong tỏa, giữ chỗ và các khoản đang chờ theo quy tắc. | Có thể bao gồm phần thấu chi còn được phép sử dụng. |
| Hạn mức thấu chi được duyệt | Mức tối đa ngân hàng cho phép tài khoản chi vượt số dư tiền gửi theo hợp đồng. | Là giới hạn cấp tín dụng, không phải số tiền đã giải ngân. |
| Dư nợ gốc thấu chi | Phần tiền ngân hàng đã tài trợ do tài khoản chi vượt số dư tiền gửi. | Tăng khi giao dịch ghi nợ làm tài khoản vượt qua 0; giảm khi tiền ghi có được phân bổ trả gốc. |
| Hạn mức đã sử dụng | Phần hạn mức đã chuyển thành dư nợ hoặc đã được giữ cho giao dịch theo chính sách. | Có thể gồm dư nợ gốc và khoản cấp phép/giải ngân đang chờ được tính vào hạn mức. |
| Hạn mức còn khả dụng | Phần hạn mức chưa sử dụng và còn đủ điều kiện rút. | Hạn mức hiệu lực trừ phần đã sử dụng và các khoản giữ được tính vào hạn mức. |
| Lãi thấu chi phải trả | Lãi phát sinh trên dư nợ theo lãi suất, số ngày và quy tắc tính lãi. | Theo dõi riêng với gốc, trừ khi hợp đồng cho phép vốn hóa. |
| Phí và khoản thu khác | Phí quản lý, phí giao dịch, phí vượt hạn mức nếu hợp đồng/quy định cho phép. | Phải xác định thu từ tài khoản hay cộng vào nghĩa vụ nợ; không tự gộp vào gốc. |

Không đồng nhất số dư âm của tài khoản với toàn bộ nghĩa vụ phải trả nếu hệ thống còn theo dõi lãi, phí hoặc khoản phải thu riêng. Trong mô hình đơn giản, không có khoản giữ, phí hay lãi được nhập gốc, giá trị tuyệt đối của số dư âm có thể bằng dư nợ gốc thấu chi. Trong mô hình có các khoản mục riêng, phải đối chiếu từng thành phần.

## 2. Quy tắc xác định phần chi bằng tiền gửi và phần thấu chi

Khi một giao dịch ghi nợ được hạch toán vào tài khoản đang có số dư dương, ngân hàng sử dụng số dư tiền gửi trước. Chỉ phần vượt quá số dư tiền gửi mới làm phát sinh dư nợ thấu chi.

Với một giao dịch ghi nợ đơn lẻ, giả sử không có khoản giữ hoặc giao dịch khác đồng thời:

- Phần dùng tiền gửi = Giá trị nhỏ hơn giữa số dư dương trước giao dịch và số tiền ghi nợ.
- Phần dùng thấu chi = Số tiền ghi nợ trừ phần dùng tiền gửi.
- Dư nợ gốc sau giao dịch = Dư nợ gốc trước giao dịch + phần dùng thấu chi.
- Số dư tài khoản sau giao dịch = Số dư tài khoản trước giao dịch − số tiền ghi nợ.

Nếu số dư trước giao dịch đã âm, toàn bộ khoản ghi nợ mới làm tăng dư nợ gốc, miễn là giao dịch được phép và hạn mức còn đủ.

Ví dụ tài khoản có 2.000.000 đồng, khách hàng thanh toán 3.500.000 đồng:
- 2.000.000 đồng được tài trợ bằng tiền gửi hiện có.
- 1.500.000 đồng là phần chi vượt, hình thành dư nợ gốc thấu chi.
- Số dư tài khoản sau ghi sổ là âm 1.500.000 đồng.
- Nếu hạn mức là 5.000.000 đồng và không có khoản giữ khác, hạn mức đã sử dụng là 1.500.000 đồng, còn khả dụng 3.500.000 đồng.

Không ghi nhận dư nợ 3.500.000 đồng vì toàn bộ số tiền thanh toán không phải khoản vay; 2.000.000 đồng đầu tiên là tiền gửi của khách hàng.

## 3. Quy tắc phân bổ tiền ghi có

Khi tài khoản đang âm do thấu chi, khoản tiền ghi có về tài khoản làm giảm nghĩa vụ nợ trước khi tạo số dư tiền gửi dương, theo cấu trúc sản phẩm và thứ tự phân bổ đã thỏa thuận.

Trong ví dụ đơn giản, không có lãi/phí đến hạn hoặc khoản phải thu khác:

- Phần ghi có dùng trả gốc = Giá trị nhỏ hơn giữa khoản tiền ghi có và dư nợ gốc thấu chi.
- Phần ghi có còn lại = Khoản tiền ghi có trừ phần dùng trả gốc.
- Dư nợ gốc sau ghi có = Dư nợ gốc trước ghi có trừ phần dùng trả gốc.
- Số dư tiền gửi dương sau ghi có chỉ hình thành khi khoản ghi có lớn hơn tổng nghĩa vụ được phân bổ trước nó.

Ví dụ tài khoản đang âm 1.500.000 đồng và nhận 1.000.000 đồng:
- Toàn bộ 1.000.000 đồng được phân bổ giảm dư nợ gốc.
- Dư nợ còn 500.000 đồng.
- Số dư tài khoản vẫn âm 500.000 đồng.
- Hạn mức còn khả dụng tăng thêm 1.000.000 đồng, giả định khoản ghi có được ghi sổ và không có khoản giữ khác.

Nếu tài khoản đang âm 500.000 đồng và nhận 1.000.000 đồng:
- 500.000 đồng đầu tiên trả hết dư nợ gốc.
- 500.000 đồng còn lại tạo số dư tiền gửi dương.
- Dư nợ gốc thấu chi bằng 0.
- Hạn mức chưa sử dụng trở lại tối đa 5.000.000 đồng, giả định hạn mức vẫn còn hiệu lực và không có khoản giữ.

## 4. Chuỗi giao dịch thực hành

### 4.1. Giả định của tình huống

Một khách hàng có tài khoản thanh toán VND được cấp hạn mức thấu chi 5.000.000 đồng. Hạn mức có hiệu lực trong toàn bộ kỳ thực hành. Không có phong tỏa, khoản giữ, giao dịch chờ, lãi hoặc phí trong các dòng 1 đến 6. Tất cả giao dịch trong bảng đã được ghi sổ thành công theo thứ tự thời gian.

Số dư đầu kỳ là 2.000.000 đồng. Chuỗi giao dịch:

| STT | Giao dịch | Số tiền |
|---:|---|---:|
| 0 | Số dư đầu kỳ | 2.000.000 đồng |
| 1 | Ghi nợ thanh toán nhà cung cấp | 3.500.000 đồng |
| 2 | Ghi có tiền khách hàng nhận từ đối tác | 1.000.000 đồng |
| 3 | Ghi có tiền lương | 1.000.000 đồng |
| 4 | Ghi nợ thanh toán hóa đơn | 800.000 đồng |
| 5 | Ghi có tiền hoàn từ đơn vị bán hàng | 200.000 đồng |
| 6 | Ghi có tiền chuyển đến | 500.000 đồng |

Đây là sáu giao dịch độc lập đã xác nhận, không phải sáu lần gửi lại một chỉ thị. Các khoản ghi có được giả định đã vào tài khoản và được phép phân bổ theo quy tắc thấu chi của sản phẩm.

### 4.2. Bảng chạy số dư và dư nợ

| STT | Số dư trước giao dịch | Ghi nợ | Ghi có | Số dư sau giao dịch | Dư nợ gốc thấu chi sau giao dịch | Hạn mức còn khả dụng |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | — | — | — | 2.000.000 | 0 | 5.000.000 |
| 1 | 2.000.000 | 3.500.000 | 0 | -1.500.000 | 1.500.000 | 3.500.000 |
| 2 | -1.500.000 | 0 | 1.000.000 | -500.000 | 500.000 | 4.500.000 |
| 3 | -500.000 | 0 | 1.000.000 | 500.000 | 0 | 5.000.000 |
| 4 | 500.000 | 800.000 | 0 | -300.000 | 300.000 | 4.700.000 |
| 5 | -300.000 | 0 | 200.000 | -100.000 | 100.000 | 4.900.000 |
| 6 | -100.000 | 0 | 500.000 | 400.000 | 0 | 5.000.000 |

Các phép tính chính:
- Sau giao dịch 1: 2.000.000 − 3.500.000 = -1.500.000; dư nợ gốc là 1.500.000.
- Sau giao dịch 2: -1.500.000 + 1.000.000 = -500.000; dư nợ còn 500.000.
- Sau giao dịch 3: -500.000 + 1.000.000 = 500.000; 500.000 trả hết gốc và 500.000 còn lại trở thành tiền gửi.
- Sau giao dịch 4: 500.000 − 800.000 = -300.000; dư nợ mới là 300.000.
- Sau giao dịch 5: -300.000 + 200.000 = -100.000; dư nợ còn 100.000.
- Sau giao dịch 6: -100.000 + 500.000 = 400.000; 100.000 trả hết gốc và 400.000 trở thành tiền gửi.

Kết quả cuối chuỗi: số dư tài khoản dương 400.000 đồng, dư nợ gốc thấu chi bằng 0 và hạn mức còn khả dụng 5.000.000 đồng. Kết quả này chưa bao gồm lãi, phí hoặc khoản giữ nếu chúng phát sinh theo hợp đồng.

## 5. Đối chiếu sổ tài khoản với sổ dư nợ thấu chi

Với sản phẩm thể hiện thấu chi trực tiếp trên tài khoản thanh toán và không có khoản mục khác, có thể kiểm tra quan hệ:

- Nếu số dư tài khoản dương hoặc bằng 0: dư nợ gốc thấu chi bằng 0.
- Nếu số dư tài khoản âm: dư nợ gốc thấu chi bằng trị tuyệt đối của số dư âm.
- Số dư dương không được đồng thời tồn tại với dư nợ gốc thấu chi của chính tài khoản đó, trừ khi sản phẩm có cấu trúc khoản vay riêng hoặc có khoản mục khác được theo dõi độc lập.

Công thức kiểm tra trong mô hình đơn giản:

**Dư nợ gốc thấu chi = max(0, -Số dư sổ tài khoản).**

Công thức trên chỉ áp dụng khi:
- Một tài khoản thanh toán liên kết với một khoản thấu chi.
- Gốc thấu chi được phản ánh trực tiếp bằng số dư âm.
- Không có khoản lãi/phí được cộng vào cùng số dư.
- Không có giao dịch chờ, khoản giữ hoặc bút toán treo làm hai sổ khác thời điểm.
- Không có khoản điều chỉnh/thu nợ riêng chưa được phản ánh vào tài khoản.

Nếu hệ thống ghi nhận dư nợ thấu chi trong tiểu khoản cho vay riêng, phải đối chiếu theo bảng phân bổ giữa tài khoản thanh toán và tiểu khoản khoản vay, không dùng công thức số dư âm một cách máy móc.

## 6. Bút toán minh họa cho chuỗi ghi nợ và ghi có

Bút toán dưới đây nhìn từ sổ kế toán ngân hàng. Tên tài khoản và cách hạch toán thực tế phụ thuộc sơ đồ kế toán, mô hình sản phẩm và quy định áp dụng.

### 6.1. Ghi nợ 3.500.000 đồng khi tài khoản có 2.000.000 đồng

Ngân hàng dùng hết 2.000.000 đồng tiền gửi của khách hàng và tài trợ 1.500.000 đồng còn thiếu bằng thấu chi.

| Bút toán | Nợ | Có |
|---|---:|---:|
| Giảm nghĩa vụ tiền gửi khách hàng | Tiền gửi khách hàng: 2.000.000 | |
| Ghi nhận khoản cho vay thấu chi | Cho vay thấu chi: 1.500.000 | |
| Thanh toán cho bên nhận | | Tài khoản thanh toán/đối ứng: 3.500.000 |

Không ghi Nợ khoản cho vay thấu chi toàn bộ 3.500.000 đồng. Phần 2.000.000 đồng là giảm nghĩa vụ tiền gửi, không phải khoản ngân hàng cho vay.

### 6.2. Ghi có 1.000.000 đồng khi dư nợ gốc là 1.500.000 đồng

Khoản ghi có được dùng trả gốc thấu chi.

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận tiền vào tài khoản | Tiền/đối ứng thanh toán: 1.000.000 | |
| Thu hồi gốc thấu chi | | Cho vay thấu chi: 1.000.000 |

Sau bút toán, dư nợ gốc còn 500.000 đồng. Không ghi Có tiền gửi khách hàng 1.000.000 đồng trong khi tài khoản vẫn đang âm, nếu sản phẩm phân bổ tiền vào thu hồi thấu chi trước.

### 6.3. Ghi có 1.000.000 đồng khi dư nợ gốc còn 500.000 đồng

Khoản ghi có được tách thành hai phần: 500.000 đồng thu hồi hết gốc và 500.000 đồng tạo tiền gửi dương.

| Bút toán | Nợ | Có |
|---|---:|---:|
| Nhận tiền vào tài khoản | Tiền/đối ứng thanh toán: 1.000.000 | |
| Thu hồi phần gốc còn lại | | Cho vay thấu chi: 500.000 |
| Ghi nhận số dư tiền gửi dương | | Tiền gửi khách hàng: 500.000 |

Sau bút toán, dư nợ gốc bằng 0 và số dư tiền gửi là 500.000 đồng.

### 6.4. Ghi nợ 800.000 đồng khi tài khoản có 500.000 đồng

Ngân hàng dùng 500.000 đồng tiền gửi và tài trợ 300.000 đồng qua thấu chi.

| Bút toán | Nợ | Có |
|---|---:|---:|
| Giảm nghĩa vụ tiền gửi khách hàng | Tiền gửi khách hàng: 500.000 | |
| Ghi nhận khoản cho vay thấu chi | Cho vay thấu chi: 300.000 | |
| Thanh toán cho bên nhận | | Tài khoản thanh toán/đối ứng: 800.000 |

Dư nợ gốc tăng lên 300.000 đồng; số dư tài khoản hiển thị âm 300.000 đồng.

### 6.5. Ghi có 200.000 đồng rồi 500.000 đồng

Khi dư nợ là 300.000 đồng và nhận 200.000 đồng, toàn bộ khoản ghi có thu hồi gốc; dư nợ còn 100.000 đồng.

Khi tiếp tục nhận 500.000 đồng:
- 100.000 đồng thu hồi phần gốc còn lại.
- 400.000 đồng ghi Có tiền gửi khách hàng.
- Dư nợ gốc bằng 0, số dư tiền gửi dương 400.000 đồng.

Mỗi khoản ghi có phải có mã giao dịch riêng và được phân bổ một lần.

## 7. Đối chiếu hạn mức và số dư khả dụng

Hạn mức thấu chi được duyệt 5.000.000 đồng không có nghĩa khách hàng luôn có thể chi thêm 5.000.000 đồng ngoài số dư tiền gửi. Phần đã sử dụng phải được tính vào hạn mức.

Trong ví dụ:
- Sau giao dịch 1, dư nợ 1.500.000 đồng, hạn mức còn khả dụng 3.500.000 đồng.
- Sau giao dịch 2, dư nợ 500.000 đồng, hạn mức còn khả dụng 4.500.000 đồng.
- Sau giao dịch 3, dư nợ bằng 0, hạn mức còn khả dụng 5.000.000 đồng.
- Sau giao dịch 4, dư nợ 300.000 đồng, hạn mức còn khả dụng 4.700.000 đồng.
- Sau giao dịch 5, dư nợ 100.000 đồng, hạn mức còn khả dụng 4.900.000 đồng.
- Sau giao dịch 6, dư nợ bằng 0, hạn mức còn khả dụng 5.000.000 đồng.

Nếu có khoản giữ 500.000 đồng được tính vào hạn mức, phần khả dụng có thể giảm thêm 500.000 đồng dù dư nợ gốc chưa tăng. Cần hiển thị rõ đó là khoản giữ cho giao dịch đang chờ, không phải dư nợ gốc đã giải ngân.

Một cách tính minh họa:

**Hạn mức còn khả dụng = Hạn mức thấu chi có hiệu lực − Dư nợ gốc đã sử dụng − Khoản rút vốn/ghi nợ đang chờ được tính vào hạn mức.**

Chỉ trừ khoản chờ nếu chính sách sản phẩm quy định khoản đó đã chiếm dụng hạn mức. Không trừ một khoản vừa được phản ánh trong dư nợ gốc vừa được giữ riêng lần nữa.

## 8. Lãi thấu chi và phí: đối chiếu riêng với gốc

Lãi thấu chi thường được tính dựa trên dư nợ theo ngày, lãi suất, cơ sở ngày và quy tắc hợp đồng. Phải phân biệt:
- Dư nợ gốc từng ngày.
- Số ngày tính lãi.
- Lãi suất áp dụng trong từng khoảng thời gian.
- Cơ sở ngày tính lãi và quy tắc làm tròn.
- Ngày ghi nhận lãi phải thu.
- Ngày thu lãi thực tế.
- Phí được thu riêng hay được phép cộng vào nghĩa vụ.

Ví dụ minh họa: dư nợ gốc 1.500.000 đồng tồn tại trong 2 ngày, lãi suất năm 18%, cơ sở 365 ngày. Lãi đơn giản ước tính:

**1.500.000 × 18% × 2 / 365 = 1.479,45 đồng.**

Số tiền thực tế có thể khác do quy tắc tính ngày, thời điểm ghi nhận, lãi suất theo hợp đồng và làm tròn. Ví dụ chỉ minh họa cách tính, không thay thế quy tắc sản phẩm.

Nếu ngân hàng ghi nhận lãi phải thu riêng:
- Gốc thấu chi vẫn là 1.500.000 đồng.
- Lãi phải thu là khoản riêng.
- Tổng nghĩa vụ tiền của khách hàng có thể là 1.501.479,45 đồng trước phí, nhưng dư nợ gốc không tự tăng.

Nếu hợp đồng cho phép thu lãi bằng cách ghi nợ tài khoản đang thấu chi, cần xác định bút toán làm tăng khoản phải thu lãi hay vốn hóa vào gốc. Không tự cộng lãi vào dư nợ gốc nếu hợp đồng và sơ đồ kế toán không cho phép.

Phí giao dịch cũng phải tách riêng. Nếu phí 20.000 đồng được ghi nợ tài khoản khi tài khoản đang âm 100.000 đồng, ngân hàng cần xác định phí được thu như khoản phải thu riêng hay được cấp thấu chi tài trợ. Khi được phép ghi nợ vào tài khoản, số dư có thể thành âm 120.000 đồng, nhưng sổ gốc và sổ phí vẫn phải phân loại đúng.

## 9. Giao dịch chờ, khoản giữ và thời điểm ghi sổ

Giao dịch đã được chấp thuận nhưng chưa ghi sổ có thể chiếm dụng số dư khả dụng hoặc hạn mức. Không được coi khoản giữ là dư nợ gốc đã phát sinh nếu giao dịch chưa được ghi sổ theo quy tắc sản phẩm.

Ví dụ:
- Số dư tài khoản: 500.000 đồng.
- Hạn mức thấu chi: 2.000.000 đồng.
- Giao dịch thanh toán 1.000.000 đồng được chấp thuận và giữ hạn mức.
- Chưa có bút toán ghi nợ cuối cùng.

Tại thời điểm chờ:
- Số dư sổ có thể vẫn là 500.000 đồng.
- Phần khả dụng cho giao dịch mới giảm theo khoản giữ.
- Dư nợ gốc thấu chi chưa nhất thiết tăng.
- Khi giao dịch được ghi sổ, ngân hàng mới xác định phần dùng tiền gửi và phần dùng thấu chi.

Nếu giao dịch bị hủy/reversal hợp lệ, khoản giữ được giải phóng. Nếu giao dịch được trình với số tiền khác, phải đối chiếu số cấp phép, số trình và quy tắc điều chỉnh; không vừa giữ toàn bộ khoản cũ vừa ghi nợ khoản mới.

## 10. Phân biệt retry với hai lệnh ghi nợ hợp lệ

Đây là kiểm soát quan trọng khi tài khoản có hạn mức thấu chi. Hai giao dịch có cùng số tiền, cùng người nhận và thời điểm gần nhau không đủ để kết luận là trùng. Cần xem mã chỉ thị gốc, xác nhận của khách hàng và trạng thái từng giao dịch.

| Tiêu chí | Retry cùng một lệnh | Hai lệnh độc lập hợp lệ |
|---|---|---|
| Chỉ thị của khách hàng | Một chỉ thị, được gửi lại do timeout/mất phản hồi. | Hai chỉ thị riêng, mỗi lệnh được xác nhận hợp lệ. |
| Mã giao dịch gốc | Cùng mã lệnh/khóa chống lặp. | Hai mã lệnh riêng. |
| Số lần ghi nợ | Chỉ ghi nợ một lần. | Mỗi lệnh ghi nợ một lần. |
| Tác động dư nợ thấu chi | Chỉ phần vượt số dư của giao dịch gốc được ghi nhận một lần. | Mỗi giao dịch có thể làm tăng dư nợ riêng nếu vượt số dư và còn hạn mức. |
| Phí | Không thu trùng do retry. | Tính theo từng giao dịch nếu biểu phí quy định. |
| Đối soát | Các lần gửi lại liên kết với giao dịch gốc. | Đối chiếu riêng từng mã và từng bộ bút toán. |

Ví dụ tài khoản có số dư dương 500.000 đồng và hạn mức thấu chi 3.000.000 đồng. Khách hàng tạo một lệnh thanh toán 1.500.000 đồng, mã PAY-001. Ngân hàng ghi sổ thành công nhưng phản hồi bị mất. Ứng dụng gửi lại PAY-001:
- Ngân hàng tra cứu kết quả gốc.
- Chỉ ghi nợ 1.500.000 đồng một lần.
- Số dư tài khoản thành âm 1.000.000 đồng.
- Dư nợ gốc thấu chi là 1.000.000 đồng.
- Retry không làm dư nợ tăng thành 2.500.000 đồng.

Nếu khách hàng thực hiện hai lệnh độc lập PAY-001 và PAY-002, mỗi lệnh 1.500.000 đồng, có hai xác nhận riêng:
- Lệnh thứ nhất làm tài khoản từ 500.000 xuống âm 1.000.000 đồng, dư nợ thấu chi 1.000.000 đồng.
- Lệnh thứ hai nếu được chấp thuận sẽ làm tài khoản xuống âm 2.500.000 đồng, dư nợ thấu chi 2.500.000 đồng.
- Hạn mức 3.000.000 đồng còn 500.000 đồng, giả định không có khoản giữ hoặc nghĩa vụ khác.
- Cả hai lệnh đều hợp lệ nếu khách hàng đã xác nhận riêng và kiểm tra hạn mức tại từng thời điểm cho phép.

Không gộp hai lệnh độc lập thành một lệnh chỉ vì trùng người nhận/số tiền. Cũng không ghi nợ hai lần cho cùng mã lệnh chỉ vì nhận hai thông điệp.

## 11. Giao dịch đồng thời và bảo vệ hạn mức

Khi nhiều lệnh ghi nợ được xử lý gần như đồng thời, ngân hàng phải tính trên số dư và hạn mức mới nhất. Nếu hai yêu cầu cùng đọc một số dư cũ, cả hai có thể cùng được chấp nhận dù tổng số tiền vượt hạn mức.

Ví dụ:
- Số dư tiền gửi: 500.000 đồng.
- Hạn mức thấu chi: 2.000.000 đồng.
- Tổng khả năng chi trả trước các khoản giữ: 2.500.000 đồng.
- Hai lệnh độc lập cùng yêu cầu 1.500.000 đồng.

Tổng yêu cầu là 3.000.000 đồng, vượt khả năng 500.000 đồng. Ngân hàng chỉ có thể chấp nhận theo thứ tự và quy tắc xử lý đã công bố; không được để cả hai cùng sử dụng phần hạn mức giống nhau. Nếu lệnh đầu tiên được ghi nhận, lệnh thứ hai phải được kiểm tra lại số dư/hạn mức sau giao dịch đầu.

Nếu hai lệnh độc lập có tổng trong phạm vi 2.500.000 đồng, cả hai có thể được chấp nhận nếu đáp ứng các điều kiện khác. Khác biệt nằm ở tổng nghĩa vụ hợp lệ và mã chỉ thị, không nằm ở việc hai lệnh có cùng số tiền hay không.

## 12. Giao dịch đảo, hoàn tiền và điều chỉnh dư nợ

Cần phân biệt hủy khoản giữ, đảo bút toán đã ghi sổ và hoàn tiền:
- Hủy/reversal trước ghi sổ thường giải phóng khoản giữ; chưa chắc có bút toán thu hồi gốc.
- Đảo bút toán sau ghi sổ phải liên kết giao dịch gốc và đảo đúng số tiền đã ghi nhận.
- Refund là khoản tiền hoàn mới; khi ghi có vào tài khoản đang âm, tiền hoàn được phân bổ giảm dư nợ theo quy tắc.
- Điều chỉnh một phần chỉ làm giảm đúng phần được xác nhận.

Ví dụ giao dịch đã làm phát sinh dư nợ thấu chi 1.000.000 đồng, sau đó đơn vị bán hàng hoàn 300.000 đồng:
- Khi tiền hoàn thực tế được ghi có, dư nợ gốc giảm còn 700.000 đồng.
- Không xóa toàn bộ giao dịch gốc nếu chỉ hoàn một phần.
- Nếu mới nhận thông báo chấp thuận hoàn nhưng tiền chưa về, chưa ghi có khách hàng.
- Nếu refund được gửi lại cùng mã hoàn, chỉ ghi nhận một lần.

Nếu giao dịch gốc bị đảo toàn bộ 1.000.000 đồng, bút toán đảo phải làm giảm đúng phần dư nợ do giao dịch đó tạo ra và khôi phục số dư tài khoản theo trạng thái trước giao dịch, có xét các giao dịch phát sinh sau đó. Không đảo bằng cách ghi Có tùy ý vào tài khoản nếu việc đó làm số dư không khớp chuỗi giao dịch.

## 13. Đối chiếu khi tài khoản và sổ khoản vay không khớp

Các nguyên nhân thường gặp:
- Một giao dịch ghi nợ đã cập nhật tài khoản nhưng chưa cập nhật tiểu khoản dư nợ thấu chi.
- Khoản ghi có đã vào tài khoản nhưng chưa được phân bổ giảm gốc.
- Khoản giữ vẫn còn sau khi giao dịch đã ghi sổ.
- Lãi/phí bị cộng nhầm vào gốc.
- Giao dịch hoàn hoặc đảo bị ghi nhận hai lần.
- Hai giao dịch độc lập bị gộp hoặc một giao dịch retry bị ghi nợ hai lần.
- Sai ngày giá trị, sai đồng tiền hoặc sai tài khoản liên kết.
- Giao dịch đang chờ được tính vào hạn mức ở một sổ nhưng chưa được phản ánh ở sổ khác.

Quy trình đối chiếu:
1. Chốt thời điểm và phạm vi đối chiếu: tài khoản, hợp đồng thấu chi, đồng tiền và ngày giá trị.
2. Lấy số dư đầu kỳ và dư nợ gốc đầu kỳ.
3. Sắp xếp giao dịch theo thời điểm ghi sổ và ngày giá trị; phân biệt giao dịch chờ với giao dịch đã ghi sổ.
4. Với mỗi ghi nợ, tách phần dùng tiền gửi và phần phát sinh thấu chi.
5. Với mỗi ghi có, phân bổ theo thứ tự thu nợ trong hợp đồng và xác định phần còn lại vào tiền gửi.
6. Cộng riêng lãi, phí, thuế và điều chỉnh; không gộp vào gốc nếu chưa có căn cứ.
7. Tính lại dư nợ gốc và hạn mức đã sử dụng sau từng sự kiện.
8. So sánh với sổ khoản vay, sổ tài khoản, sổ cái và tài khoản thanh toán đối ứng.
9. Phân loại chênh lệch theo giao dịch thiếu, trùng, treo, sai phân bổ hoặc lệch thời điểm.
10. Chỉ lập bút toán điều chỉnh khi có bằng chứng, phê duyệt và liên kết với giao dịch gốc.

Không điều chỉnh số dư bằng một bút toán tổng để làm khớp mà không xác định được giao dịch gây lệch. Cần lưu giá trị trước/sau, mã giao dịch, lý do, người lập, người duyệt và thời điểm hiệu lực.

## 14. Ví dụ đối chiếu chênh lệch cuối ngày

Giả sử sau giao dịch 6 trong chuỗi thực hành, sổ tài khoản thể hiện số dư dương 400.000 đồng nhưng sổ khoản vay vẫn còn dư nợ gốc 100.000 đồng.

Theo chuỗi giao dịch, khi nhận 500.000 đồng ở giao dịch 6:
- 100.000 đồng phải thu hồi nợ gốc.
- 400.000 đồng còn lại phải ghi nhận là tiền gửi dương.
- Dư nợ gốc cuối cùng phải bằng 0.

Nếu sổ khoản vay vẫn còn 100.000 đồng, cần kiểm tra:
- Giao dịch ghi có 500.000 đồng đã ghi sổ ở tài khoản chưa?
- Mã giao dịch ghi có có được liên kết đúng hợp đồng thấu chi không?
- Có khoản thu lãi/phí được phân bổ trước làm số tiền trả gốc thấp hơn không?
- Có bút toán ghi có tiền gửi dương 400.000 đồng nhưng thiếu bút toán thu hồi gốc 100.000 đồng không?
- Có giao dịch ghi nợ mới phát sinh sau đó chưa được đưa vào bảng đối chiếu không?

Không lập ngay bút toán giảm gốc 100.000 đồng nếu chưa kiểm tra các giao dịch và quy tắc phân bổ. Nếu xác nhận tiền đã được ghi có và theo hợp đồng 100.000 đồng phải trả gốc, lập bút toán điều chỉnh có phê duyệt và giữ liên kết với mã giao dịch 6.

## 15. Dữ liệu và dấu vết cần lưu

| Nhóm dữ liệu | Trường cần có |
|---|---|
| Tài khoản | Mã tài khoản, CIF, đồng tiền, số dư đầu kỳ và trạng thái. |
| Hợp đồng thấu chi | Mã hợp đồng, hạn mức, ngày hiệu lực, ngày hết hạn, loại quay vòng và điều kiện sử dụng. |
| Giao dịch | Mã giao dịch, mã chỉ thị gốc, loại ghi nợ/ghi có, số tiền, đồng tiền, thời điểm và ngày giá trị. |
| Phân bổ ghi nợ | Phần dùng tiền gửi, phần dùng thấu chi, phần bị từ chối hoặc giữ chỗ. |
| Phân bổ ghi có | Phần thu gốc, phần thu lãi/phí, phần còn lại ghi Có tiền gửi. |
| Dư nợ | Gốc đầu kỳ, tăng gốc, thu gốc, điều chỉnh và gốc cuối kỳ. |
| Hạn mức | Hạn mức được duyệt, đã sử dụng, khoản chờ chiếm dụng và còn khả dụng. |
| Lãi/phí | Lãi suất, cơ sở ngày, số dư tính lãi, lãi phải thu, phí và cách phân bổ. |
| Trạng thái | Chờ, đã ghi sổ, bị từ chối, reversal, refund, chưa rõ kết quả. |
| Phê duyệt | Người yêu cầu, người duyệt, quyền áp dụng và căn cứ điều chỉnh. |
| Đối soát | Số dư tài khoản, dư nợ khoản vay, bút toán, chênh lệch và kết quả xử lý. |

Mã chỉ thị gốc phải được lưu riêng với mã lần gửi và mã bút toán. Nhờ vậy có thể nhận diện một chỉ thị bị gửi lại, nhiều thông điệp cho cùng một giao dịch hoặc hai lệnh độc lập.

## 16. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Số dư dương đủ chi | Số dư 2.000.000, ghi nợ 1.500.000. | Số dư còn 500.000; không phát sinh dư nợ thấu chi. |
| Ghi nợ vượt số dư | Số dư 2.000.000, ghi nợ 3.500.000, hạn mức 5.000.000. | Số dư -1.500.000; dư nợ gốc 1.500.000; hạn mức còn 3.500.000. |
| Ghi có chưa đủ trả gốc | Dư nợ 1.500.000, nhận 1.000.000. | Dư nợ còn 500.000; tài khoản vẫn âm 500.000; không tạo tiền gửi dương. |
| Ghi có lớn hơn dư nợ | Dư nợ 500.000, nhận 1.000.000. | Thu gốc 500.000; ghi Có tiền gửi 500.000; dư nợ bằng 0. |
| Ghi nợ lại sau khi tài khoản dương | Số dư 500.000, ghi nợ 800.000. | Dư nợ mới 300.000; phần 500.000 dùng tiền gửi, phần 300.000 dùng thấu chi. |
| Chuỗi ghi có nhiều lần | Dư nợ 300.000, nhận 200.000 rồi 500.000. | Sau lần một còn nợ 100.000; sau lần hai hết nợ và có số dư dương 400.000. |
| Kiểm tra số dư âm | Sản phẩm phản ánh gốc trực tiếp trên số dư âm, không có khoản mục khác. | Dư nợ gốc bằng trị tuyệt đối số dư âm. |
| Có lãi phải thu riêng | Dư nợ gốc 1.500.000, lãi 1.479,45 được ghi nhận riêng. | Gốc vẫn 1.500.000; lãi phải thu tách riêng. |
| Phí bị ghi nợ vào tài khoản | Tài khoản âm 100.000, phí 20.000 được phép thu qua tài khoản. | Số dư có thể thành âm 120.000; sổ gốc/phí phân loại theo chính sách, không gộp sai. |
| Có khoản giữ đang chờ | Tài khoản dương 500.000, khoản giữ 1.000.000 trong hạn mức. | Số dư sổ và dư nợ gốc chưa nhất thiết đổi; hạn mức khả dụng giảm theo quy tắc khoản giữ. |
| Reversal trước ghi sổ | Khoản giữ bị hủy hợp lệ trước khi presentment. | Giải phóng khoản giữ; không tạo bút toán thu hồi gốc nếu chưa phát sinh gốc. |
| Refund một phần | Giao dịch đã tạo dư nợ 1.000.000, nhận hoàn 300.000. | Dư nợ giảm còn 700.000; không xóa toàn bộ giao dịch gốc. |
| Retry cùng mã thanh toán | PAY-001 đã ghi nợ nhưng phản hồi mất; PAY-001 gửi lại. | Chỉ một lần ghi nợ 1.500.000; dư nợ thấu chi chỉ tăng 1.000.000 trong ví dụ số dư đầu 500.000. |
| Hai lệnh độc lập cùng số tiền | PAY-001 và PAY-002 có hai xác nhận riêng, mỗi lệnh 1.500.000. | Có thể ghi nợ cả hai nếu tổng số dư và hạn mức đủ; mỗi lệnh có tác động riêng. |
| Hai lệnh đồng thời vượt hạn mức | Số dư 500.000, hạn mức 2.000.000, hai lệnh mỗi lệnh 1.500.000. | Không chấp nhận cả hai vì tổng 3.000.000 vượt khả năng 2.500.000; kiểm tra và phân bổ theo thứ tự. |
| Tài khoản liên kết sai hợp đồng | Một tài khoản có nhiều sản phẩm nhưng lệnh tham chiếu nhầm hợp đồng thấu chi. | Không ghi tăng dư nợ vào hợp đồng sai; chuyển ngoại lệ xác minh. |
| Ghi có đã vào tài khoản nhưng chưa thu gốc | Số dư tài khoản đã dương nhưng sổ khoản vay vẫn còn gốc theo chuỗi. | Đưa vào đối soát; xác minh phân bổ trước khi lập bút toán điều chỉnh. |
| Giao dịch một phía chưa rõ | Tài khoản đã ghi nợ nhưng bút toán khoản vay chưa cập nhật. | Giữ trạng thái chưa rõ; tra cứu mã gốc; không gửi lại như giao dịch mới. |
| Hạn mức hết hiệu lực | Tài khoản còn hạn mức danh nghĩa nhưng hợp đồng đã hết hiệu lực. | Không cho sử dụng mới; dư nợ hiện hữu vẫn được thu theo hợp đồng. |
| Hạn mức bị giảm | Hạn mức giảm dưới dư nợ hiện tại. | Không tự giảm gốc; kiểm tra quyền theo hợp đồng và xử lý phần dư nợ hiện hữu riêng. |
| Tải cao nhiều giao dịch | Nhiều ghi nợ/ghi có đồng thời trên một tài khoản. | Số dư, dư nợ và hạn mức được cập nhật nhất quán; không dùng trùng một phần hạn mức. |
| Đối soát cuối ngày | Có giao dịch ghi nợ, ghi có, lãi, phí, reversal và refund. | Khớp từng mã với sổ tài khoản, sổ dư nợ, bút toán và tài khoản đối ứng; mọi chênh lệch có người xử lý. |

Nghiệm thu chỉ đạt khi mỗi giao dịch được phân bổ đúng giữa tiền gửi và nguồn thấu chi; khoản ghi có làm giảm nghĩa vụ theo đúng thứ tự; dư nợ gốc, lãi, phí và hạn mức được theo dõi riêng; chuỗi số dư khớp với sổ khoản vay và bút toán; retry không tạo ghi nợ lần hai; hai lệnh độc lập được xử lý riêng; và mọi giao dịch chưa rõ kết quả có trạng thái, chủ sở hữu và kết quả đối soát.
