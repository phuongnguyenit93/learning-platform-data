# Tính số tiền cần thanh toán tại ngày tất toán dự kiến

Số tiền tất toán là tổng nghĩa vụ khách hàng phải thanh toán để chấm dứt khoản vay hoặc hoàn thành một phạm vi nghĩa vụ được xác định tại một ngày giá trị cụ thể. Số tiền này không chỉ là dư nợ gốc đang hiển thị. Ngân hàng phải cộng lãi đã phát sinh đến ngày tất toán, lãi/phí quá hạn còn phải trả, phí trả nợ trước hạn và các chi phí hợp lệ khác; đồng thời trừ các khoản tiền đã thực nhận và được phân bổ cho khoản vay.

Một báo giá tất toán chỉ đúng với ngày giá trị, thời điểm chốt dữ liệu, lãi suất, trạng thái giao dịch và điều kiện hợp đồng được ghi trên báo giá. Nếu khách hàng thanh toán muộn hơn ngày dự kiến, có giao dịch mới, lãi suất thay đổi hoặc khoản thanh toán đang chờ được xác nhận, số tiền cuối cùng phải được tính lại.

Mục tiêu là xác định một con số có thể giải thích đến từng cấu phần: gốc còn lại, lãi đến ngày tất toán, nghĩa vụ quá hạn, phí, chi phí thu hồi, khoản đã nhận, khoản đang chờ và số tiền còn phải thu. Không được cộng gốc quá hạn thêm lần nữa nếu gốc đó đã nằm trong tổng dư nợ gốc.

## 1. Phân biệt ngày báo giá, ngày tất toán và ngày tiền thực nhận

Ba mốc này có thể khác nhau:

| Mốc | Ý nghĩa | Tác động |
|---|---|---|
| Ngày lập báo giá | Ngày ngân hàng tính và phát hành số tiền dự kiến | Là thời điểm chốt dữ liệu đầu vào của báo giá |
| Ngày tất toán dự kiến | Ngày khách hàng dự định thanh toán và yêu cầu chấm dứt khoản vay | Dùng để dự tính lãi/phí đến ngày này |
| Ngày giá trị thanh toán thực tế | Ngày khoản tiền được ghi nhận có hiệu lực thanh toán theo hợp đồng/kênh | Là căn cứ chốt số tiền cuối cùng, phân bổ và đóng khoản vay |

Không mặc định ngày khách hàng tạo lệnh chuyển tiền là ngày tất toán. Nếu ngân hàng nguồn đã ghi Nợ nhưng ngân hàng cho vay chưa nhận tiền, kết quả vẫn có thể chưa rõ. Phải xác định ngày giá trị theo hợp đồng và quy tắc thanh toán.

Ví dụ báo giá được lập ngày 28/09 cho ngày tất toán dự kiến 30/09. Nếu tiền chỉ được nhận và có ngày giá trị 02/10, báo giá ngày 30/09 không còn tự động là số tiền cuối cùng. Ngân hàng cần tính thêm phần lãi phát sinh từ sau ngày báo giá đến ngày giá trị thực tế, cùng các biến động nghĩa vụ hợp lệ khác.

## 2. Các cấu phần của số tiền tất toán

Một báo giá tất toán đầy đủ có thể gồm:

| Cấu phần | Nội dung | Quy tắc |
|---|---|---|
| Gốc còn lại | Tổng gốc đã giải ngân trừ phần gốc đã thu và điều chỉnh hợp lệ | Bao gồm cả gốc trong hạn và gốc quá hạn; không cộng gốc quá hạn lần thứ hai |
| Lãi trong hạn đã phát sinh | Lãi trên gốc còn chịu lãi đến ngày giá trị tất toán | Tính theo lãi suất, dư nợ, số ngày và cơ sở ngày của hợp đồng |
| Lãi đến hạn chưa trả | Lãi đã đến ngày thanh toán nhưng chưa được thu | Cộng vào số tiền tất toán nếu còn phải trả |
| Lãi trên gốc quá hạn | Lãi tính trên phần gốc quá hạn theo mức và thời gian áp dụng | Tách khỏi lãi trong hạn; tránh tính trùng cùng một gốc/ngày |
| Lãi chậm trả trên tiền lãi | Khoản lãi tính trên lãi đến hạn chưa trả nếu có căn cứ | Chỉ đưa vào khi hợp đồng và quy định cho phép |
| Phí trả nợ trước hạn | Phí phát sinh do khách hàng tất toán trước hạn | Tính trên cơ sở, tỷ lệ và thời điểm trong hợp đồng |
| Phí đến hạn chưa trả | Phí quản lý, phí dịch vụ hoặc phí khác còn phải thu | Có căn cứ hợp đồng/biểu phí và chứng từ |
| Chi phí thu hồi hợp lệ | Chi phí pháp lý, định giá, bảo quản, bán tài sản hoặc chi phí khác thuộc nghĩa vụ khách hàng | Chỉ tính khoản được phép thu, có chứng từ và được phê duyệt |
| Khoản điều chỉnh/miễn giảm | Khoản được điều chỉnh theo quyết định hợp lệ | Ghi rõ lý do, người duyệt, phạm vi và ngày hiệu lực |
| Khoản đã thanh toán | Tiền thực nhận và đã phân bổ vào khoản vay | Trừ đúng cấu phần, không trừ lặp |
| Khoản đang chờ | Lệnh chuyển tiền chưa rõ kết quả hoặc tiền chưa được phân bổ | Không tự trừ như khoản đã thanh toán |

Tổng số tiền phải trả được xác định:

\[
\begin{aligned}
\text{Số tiền tất toán}={}&
\text{Gốc còn lại}\\
&+\text{Lãi phát sinh đến ngày tất toán}\\
&+\text{Lãi/phí quá hạn còn phải trả}\\
&+\text{Phí trả trước hạn}\\
&+\text{Phí và chi phí hợp lệ khác}\\
&-\text{Khoản đã nhận và được phân bổ}\\
&-\text{Khoản miễn giảm/điều chỉnh được duyệt}
\end{aligned}
\]

Các cấu phần lãi trong công thức phải được phân loại không chồng lấn. Ví dụ nếu lãi trên gốc quá hạn đã thay thế lãi trong hạn cho cùng phần gốc và cùng khoảng ngày theo hợp đồng, không cộng cả hai.

## 3. Chốt dư nợ gốc tại ngày tất toán

Gốc còn lại được xác định từ dư nợ đầu kỳ và các biến động gốc đã có hiệu lực đến ngày chốt:

\[
\begin{aligned}
\text{Gốc còn lại}={}&
\text{Gốc đầu kỳ}\\
&+\text{Gốc giải ngân đã thực hiện}\\
&-\text{Gốc đã thu và phân bổ}\\
&+\text{Điều chỉnh tăng gốc hợp lệ}\\
&-\text{Điều chỉnh giảm gốc hợp lệ}
\end{aligned}
\]

Chỉ đưa vào phép tính:

- Khoản giải ngân đã thực tế chuyển/chi và có ngày giá trị.
- Phần thanh toán được phân bổ vào gốc.
- Các điều chỉnh gốc có căn cứ, được duyệt và có ngày hiệu lực.
- Các bút toán đảo/reversal hợp lệ có tham chiếu giao dịch gốc.

Không đưa vào gốc còn lại:

- Hạn mức được phê duyệt nhưng chưa giải ngân.
- Cam kết giải ngân chưa sử dụng.
- Lãi phải thu chưa được vốn hóa.
- Phí chưa thanh toán.
- Khoản tiền khách hàng mới khởi tạo lệnh nhưng chưa được xác nhận.
- Khoản giữ chỗ chưa chuyển thành giao dịch ghi sổ.

Nếu gốc trong hạn và gốc quá hạn được theo dõi ở tài khoản chi tiết khác nhau, tổng gốc tất toán là tổng của hai phần. Không cộng tổng dư nợ gốc rồi cộng thêm gốc quá hạn như một khoản riêng.

## 4. Tính lãi đến ngày tất toán dự kiến

Lãi phát sinh đến ngày tất toán được tính theo dư nợ chịu lãi, lãi suất có hiệu lực, số ngày và cơ sở ngày trong hợp đồng. Với dư nợ và lãi suất không đổi trong một khoảng:

\[
\text{Lãi khoảng}
=\text{Dư nợ tính lãi}
\times\text{Lãi suất năm}
\times\frac{\text{Số ngày}}{\text{Cơ sở ngày}}
\]

Nếu dư nợ hoặc lãi suất thay đổi, chia kỳ thành các khoảng tương ứng:

\[
\text{Lãi đến ngày tất toán}
=\sum_{i=1}^{n}
\left(
B_i\times r_i\times\frac{d_i}{D_i}
\right)
\]

Trong đó \(B_i\) là dư nợ chịu lãi, \(r_i\) là lãi suất năm có hiệu lực, \(d_i\) là số ngày và \(D_i\) là cơ sở ngày của khoảng đó.

Ngày bắt đầu và ngày kết thúc tính lãi phải theo hợp đồng. Một sản phẩm có thể tính đến hết ngày trước ngày nhận tiền, sản phẩm khác có thể dùng ngày giá trị thanh toán. Không tự mặc định một quy tắc cho mọi khoản vay.

## 5. Tách lãi trong hạn và lãi trên gốc quá hạn

Khi khoản vay có gốc quá hạn, số tiền tất toán phải phân biệt:

- Lãi trong hạn phát sinh trên phần gốc còn trong hạn.
- Lãi trên gốc quá hạn phát sinh theo mức áp dụng cho phần gốc quá hạn.
- Lãi đến hạn chưa trả từ các kỳ trước.
- Lãi chậm trả trên tiền lãi nếu có căn cứ.

Ví dụ tổng gốc còn lại 1,2 tỷ đồng, trong đó 1,1 tỷ đồng còn trong hạn và 100 triệu đồng đã quá hạn. Nếu hợp đồng quy định phần gốc quá hạn áp dụng mức lãi riêng thay cho lãi trong hạn trong khoảng quá hạn, phải chia cơ sở:

| Cấu phần | Cơ sở minh họa | Cách tính |
|---|---:|---|
| Gốc trong hạn | 1,1 tỷ đồng | Lãi trong hạn từ ngày bắt đầu kỳ đến ngày tất toán |
| Gốc quá hạn | 100 triệu đồng | Lãi trên gốc quá hạn từ ngày bắt đầu quá hạn đến ngày tất toán |
| Lãi đến hạn chưa trả | Số lãi theo lịch còn thiếu | Cộng riêng, không cộng lại vào gốc |

Tổng gốc vẫn là 1,2 tỷ đồng. Không lấy 1,2 tỷ cộng thêm 100 triệu gốc quá hạn. Cũng không tính đồng thời lãi trong hạn và lãi quá hạn trên cùng 100 triệu cho cùng một ngày nếu hợp đồng quy định một mức thay thế.

## 6. Phí trả nợ trước hạn và các khoản phí khác

Phí trả nợ trước hạn phải được tính đúng theo điều khoản có hiệu lực:

\[
\text{Phí trả trước hạn}
=\text{Cơ sở tính phí}\times\text{Tỷ lệ phí}
\]

Cơ sở có thể là số gốc trả trước, số gốc tất toán hoặc một phần gốc cụ thể. Tỷ lệ có thể thay đổi theo năm khoản vay, thời gian còn lại, loại sản phẩm hoặc chính sách ưu đãi. Không tự chọn toàn bộ dư nợ làm cơ sở nếu hợp đồng chỉ tính trên phần trả trước.

Các khoản cần kiểm tra:

- Phí trả nợ trước hạn và trường hợp miễn/giảm.
- Phí quản lý hoặc phí dịch vụ đã đến hạn nhưng chưa trả.
- Phí cam kết trên phần hạn mức chưa giải ngân nếu hợp đồng quy định đến ngày chấm dứt.
- Phí xử lý tài sản, định giá, công chứng, đăng ký hoặc giải chấp nếu có căn cứ thu.
- Chi phí pháp lý/thu hồi tài sản đã phát sinh và được phép thu.
- Thuế hoặc khoản thu hộ nếu áp dụng, có chứng từ và cơ sở rõ ràng.

Không thu phí chưa phát sinh hoặc không có căn cứ. Không tính phí trả trước hạn trên khoản gốc đã được trả trước đó và đã tính phí trong một giao dịch trước, trừ khi hợp đồng có quy định khác.

## 7. Khoản đã thanh toán, khoản đang chờ và khoản chưa phân bổ

Số tiền tất toán phải trừ các khoản khách hàng đã thanh toán có hiệu lực, nhưng phải tách ba trạng thái:

| Trạng thái | Ví dụ | Cách xử lý trên báo giá |
|---|---|---|
| Đã nhận và đã phân bổ | Tiền đã vào ngân hàng, xác định khoản vay và phân bổ gốc/lãi/phí | Trừ đúng cấu phần đã thanh toán |
| Đã nhận nhưng chưa phân bổ | Tiền vào tài khoản chờ, chưa xác định khoản vay hoặc nội dung | Theo dõi riêng; chỉ trừ sau khi xác định và phân bổ hợp lệ |
| Đang chuyển/chưa rõ kết quả | Ngân hàng nguồn báo đã ghi Nợ nhưng ngân hàng cho vay chưa xác nhận | Không trừ khỏi số tiền tất toán; đưa vào ghi chú tra soát |

Ví dụ khách hàng gửi lệnh 50 triệu đồng trả nợ nhưng giao dịch chưa có xác nhận cuối cùng. Báo giá tất toán vẫn phải tính theo nghĩa vụ chưa được thanh toán. Nếu sau đó tiền được nhận và có ngày giá trị hợp lệ, ngân hàng cập nhật lại báo giá hoặc đối chiếu phần còn phải thu.

Không phát hành xác nhận tất toán chỉ vì khách hàng cung cấp ảnh chụp lệnh chuyển tiền. Cũng không thu lại tiền lần hai nếu tra soát cho thấy lệnh gốc đã hoàn tất.

## 8. Ví dụ tổng hợp tính số tiền tất toán

Giả sử khách hàng yêu cầu tất toán toàn bộ khoản vay vào ngày 30/09. Dữ liệu đã được xác minh:

| Thành phần | Số liệu | Giả định áp dụng |
|---|---:|---|
| Gốc còn lại | 1.200.000.000 đồng | Bao gồm 1,1 tỷ gốc trong hạn và 100 triệu gốc quá hạn |
| Gốc trong hạn chịu lãi thường | 1.100.000.000 đồng | Không đổi trong 20 ngày |
| Lãi suất trong hạn | 10,5%/năm | Cơ sở 365 ngày |
| Lãi suất trên gốc quá hạn | 18%/năm | Áp dụng thay cho lãi trong hạn trên phần 100 triệu quá hạn trong 15 ngày |
| Lãi đến hạn kỳ trước chưa trả | 2.400.000 đồng | Chưa thanh toán |
| Phí đến hạn chưa trả | 1.000.000 đồng | Có căn cứ hợp đồng |
| Phí trả trước hạn | 0,5% | Tính trên toàn bộ gốc tất toán theo giả định hợp đồng |
| Khoản chuyển tiền đang chờ | 50.000.000 đồng | Chưa được ngân hàng cho vay xác nhận, chưa phân bổ |

### 8.1. Tính lãi trong hạn

\[
1.100.000.000\times10,5\%\times\frac{20}{365}
=6.328.767,12\text{ đồng}
\]

### 8.2. Tính lãi trên gốc quá hạn

\[
100.000.000\times18\%\times\frac{15}{365}
=739.726,03\text{ đồng}
\]

Trong ví dụ, mức 18% thay thế lãi trong hạn trên 100 triệu đồng trong 15 ngày quá hạn; không cộng thêm lãi 10,5% trên cùng phần gốc/ngày.

### 8.3. Tính phí trả trước hạn

\[
1.200.000.000\times0,5\%=6.000.000\text{ đồng}
\]

### 8.4. Tổng hợp số tiền cần thanh toán

| Cấu phần | Số tiền |
|---|---:|
| Gốc còn lại | 1.200.000.000 |
| Lãi trong hạn đến ngày tất toán | 6.328.767 |
| Lãi trên gốc quá hạn | 739.726 |
| Lãi đến hạn kỳ trước chưa trả | 2.400.000 |
| Phí đến hạn chưa trả | 1.000.000 |
| Phí trả trước hạn | 6.000.000 |
| **Tổng số tiền tất toán dự kiến** | **1.216.468.493** |
| Khoản chuyển 50 triệu đang chờ | Không khấu trừ |

Số tiền báo giá là 1.216.468.493 đồng theo giả định làm tròn đến đồng ở cuối mỗi cấu phần. Khoản 50 triệu đang chờ không được trừ cho đến khi ngân hàng xác nhận tiền thực nhận, xác định đúng khoản vay và ngày giá trị. Khi khoản đó được ghi nhận, ngân hàng tính lại số tiền còn phải thu theo cách phân bổ được duyệt.

## 9. Tính số tiền thay đổi khi khách hàng thanh toán muộn

Báo giá cần ghi rõ hiệu lực đến ngày nào và cách tính phần tăng thêm nếu tiền về muộn. Nếu dư nợ và lãi suất giữ nguyên qua ngày tiếp theo, có thể tính số lãi tăng thêm mỗi ngày:

\[
\text{Lãi một ngày}
=\sum_j\left(B_j\times\frac{r_j}{D_j}\right)
\]

Trong ví dụ trên:

\[
\begin{aligned}
\text{Lãi/ngày}={}&
1.100.000.000\times\frac{10,5\%}{365}\\
&+100.000.000\times\frac{18\%}{365}\\
={}&365.753,42\text{ đồng/ngày}
\end{aligned}
\]

Nếu báo giá có hiệu lực đến hết 30/09 nhưng tiền chỉ có ngày giá trị 02/10, giả sử có thêm hai ngày tính lãi và không có biến động khác:

\[
365.753,42\times2=731.506,84\text{ đồng}
\]

Số tiền cần thanh toán tăng khoảng 731.507 đồng, thành 1.217.200.000 đồng theo giả định làm tròn. Khi thực tế có biến động dư nợ, thay đổi lãi suất, khoản thanh toán mới hoặc phí phát sinh, phải tính lại toàn bộ các cấu phần liên quan; không chỉ nhân một mức per diem cố định.

## 10. Báo giá tất toán phải có thời hạn hiệu lực

Một báo giá nên nêu:

- Mã khoản vay/hợp đồng và khách hàng.
- Ngày lập báo giá và ngày tất toán dự kiến.
- Ngày giá trị dự kiến và thời điểm cut-off.
- Gốc còn lại tại thời điểm chốt.
- Lãi trong hạn, lãi quá hạn, lãi chậm trả (nếu có).
- Phí trả trước hạn, phí đến hạn và chi phí hợp lệ khác.
- Khoản thanh toán đã nhận/đã phân bổ.
- Khoản đang chờ chưa được trừ.
- Tổng số tiền cần thanh toán.
- Cách tính lãi bổ sung nếu thanh toán sau ngày hiệu lực.
- Đồng tiền, tài khoản nhận tiền và nội dung tham chiếu.
- Người lập, người kiểm tra và người phê duyệt theo thẩm quyền.
- Điều kiện phát hành xác nhận tất toán và giải chấp tài sản.

Thời hạn hiệu lực không nên ghi chung chung “đến khi khách hàng thanh toán”. Cần có ngày/giờ cụ thể hoặc quy tắc xác định rõ, nhất là khi ngày nghỉ, cut-off và thanh toán liên ngân hàng có thể làm thay đổi ngày giá trị.

## 11. Tất toán toàn bộ và trả trước một phần

Tất toán toàn bộ chấm dứt nghĩa vụ khoản vay khi tất cả cấu phần phải trả đã được thanh toán hoặc xử lý theo quyết định hợp lệ. Trả trước một phần chỉ làm giảm một phần gốc và có thể thay đổi lịch trả nợ.

| Nội dung | Tất toán toàn bộ | Trả trước một phần |
|---|---|---|
| Gốc | Thu toàn bộ gốc còn lại | Thu phần gốc khách hàng đề nghị và ngân hàng chấp thuận |
| Lãi | Tính đến ngày giá trị tất toán | Tính đến ngày giá trị khoản trả trước; lãi tiếp tục trên gốc còn lại |
| Phí trả trước hạn | Theo hợp đồng cho toàn bộ số gốc tất toán | Theo hợp đồng cho phần gốc trả trước |
| Lịch trả nợ | Đóng lịch sau khi đủ điều kiện | Tính lại lịch hoặc kỳ hạn theo lựa chọn/điều khoản |
| Tài sản bảo đảm | Xem xét giải chấp toàn bộ khi nghĩa vụ được bảo đảm đã hoàn thành | Tiếp tục giữ bảo đảm trừ phần được giải chấp riêng theo phê duyệt |
| Trạng thái khoản vay | Tất toán/đóng sau khi xác nhận đủ tiền và nghĩa vụ | Tiếp tục hoạt động với dư nợ và lịch mới |

Không gọi một khoản trả trước một phần là tất toán toàn bộ. Không tự giải chấp toàn bộ tài sản chỉ vì khách hàng đã trả một phần gốc.

## 12. Nhiều khoản vay, nhiều tranche hoặc nhiều đồng tiền

Khách hàng có thể có nhiều khoản vay hoặc nhiều tranche trong cùng một hợp đồng. Báo giá phải chỉ rõ phạm vi:

- Tất toán một khoản vay cụ thể.
- Tất toán một tranche/lần rút vốn.
- Tất toán toàn bộ hạn mức và các khoản vay thuộc quan hệ.
- Tất toán một khoản nhưng tài sản bảo đảm vẫn bảo đảm khoản khác.

Nếu các tranche có lãi suất, đồng tiền, ngày đáo hạn hoặc phí khác nhau, tính riêng từng tranche rồi tổng hợp. Không lấy lãi suất bình quân để tính toàn bộ nếu hợp đồng quy định riêng.

Với khoản vay ngoại tệ, phải nêu số tiền tất toán bằng đồng tiền khoản vay. Nếu khách hàng trả bằng đồng tiền khác, xác định tỷ giá, nguồn tỷ giá, thời điểm áp dụng, phí chuyển đổi và bên chịu rủi ro tỷ giá theo hợp đồng. Không tự quy đổi bằng tỷ giá hiện tại không có nguồn.

## 13. Khoản thu hồi, chi phí xử lý tài sản và tiền bán tài sản

Trong trường hợp khoản vay đã chuyển sang thu hồi, số tiền tất toán có thể gồm chi phí thu hồi hoặc khoản phải thu từ việc xử lý tài sản bảo đảm nếu hợp đồng và quy định cho phép. Cần phân biệt:

- Tiền khách hàng tự thanh toán.
- Tiền thu từ bên bảo lãnh hoặc bên có nghĩa vụ trả thay.
- Tiền thu từ bán/đấu giá tài sản bảo đảm.
- Chi phí pháp lý, bảo quản, định giá và xử lý tài sản đã phát sinh hợp lệ.
- Khoản tiền đang bị giữ, tranh chấp hoặc chưa phân bổ.

Tiền thu từ tài sản bảo đảm phải được phân bổ theo thứ tự và quyền ưu tiên áp dụng. Không coi toàn bộ giá bán là khoản giảm gốc nếu một phần phải dùng để thanh toán chi phí hợp lệ, nghĩa vụ ưu tiên hoặc khoản thuế/phí theo quy định.

Nếu số tiền thu hồi không đủ tất toán, phần nghĩa vụ còn thiếu vẫn phải được theo dõi. Nếu thu vượt nghĩa vụ, xử lý phần thừa theo hợp đồng, quyền của các bên và quy định; không tự giữ lại hoặc tự ghi thu nhập.

## 14. Phân bổ khoản tiền tất toán

Khi nhận tiền, ngân hàng phải phân bổ theo hợp đồng và chỉ thị hợp lệ. Một thứ tự minh họa có thể là chi phí hợp lệ, phí, lãi chậm trả, lãi quá hạn, lãi trong hạn rồi gốc; thứ tự thực tế phụ thuộc sản phẩm và quy định.

Bảng phân bổ cần ghi:

- Tổng tiền thực nhận và ngày giá trị.
- Phần phí/chi phí được thu.
- Phần lãi chậm trả và lãi quá hạn được thu.
- Phần lãi trong hạn được thu.
- Phần gốc được thu theo từng khoản/tranche.
- Phần tiền chưa phân bổ hoặc thừa.
- Số dư gốc, lãi và phí còn lại sau phân bổ.

Nếu khách hàng chuyển đúng số tiền báo giá nhưng tiền về muộn khiến phát sinh thêm lãi, ngân hàng phải xác định phần còn thiếu và thông báo. Không đóng khoản vay hoặc phát hành xác nhận tất toán khi vẫn còn nghĩa vụ chưa thanh toán, trừ trường hợp có quyết định miễn/giảm/điều chỉnh hợp lệ.

## 15. Bút toán khi tất toán

Bút toán cụ thể phụ thuộc sơ đồ kế toán của ngân hàng. Ví dụ theo số tiền tại mục 8, giả sử ngân hàng nhận đủ 1.216.468.493 đồng và các khoản lãi/phí đã được ghi nhận phải thu:

| Tài khoản kế toán | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng/tiền thanh toán nhận về | 1.216.468.493 | |
| Cho vay khách hàng - gốc | | 1.200.000.000 |
| Lãi phải thu trong hạn | | 6.328.767 |
| Lãi phải thu trên gốc quá hạn | | 739.726 |
| Lãi đến hạn chưa trả | | 2.400.000 |
| Phí phải thu/thu nhập phí | | 1.000.000 |
| Phí trả trước hạn phải thu/thu nhập phí | | 6.000.000 |

Tổng Có bằng tổng Nợ theo số làm tròn minh họa. Nếu tiền đến từ ngân hàng khác, tài khoản Nợ có thể là tài khoản thanh toán/clearing nhận về. Nếu một cấu phần chưa được ghi nhận phải thu, bút toán phải theo sơ đồ kế toán thực tế, không ghi Có khoản phải thu không tồn tại.

Sau khi hạch toán:

- Dư nợ gốc bằng 0 nếu toàn bộ gốc đã được thu.
- Lãi và phí phải thu bằng 0 nếu đã thu đủ hoặc được điều chỉnh hợp lệ.
- Các khoản tiền chờ/clearing được xử lý theo trạng thái cuối.
- Khoản vay chỉ chuyển trạng thái tất toán khi mọi nghĩa vụ thuộc phạm vi tất toán đã hoàn thành.

## 16. Đóng khoản vay và giải chấp tài sản

Thanh toán đủ số tiền theo báo giá là điều kiện quan trọng nhưng chưa phải lúc nào cũng đồng nghĩa mọi thủ tục đã hoàn tất. Ngân hàng cần xác minh:

- Tiền đã thực nhận, không còn trạng thái pending/clearing chưa rõ.
- Gốc, lãi, phí và chi phí thuộc phạm vi tất toán đã được phân bổ đủ.
- Không còn khoản thanh toán bị đảo hoặc tranh chấp ảnh hưởng số dư.
- Không còn nghĩa vụ khác được bảo đảm bằng cùng tài sản, trừ khi cũng đã hoàn thành hoặc được chấp thuận giữ lại.
- Các phê duyệt miễn/giảm và điều chỉnh đã được ghi nhận.
- Điều kiện phát hành văn bản xác nhận tất toán và giải chấp đã đạt.

Nếu một tài sản bảo đảm cho nhiều khoản vay, tất toán một khoản không tự động giải chấp tài sản. Phải kiểm tra phạm vi nghĩa vụ còn lại và văn bản bảo đảm. Khi đủ điều kiện, ngân hàng thực hiện giải chấp/xóa đăng ký theo đúng tài sản, phần quyền và thủ tục pháp lý.

Không phát hành xác nhận tất toán vô điều kiện chỉ dựa trên lệnh chuyển tiền đã khởi tạo. Cũng không trì hoãn trạng thái đã thanh toán nếu tiền đã có ngày giá trị hợp lệ và đã được phân bổ đủ; các thủ tục giải chấp có thể tiếp tục theo thời gian xử lý riêng.

## 17. Retry cùng lệnh và hai khoản thanh toán độc lập

Khách hàng có thể gửi lại khoản thanh toán vì không nhận được phản hồi. Cần phân biệt retry của cùng một lệnh với hai lệnh hợp lệ cùng trừ tiền trên một tài khoản.

| Trường hợp | Dấu hiệu | Xử lý |
|---|---|---|
| Retry cùng lệnh tất toán | Cùng mã yêu cầu/khóa chống gửi trùng, cùng khoản vay và số tiền | Tra cứu trạng thái gốc; không ghi nhận tiền hoặc phân bổ hai lần |
| Hai khoản thanh toán độc lập | Hai mã lệnh và hai chỉ thị riêng | Ghi nhận cả hai nếu tiền thực nhận; phân bổ theo chỉ thị/hợp đồng |
| Cùng số tiền, cùng tài khoản, khác mã | Có thể là hai khoản thanh toán hợp lệ | Không kết luận trùng chỉ dựa vào số tiền và tài khoản |
| Cùng mã nhưng đổi số tiền/khoản vay | Nội dung không khớp yêu cầu gốc | Báo xung đột; không thay đổi lệnh ban đầu |
| Ngân hàng nguồn ghi Nợ nhưng ngân hàng cho vay chưa nhận | Kết quả chưa rõ | Tra soát mã gốc; không giảm nghĩa vụ và không tạo lệnh thay thế |
| Phản hồi timeout sau khi đã ghi Có | Giao dịch có thể đã hoàn tất | Trả trạng thái gốc; không ghi Có hoặc phân bổ lần hai |

Ví dụ khách hàng cần tất toán 100 triệu đồng. Lệnh PAY-901 chuyển 100 triệu bị timeout và được gửi lại với cùng mã PAY-901. Ngân hàng chỉ ghi nhận một khoản tiền 100 triệu. Sau đó khách hàng chủ động tạo PAY-902 chuyển thêm 20 triệu đồng để thanh toán khoản nghĩa vụ khác; đây là giao dịch độc lập và phải được ghi nhận riêng nếu hợp lệ. Không gộp PAY-902 vào retry PAY-901 chỉ vì cùng tài khoản nguồn.

Không dùng riêng số tiền, tài khoản nguồn và thời điểm để nhận diện trùng. Phải đối chiếu mã lệnh gốc, mã tham chiếu thanh toán, trạng thái clearing, tài khoản nhận và xác nhận của khách hàng.

## 18. Tất toán khi kết quả thanh toán chưa rõ

Các trạng thái thường gặp:

- Lệnh mới được tạo nhưng chưa gửi đi.
- Ngân hàng nguồn đã ghi Nợ.
- Tiền đang ở hệ thống thanh toán/clearing.
- Ngân hàng cho vay đã nhận tiền nhưng chưa xác định khoản vay.
- Đã xác định khoản vay nhưng chưa phân bổ vào gốc/lãi/phí.
- Đã phân bổ một phần.
- Đã phân bổ đủ và có ngày giá trị.
- Bị từ chối, hủy hoặc reversal.

Hồ sơ tra soát cần có mã lệnh, tài khoản nguồn/nhận, số tiền, đồng tiền, ngày khởi tạo, ngày ghi sổ, ngày giá trị dự kiến, trạng thái clearing, bút toán, nội dung phân bổ, người xử lý và hạn xử lý.

Khi kết quả chưa rõ, báo giá phải thể hiện khoản đó chưa được trừ. Nếu tiền được xác nhận sau đó, tính lại số tiền còn phải thanh toán. Không tự tạo lệnh mới để “thử lại” một khoản đã có thể được ghi nhận.

## 19. Điều chỉnh báo giá và kiểm soát phê duyệt

Báo giá có thể thay đổi do:

- Ngày tất toán dự kiến thay đổi.
- Lãi suất thả nổi được điều chỉnh có hiệu lực.
- Phát sinh khoản trả nợ, giải ngân hoặc reversal.
- Phí trả trước hạn được miễn/giảm theo phê duyệt.
- Chi phí thu hồi được xác nhận.
- Tiền đang chờ được nhận và phân bổ.
- Sai lệch dữ liệu hoặc ngày giá trị được điều chỉnh.

Mỗi lần phát hành lại báo giá cần lưu phiên bản trước/sau, cấu phần thay đổi, lý do, người lập, người kiểm tra và người duyệt. Nhân viên không tự sửa tổng số tiền để khớp mong muốn của khách hàng.

Các trường hợp cần thẩm quyền riêng:

- Miễn/giảm phí trả trước hạn.
- Miễn/giảm lãi, lãi quá hạn hoặc chi phí thu hồi.
- Chấp nhận số tiền tất toán thấp hơn nghĩa vụ tính toán.
- Chốt ngày giá trị ngoại lệ.
- Xóa nợ/điều chỉnh tổn thất hoặc xử lý tài sản.
- Phát hành xác nhận tất toán khi còn khoản đang tranh chấp hoặc điều kiện chưa hoàn tất.

## 20. Tải cao và yêu cầu về độ trễ

Cuối tháng, ngày đáo hạn hoặc chiến dịch tất toán trước hạn có thể tạo nhiều yêu cầu báo giá và thanh toán đồng thời. Ngân hàng cần bảo đảm báo giá dùng cùng một trạng thái dư nợ, lãi suất và phí đã được xác định.

Các yêu cầu nghiệp vụ:

- Đo p95/p99 từ lúc nhận yêu cầu báo giá đến khi trả bảng tính chi tiết.
- Đo thời gian từ khi nhận tiền đến khi phân bổ và xác nhận tất toán.
- Xác định SLA cho báo giá chuẩn, báo giá có khoản quá hạn và báo giá cần xử lý ngoại lệ.
- Mỗi báo giá phải có ngày/giờ hết hiệu lực và dữ liệu chốt.
- Retry cùng mã yêu cầu chỉ trả báo giá/trạng thái gốc; không tạo giao dịch thu nợ hoặc ghi Có hai lần.
- Hai khoản thanh toán độc lập phải được ghi nhận riêng dù cùng số tiền/tài khoản.
- Tính số tiền dựa trên dư nợ mới nhất; không dùng snapshot cũ sau khi đã có khoản thu hoặc reversal có hiệu lực.
- Giao dịch chưa rõ kết quả phải giữ trạng thái và mã tham chiếu; không khấu trừ hoặc đóng khoản vay theo giả định.
- Các cấu phần gốc/lãi/phí phải đối soát được với sổ phụ và sổ cái.

Độ trễ thấp không được đánh đổi bằng việc phát hành số tiền tất toán sai hoặc xác nhận đóng khoản vay trước khi tiền thực nhận.

## 21. Đối soát cuối ngày

Đối soát báo giá và tất toán cần nối:

1. Hợp đồng, lịch trả nợ và điều khoản trả trước hạn.
2. Dư nợ gốc theo từng khoản vay/tranche.
3. Lãi trong hạn, lãi quá hạn và lãi chậm trả.
4. Phí, chi phí thu hồi và các khoản miễn/giảm.
5. Ngày lập báo giá, ngày tất toán dự kiến và ngày giá trị thực tế.
6. Các khoản thanh toán đã nhận, đang chờ và chưa phân bổ.
7. Mã lệnh retry và các khoản thanh toán độc lập.
8. Bút toán thu gốc, thu lãi, thu phí và clearing.
9. Trạng thái khoản vay, số dư còn lại và xác nhận tất toán.
10. Tình trạng tài sản bảo đảm, nghĩa vụ khác và hồ sơ giải chấp.
11. Báo giá cũ/mới, người lập, người kiểm tra và người duyệt.
12. Các ngoại lệ chưa rõ kết quả, người phụ trách và hạn xử lý.

Mọi chênh lệch phải truy được đến cấu phần, mã giao dịch, ngày giá trị và bút toán. Không dùng một khoản điều chỉnh tổng không có căn cứ để làm cho khoản vay hiển thị số dư bằng 0.

## 22. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm tra | Kết quả mong đợi |
|---|---|---|
| PAY-01 | Khoản vay có gốc trong hạn và gốc quá hạn | Tổng gốc tất toán gồm cả hai phần đúng một lần; không cộng gốc quá hạn lần thứ hai. |
| PAY-02 | Có lãi phát sinh từ ngày trả lãi gần nhất đến ngày tất toán | Tính lãi đến ngày giá trị dự kiến theo dư nợ, lãi suất, số ngày và cơ sở ngày trong hợp đồng. |
| PAY-03 | Lãi suất thay đổi giữa kỳ | Chia khoảng tại ngày hiệu lực; không áp dụng lãi suất mới cho ngày trước hiệu lực. |
| PAY-04 | Có gốc quá hạn | Tính lãi trên gốc quá hạn theo mức và thời gian áp dụng; không tính trùng lãi trong hạn trên cùng phần gốc/ngày nếu mức quá hạn thay thế. |
| PAY-05 | Có lãi đến hạn kỳ trước chưa trả | Cộng riêng vào số tiền tất toán; không cộng vào gốc nếu chưa vốn hóa hợp lệ. |
| PAY-06 | Có lãi chậm trả trên tiền lãi | Chỉ tính khi hợp đồng/quy định cho phép; dùng đúng cơ sở và mức áp dụng. |
| PAY-07 | Có phí đến hạn chưa trả | Cộng đúng phí có căn cứ và chứng từ; không làm tăng gốc. |
| PAY-08 | Phí trả trước hạn tính theo phần gốc tất toán | Dùng đúng cơ sở/tỷ lệ/thời điểm trong hợp đồng; không áp dụng trên số tiền không thuộc cơ sở. |
| PAY-09 | Phí trả trước hạn được miễn/giảm | Chỉ giảm khi có phê duyệt hợp lệ; lưu lý do và phạm vi. |
| PAY-10 | Có chi phí pháp lý/thu hồi tài sản | Chỉ đưa vào báo giá khoản được phép thu, đã phát sinh và có chứng từ/phê duyệt. |
| PAY-11 | Hạn mức được duyệt nhưng chưa giải ngân | Không đưa phần chưa rút vào gốc tất toán; phí cam kết nếu có được tính riêng. |
| PAY-12 | Khoản thanh toán đã nhận và phân bổ | Trừ đúng cấu phần đã thanh toán, đúng ngày giá trị và chỉ một lần. |
| PAY-13 | Lệnh chuyển tiền đang chờ hoặc chưa rõ kết quả | Không trừ khỏi số tiền tất toán; hiển thị trạng thái và mã tra soát. |
| PAY-14 | Tiền đã nhận nhưng chưa xác định khoản vay | Theo dõi khoản chưa phân bổ; không tự trừ vào gốc/lãi. |
| PAY-15 | Báo giá cho ngày 30/09 nhưng tiền có ngày giá trị 02/10 | Tính lại lãi và các khoản thay đổi đến ngày giá trị thực tế; không dùng nguyên số báo giá cũ. |
| PAY-16 | Báo giá có hiệu lực đến một thời điểm cụ thể | Hiển thị ngày/giờ hết hiệu lực, cut-off và cách tính bổ sung sau hạn. |
| PAY-17 | Gốc trong hạn và gốc quá hạn cùng tồn tại | Tách hai cơ sở lãi; tổng gốc không bị cộng trùng. |
| PAY-18 | Nhiều tranche có lãi suất/đồng tiền khác nhau | Tính riêng từng tranche và tổng hợp theo đồng tiền/quy tắc quy đổi. |
| PAY-19 | Khách hàng tất toán một tranche, còn tranche khác | Chỉ đóng tranche thuộc phạm vi; khoản vay/tài sản bảo đảm còn lại được kiểm tra riêng. |
| PAY-20 | Khách hàng trả trước một phần | Chỉ giảm gốc theo số thực nhận và phân bổ; tính lại lãi/lịch còn lại theo hợp đồng. |
| PAY-21 | Khách hàng trả đủ gốc nhưng còn lãi/phí | Chưa xác nhận hoàn tất toàn bộ nghĩa vụ cho đến khi cấu phần còn thiếu được xử lý. |
| PAY-22 | Tài sản bảo đảm cho nhiều khoản vay | Không giải chấp toàn bộ khi một khoản vay được tất toán nhưng nghĩa vụ khác còn hiệu lực. |
| PAY-23 | Khách hàng chuyển tiền đúng số báo giá nhưng tiền về muộn | Tính bổ sung lãi theo ngày giá trị thực tế và thông báo phần chênh lệch. |
| PAY-24 | Cùng mã lệnh tất toán được gửi lại do timeout | Tra cứu trạng thái gốc; không ghi nhận tiền, phân bổ hoặc đóng khoản vay lần hai. |
| PAY-25 | Hai khoản thanh toán độc lập cùng số tiền và tài khoản nguồn | Ghi nhận riêng nếu có hai mã/chỉ thị hợp lệ và tiền thực nhận; không gộp theo số tiền. |
| PAY-26 | Cùng mã lệnh nhưng thay đổi số tiền hoặc khoản vay | Báo xung đột; không sửa nội dung lệnh gốc. |
| PAY-27 | Ngân hàng nguồn đã ghi Nợ nhưng ngân hàng cho vay chưa nhận | Giữ trạng thái chưa rõ, tra soát; không xác nhận tất toán. |
| PAY-28 | Khoản thanh toán bị reversal sau khi báo giá đã phát hành | Tính lại dư nợ/lãi, phát hành phiên bản báo giá mới và lưu dấu vết. |
| PAY-29 | Nhiều yêu cầu báo giá/tất toán đồng thời | Đo p95/p99; dùng trạng thái dư nợ mới nhất; không bỏ sót hoặc ghi nhận trùng khoản thanh toán. |
| PAY-30 | Đối soát cuối ngày sau tất toán | Gốc/lãi/phí, tiền nhận, bút toán, trạng thái khoản vay và điều kiện giải chấp khớp; ngoại lệ có người xử lý và hạn xử lý. |

Tính số tiền cần thanh toán tại ngày tất toán dự kiến đạt yêu cầu khi báo giá có thời điểm hiệu lực rõ ràng, gốc được xác định từ các biến động đã có hiệu lực, lãi được tính đến đúng ngày giá trị, phí và chi phí có căn cứ, khoản đã nhận được trừ đúng một lần, khoản đang chờ không bị coi là đã thanh toán, và kết quả có thể đối soát đến từng cấu phần/bút toán.
