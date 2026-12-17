# Thực hành đối chiếu bảng tính lãi với bút toán trả lãi

Đối chiếu bảng tính lãi với bút toán trả lãi nhằm xác nhận ngân hàng đã tính đúng quyền lợi lãi của khách hàng, ghi nhận đúng chi phí và nghĩa vụ phải trả, thanh toán đúng người nhận và không trả lãi trùng. Bảng tính lãi thể hiện số tiền khách hàng được hưởng theo hợp đồng và thời gian thực gửi. Sổ kế toán thể hiện chi phí lãi đã ghi nhận, khoản lãi phải trả còn tồn và số tiền thực tế đã thanh toán hoặc nhập gốc.

Ba số tiền này có liên quan nhưng không nhất thiết bằng nhau tại mọi thời điểm:

- **Lãi tính được:** số lãi theo điều khoản sản phẩm cho một kỳ hoặc đến ngày chốt.
- **Lãi đã dự trả/đã ghi nhận:** phần chi phí lãi và nghĩa vụ phải trả đã được hạch toán trong sổ.
- **Lãi đã trả:** phần lãi đã được chuyển vào tài khoản thanh toán, chi tiền mặt, chuyển ra ngân hàng khác hoặc nhập vào gốc tiền gửi theo chỉ thị hợp lệ.

Nếu chỉ so sánh tổng lãi trên bảng tính với một bút toán chi tiền mà không xét số dư lãi phải trả đầu kỳ, các lần dự trả trước đó và những khoản đã trả định kỳ, kết quả đối chiếu có thể sai. Việc kiểm tra phải đi từ từng khoản tiền gửi, từng kỳ tính lãi và từng mã thanh toán đến sổ chi tiết và sổ cái.

## 1. Phân biệt lãi tính, lãi dự trả, lãi phải trả và lãi đã thanh toán

Đối với tiền gửi có kỳ hạn, ngân hàng nhận tiền của khách hàng và có nghĩa vụ hoàn trả gốc cùng lãi theo hợp đồng. Tiền gửi là khoản nợ phải trả của ngân hàng. Chi phí lãi phản ánh chi phí ngân hàng phát sinh để sử dụng nguồn vốn đó; lãi phải trả phản ánh nghĩa vụ lãi chưa thanh toán.

| Khái niệm | Ý nghĩa nghiệp vụ | Nơi cần đối chiếu |
|---|---|---|
| Lãi tính theo bảng | Số lãi được tính từ gốc, lãi suất, thời gian, quy ước ngày và điều khoản | Bảng tính lãi/chi tiết khoản tiền gửi |
| Lãi dự trả | Phần chi phí lãi được ghi nhận theo thời gian trước khi thực trả, tùy quy trình kế toán | Tài khoản chi phí lãi và lãi phải trả |
| Lãi phải trả cuối kỳ | Nghĩa vụ lãi còn chưa thanh toán sau các lần trả, nhập gốc và điều chỉnh | Sổ chi tiết lãi phải trả và sổ cái |
| Lãi đã trả | Khoản đã được thanh toán cho khách hàng hoặc chuyển sang khoản tiền gửi khác | Chứng từ chi trả, tài khoản nhận, tiền mặt hoặc tài khoản thanh toán |
| Lãi nhập gốc | Lãi được cộng vào tiền gửi gốc theo chỉ thị tái tục hoặc điều khoản sản phẩm | Bút toán giảm lãi phải trả và tăng nghĩa vụ tiền gửi có kỳ hạn |
| Lãi điều chỉnh/đảo | Chênh lệch được sửa bằng bút toán có tham chiếu đến giao dịch gốc | Nhật ký điều chỉnh và bút toán đối ứng |

### Mối quan hệ giữa các số liệu

Với một khoản tiền gửi, một kỳ và cùng phạm vi tính lãi, có thể kiểm soát:

\[
\begin{aligned}
\text{Lãi phải trả cuối kỳ}
=&\ \text{Lãi phải trả đầu kỳ}\\
&+\text{Lãi dự trả/ghi nhận tăng trong kỳ}\\
&+\text{Điều chỉnh tăng hợp lệ}\\
&-\text{Lãi đã thanh toán}\\
&-\text{Lãi đã nhập gốc}\\
&-\text{Điều chỉnh giảm hợp lệ}
\end{aligned}
\]

Đây là phương trình đối chiếu nghĩa vụ lãi phải trả. Nếu ngân hàng sử dụng tài khoản trung gian hoặc cách hạch toán khác cho lãi trả trước, phải bổ sung các cấu phần tương ứng thay vì ép mọi trường hợp vào một công thức duy nhất.

Không được coi lãi đã dự trả là lãi đã trả cho khách hàng. Bút toán dự trả thường làm tăng chi phí lãi và nghĩa vụ phải trả; nó chưa làm tăng số dư tài khoản thanh toán của khách hàng và chưa làm giảm tiền mặt hoặc tiền thanh toán của ngân hàng.

## 2. Dữ liệu cần có trong bảng tính lãi

Bảng tính chỉ đối chiếu được với sổ khi xác định đúng khoản tiền gửi, phiên bản điều khoản và kỳ hạch toán. Tối thiểu cần có các nhóm dữ liệu sau:

| Nhóm dữ liệu | Trường cần có | Mục đích kiểm soát |
|---|---|---|
| Định danh | Mã khách hàng, mã khoản tiền gửi, mã chứng chỉ/hợp đồng, mã sản phẩm | Ghép đúng hồ sơ với bút toán và thanh toán |
| Chủ thể | Chủ sở hữu, đồng chủ, người đại diện/ủy quyền nếu có | Xác định người có quyền hưởng và nhận lãi |
| Tiền tệ | Đồng tiền gốc, đồng tiền trả lãi | Không cộng hoặc đối chiếu chéo nguyên tệ |
| Số tiền gốc | Gốc đầu kỳ, biến động gốc, gốc tính lãi | Xác định cơ sở tính lãi theo từng khoảng thời gian |
| Thời gian | Ngày giá trị bắt đầu, ngày kết thúc, ngày hạch toán, kỳ tính lãi | Xác định số ngày được tính và kỳ ghi nhận |
| Lãi suất | Lãi suất hợp đồng, lãi suất từng giai đoạn, ngày hiệu lực | Áp dụng đúng mức lãi tại đúng khoảng thời gian |
| Quy ước tính | Cơ sở ngày, cách tính ngày đầu/cuối, phương pháp lãi đơn/lãi nhập gốc | Tính cùng một quy tắc với điều khoản |
| Cách trả lãi | Cuối kỳ, định kỳ, trả trước hoặc nhập gốc | Phân biệt lãi phát sinh và lãi đã thanh toán |
| Khấu trừ | Thuế/phí hoặc khoản điều chỉnh nếu có căn cứ | Đối chiếu lãi gộp với tiền thực nhận |
| Kết quả tính | Lãi gộp, lãi được hưởng, lãi đã trả, lãi còn phải trả | Xác định nghĩa vụ còn lại |
| Kế toán | Mã bút toán dự trả, mã bút toán thanh toán, tài khoản Nợ/Có | Truy vết từ bảng tính sang sổ |
| Thanh toán | Mã lệnh, tài khoản nhận, ngày thanh toán, trạng thái | Xác nhận tiền đã đến đúng nơi và đúng một lần |

### Phải dùng đúng phiên bản điều khoản

Một bảng tính dùng lãi suất hiện tại cho khoản tiền gửi mở từ kỳ trước có thể tính sai. Hồ sơ phải chỉ ra điều khoản và biểu lãi suất áp dụng cho khoản tiền gửi đó, bao gồm thay đổi đã có hiệu lực trong kỳ nếu hợp đồng cho phép.

Các quy tắc cần xác định rõ:

- Lãi suất cố định hay thay đổi theo từng giai đoạn.
- Cơ sở ngày 360, 365, 366 hoặc cách tính khác được hợp đồng quy định.
- Ngày gửi và ngày đáo hạn có được tính vào số ngày hưởng lãi hay không.
- Cách xử lý ngày nghỉ, ngày lễ và giờ cắt ngày.
- Lãi tính theo số dư gốc cố định hay số dư thay đổi theo ngày.
- Lãi tính đơn hay có nhập lãi vào gốc.
- Cách làm tròn ở cấp ngày, kỳ hoặc toàn bộ giao dịch.

Không tự chọn 365 ngày hoặc cách tính bao gồm cả ngày đầu và ngày cuối cho mọi sản phẩm. Bảng tính phải dùng đúng quy tắc trong hợp đồng và phiên bản điều khoản.

## 3. Cách tính lãi để kiểm tra bảng tính

Với khoản tiền gửi có gốc và lãi suất không đổi trong suốt khoảng thời gian, nếu sản phẩm dùng lãi đơn theo ngày:

\[
\text{Lãi}
=\text{Gốc tính lãi}
\times\text{Lãi suất năm}
\times\frac{\text{Số ngày tính lãi}}{\text{Cơ sở ngày}}
\]

Nếu gốc hoặc lãi suất thay đổi trong kỳ, phải chia kỳ thành các khoảng có cùng gốc và lãi suất:

\[
\text{Lãi kỳ}
=\sum_{i=1}^{n}
\left(
\text{Gốc}_i
\times\text{Lãi suất}_i
\times\frac{\text{Số ngày}_i}{\text{Cơ sở ngày}_i}
\right)
\]

Đối với sản phẩm có lãi nhập gốc, lãi suất bậc thang, lãi tính theo số dư thực tế hoặc phương pháp riêng, phải sử dụng công thức sản phẩm. Công thức trên chỉ phù hợp với trường hợp lãi đơn theo ngày đã nêu.

### Ví dụ tính lãi một khoản tiền gửi

Giả sử khoản tiền gửi có các điều kiện minh họa:

- Gốc: 500.000.000 VND.
- Lãi suất cố định: 4,8%/năm.
- Thời gian tính lãi: 90 ngày.
- Cơ sở ngày: 365 ngày.
- Phương pháp: lãi đơn, không thay đổi gốc và lãi suất.
- Làm tròn đến đồng ở từng kỳ tháng theo giả định ví dụ.

Lãi toàn kỳ trước khi làm tròn:

\[
500.000.000\times4,8\%\times\frac{90}{365}
=5.917.808,219\;\text{VND}
\]

Nếu chia kỳ thành 31 ngày, 28 ngày và 31 ngày, bảng tính có thể trình bày:

| Khoảng tính | Số ngày | Công thức | Lãi trước làm tròn |
|---|---:|---|---:|
| Kỳ 1 | 31 | 500.000.000 × 4,8% × 31/365 | 2.038.356,164 VND |
| Kỳ 2 | 28 | 500.000.000 × 4,8% × 28/365 | 1.841.095,890 VND |
| Kỳ 3 | 31 | 500.000.000 × 4,8% × 31/365 | 2.038.356,164 VND |
| **Tổng** | **90** | | **5.917.808,219 VND** |

Theo giả định làm tròn từng kỳ đến đồng, lãi lần lượt là 2.038.356 VND, 1.841.096 VND và 2.038.356 VND. Tổng lãi là **5.917.808 VND**. Nếu hợp đồng yêu cầu giữ độ chính xác cao trong từng ngày và chỉ làm tròn khi thanh toán, kết quả có thể khác cách làm tròn theo kỳ; phải dùng cùng quy tắc cho bảng tính và kế toán.

### Ví dụ gợi ý cấu trúc bảng tính

| Mã khoản tiền gửi | Khoảng tính | Gốc tính lãi | Lãi suất năm | Số ngày | Cơ sở ngày | Lãi tính |
|---|---|---:|---:|---:|---:|---:|
| TD-EX-001 | Ngày 1-31 | 500.000.000 | 4,8% | 31 | 365 | 2.038.356 |
| TD-EX-001 | Ngày 32-59 | 500.000.000 | 4,8% | 28 | 365 | 1.841.096 |
| TD-EX-001 | Ngày 60-90 | 500.000.000 | 4,8% | 31 | 365 | 2.038.356 |

Ngày trong bảng chỉ để minh họa ba khoảng có tổng 90 ngày; khi triển khai phải xác định ngày bắt đầu/kết thúc thực tế theo hợp đồng. Không sao chép ngày ví dụ làm quy tắc chung.

Trong bảng tính, có thể dùng công thức dạng:

    =ROUND(Principal*AnnualRate*InterestDays/DayBasis,0)

Tên cột và dấu phân cách đối số có thể khác theo ngôn ngữ/cấu hình bảng tính. Điều quan trọng là InterestDays và DayBasis được xác định từ điều khoản, không nhập mặc định không kiểm soát.

### Khi gốc hoặc lãi suất thay đổi

Giả sử một sản phẩm tiền gửi cho phép bổ sung gốc trong kỳ: gốc tính lãi là 500 triệu đồng trong 30 ngày đầu, sau đó tăng hợp lệ thành 600 triệu đồng trong 20 ngày tiếp theo. Bảng tính phải chia thành hai đoạn:

\[
I=500.000.000\times r\times\frac{30}{B}
+600.000.000\times r\times\frac{20}{B}
\]

Trong đó (r) là lãi suất năm và (B) là cơ sở ngày theo sản phẩm. Nếu lãi suất thay đổi giữa kỳ, tiếp tục chia đoạn theo ngày hiệu lực mới. Không lấy gốc cuối kỳ nhân với toàn bộ số ngày vì sẽ tính lãi cho phần gốc chưa tồn tại ở đầu kỳ.

## 4. Từ bảng tính sang bút toán dự trả

Khi lãi phát sinh theo thời gian nhưng chưa đến ngày thanh toán, ngân hàng thường ghi nhận chi phí lãi và nghĩa vụ lãi phải trả theo chính sách kế toán. Bút toán minh họa:

| Tài khoản kế toán | Nợ/Có | Ý nghĩa |
|---|---|---|
| Chi phí lãi tiền gửi | Nợ | Ghi nhận chi phí vốn phát sinh trong kỳ |
| Lãi phải trả cho khách hàng | Có | Ghi nhận nghĩa vụ lãi chưa thanh toán |

Tên tài khoản và cách phân nhóm chi tiết tùy hệ thống kế toán của ngân hàng. Không gán mã tài khoản cụ thể nếu chưa có sơ đồ tài khoản được phê duyệt.

Với ví dụ 90 ngày ở trên, nếu ngân hàng dự trả theo từng kỳ tháng và làm tròn như giả định:

| Kỳ | Lãi tính từ bảng | Bút toán dự trả minh họa |
|---|---:|---|
| Kỳ 1 | 2.038.356 VND | Nợ chi phí lãi 2.038.356 / Có lãi phải trả 2.038.356 |
| Kỳ 2 | 1.841.096 VND | Nợ chi phí lãi 1.841.096 / Có lãi phải trả 1.841.096 |
| Kỳ 3 | 2.038.356 VND | Nợ chi phí lãi 2.038.356 / Có lãi phải trả 2.038.356 |
| **Tổng** | **5.917.808 VND** | **Nợ chi phí lãi 5.917.808 / Có lãi phải trả 5.917.808** |

Sau ba kỳ, lãi phải trả tăng 5.917.808 VND nếu chưa có khoản thanh toán, nhập gốc hoặc điều chỉnh khác. Số dư gốc tiền gửi vẫn là 500 triệu đồng; bút toán dự trả không làm tăng số dư tiền gửi của khách hàng.

### Phân biệt dự trả và trả lãi

Không ghi Nợ chi phí lãi/Có tiền gửi thanh toán ngay khi chỉ mới dự trả lãi. Nếu ghi như vậy, ngân hàng sẽ thể hiện khách hàng đã nhận tiền dù thực tế chưa được thanh toán.

Ngược lại, khi đến kỳ thanh toán, nếu lãi đã được dự trả đầy đủ, không ghi chi phí lãi lần thứ hai. Bút toán thanh toán phải giảm nghĩa vụ lãi phải trả và ghi tăng khoản tiền gửi thanh toán, tiền mặt hoặc tài khoản thanh toán phù hợp.

## 5. Bút toán khi trả lãi cho khách hàng

### Trả lãi vào tài khoản thanh toán cùng ngân hàng

Nếu lãi 5.917.808 VND đã được dự trả đủ, bút toán thanh toán minh họa:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Lãi phải trả cho khách hàng | Nợ | 5.917.808 VND |
| Tiền gửi thanh toán của khách hàng | Có | 5.917.808 VND |

Khoản lãi phải trả giảm về 0 cho kỳ đã thanh toán; số dư tài khoản thanh toán của khách hàng tăng 5.917.808 VND. Không ghi thêm Nợ chi phí lãi nếu chi phí đã được ghi nhận đầy đủ trong các kỳ dự trả.

Nếu khách hàng đồng thời tất toán gốc tiền gửi có kỳ hạn 500 triệu đồng, bút toán tổng hợp minh họa:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Tiền gửi có kỳ hạn của khách hàng | Nợ | 500.000.000 VND |
| Lãi phải trả cho khách hàng | Nợ | 5.917.808 VND |
| Tiền gửi thanh toán của khách hàng | Có | 505.917.808 VND |

Sau khi giao dịch hoàn tất, khoản tiền gửi có kỳ hạn được tất toán, số dư gốc bằng 0; tài khoản thanh toán tăng 505.917.808 VND. Đây là ví dụ không có thuế, phí hoặc khoản lãi đã trả trước cần điều chỉnh.

### Trả lãi bằng tiền mặt

Nếu khách hàng nhận lãi bằng tiền mặt, khoản Có sẽ là tiền mặt tại quỹ theo quy trình:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Lãi phải trả cho khách hàng | Nợ | 5.917.808 VND |
| Tiền mặt tại quỹ | Có | 5.917.808 VND |

Phải có chứng từ chi, xác minh đúng người nhận và bằng chứng bàn giao. Bút toán lãi phải trả giảm chỉ khi khoản chi được thực hiện hợp lệ; không đánh dấu đã trả chỉ vì đã lập phiếu chi.

### Trả lãi sang ngân hàng khác

Nếu khách hàng chỉ định nhận lãi qua chuyển khoản liên ngân hàng, cần phân biệt lúc ngân hàng ghi nhận lệnh chi và lúc hệ thống thanh toán xác nhận quyết toán. Tùy quy trình, ngân hàng có thể:

- Nợ lãi phải trả và Có tài khoản phải trả chuyển tiền/tài khoản thanh toán trung gian khi lệnh được chấp nhận.
- Khi quyết toán, tất toán tài khoản trung gian với tài khoản thanh toán liên ngân hàng tương ứng.

Không coi lệnh đã gửi đi là bằng chứng người nhận đã nhận tiền. Nếu kết quả chưa rõ, phải tra soát theo mã thanh toán và không gửi lại lệnh mới làm phát sinh trả lãi hai lần.

### Trả lãi định kỳ

Với sản phẩm trả lãi hằng tháng/quý, mỗi kỳ cần đối chiếu riêng:

- Lãi tính cho kỳ.
- Lãi dự trả đã ghi nhận đến ngày thanh toán.
- Lãi thực trả.
- Phần lãi còn phải trả hoặc chênh lệch điều chỉnh.

Sau mỗi lần trả, khoản lãi phải trả của phần đã thanh toán giảm tương ứng. Không cộng các khoản lãi định kỳ đã trả vào số lãi cuối kỳ một lần nữa.

### Nhập lãi vào gốc khi tái tục

Nếu khách hàng chọn tái tục cả gốc và lãi, bút toán phải giảm nghĩa vụ lãi phải trả và tăng nghĩa vụ tiền gửi có kỳ hạn mới:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Lãi phải trả cho khách hàng | Nợ | 5.917.808 VND |
| Tiền gửi có kỳ hạn kỳ mới | Có | 5.917.808 VND |

Đồng thời, gốc kỳ cũ được chuyển sang gốc kỳ mới theo bút toán tái tục tương ứng. Phải xác nhận chỉ thị tái tục còn hiệu lực và đúng chủ thể; không tự nhập lãi vào gốc nếu khách hàng chọn nhận lãi vào tài khoản thanh toán.

### Trường hợp chưa dự trả trước đó

Nếu chính sách kế toán ghi nhận lãi trực tiếp tại thời điểm thanh toán và không có số dư lãi phải trả trước đó, bút toán có thể ghi:

| Tài khoản kế toán | Nợ/Có | Số tiền |
|---|---|---:|
| Chi phí lãi tiền gửi | Nợ | 5.917.808 VND |
| Tiền gửi thanh toán của khách hàng hoặc tiền mặt | Có | 5.917.808 VND |

Đây là cách hạch toán cho trường hợp không có khoản dự trả đã ghi nhận. Không được vừa ghi Nợ chi phí lãi trực tiếp khi trả, vừa ghi Nợ lãi phải trả cho cùng một phần lãi đã dự trả trước đó.

### Thuế và khoản khấu trừ

Nếu quy định pháp luật và sản phẩm yêu cầu khấu trừ thuế hoặc khoản khác, phải phân biệt lãi gộp với tiền thực nhận. Ví dụ về cấu trúc bút toán khi có khấu trừ:

- Nợ lãi phải trả theo tổng lãi gộp.
- Có tiền gửi thanh toán/tiền mặt theo số lãi ròng trả khách hàng.
- Có khoản phải nộp tương ứng với số thuế/khấu trừ.

Không tự áp dụng thuế hoặc phí theo ví dụ; cần căn cứ loại khách hàng, loại thu nhập, quy định và điều khoản tại thời điểm trả.

## 6. Đối chiếu bảng tính với sổ kế toán

Đối chiếu nên thực hiện theo từng khoản tiền gửi và từng kỳ trước khi tổng hợp theo sản phẩm, chi nhánh hoặc đồng tiền. Tổng số toàn ngân hàng có thể khớp dù một khoản bị thiếu và một khoản khác bị ghi thừa; vì vậy không chỉ đối chiếu tổng cuối cùng.

### Đối chiếu theo từng khoản tiền gửi

| Nội dung | Bảng tính lãi | Sổ kế toán/chứng từ | Điều kiện khớp |
|---|---|---|---|
| Mã khoản tiền gửi | Mã hợp đồng/chứng chỉ | Mã tài khoản chi tiết/mã tham chiếu | Cùng một khoản tiền gửi |
| Gốc tính lãi | Gốc và lịch sử biến động | Số dư gốc trên sổ chi tiết | Khớp theo từng ngày/khoảng tính |
| Lãi suất | Mức lãi và ngày hiệu lực | Phiên bản sản phẩm/điều khoản | Đúng lãi suất áp dụng cho từng ngày |
| Số ngày | Ngày bắt đầu, kết thúc, số ngày | Ngày giá trị/ngày hạch toán | Cùng quy tắc đếm ngày |
| Lãi phát sinh | Lãi gộp tính trong kỳ | Nợ chi phí lãi/Có lãi phải trả | Khớp sau quy tắc làm tròn và điều chỉnh |
| Lãi đã trả | Số tiền và kỳ thanh toán | Nợ lãi phải trả/Có tiền gửi, tiền mặt hoặc tài khoản trung gian | Khớp theo mã thanh toán và trạng thái |
| Lãi nhập gốc | Phần lãi được tái tục | Nợ lãi phải trả/Có tiền gửi có kỳ hạn mới | Khớp chỉ thị tái tục và số tiền |
| Lãi còn phải trả | Số lãi chưa thanh toán | Số dư tài khoản lãi phải trả | Khớp theo khoản tiền gửi và đồng tiền |

### Phương trình đối chiếu lãi phải trả

Với khoản tiền gửi có dự trả:

\[
\begin{aligned}
\text{Số dư lãi phải trả cuối kỳ}
=&\ \text{Số dư đầu kỳ}\\
&+\text{Lãi dự trả trong kỳ}\\
&+\text{Điều chỉnh tăng}\\
&-\text{Lãi đã trả}\\
&-\text{Lãi nhập gốc}\\
&-\text{Điều chỉnh giảm}
\end{aligned}
\]

Ví dụ, lãi phải trả đầu kỳ bằng 0, phát sinh dự trả 5.917.808 VND, thanh toán 5.917.808 VND và không có điều chỉnh/nhập gốc. Số dư lãi phải trả cuối kỳ bằng 0.

Nếu mới dự trả 5.917.808 VND nhưng chỉ thanh toán 4.000.000 VND, số dư lãi phải trả còn 1.917.808 VND. Không ghi nhận toàn bộ 5.917.808 VND là đã trả chỉ vì bảng tính đã tính đủ lãi.

### Đối chiếu chi phí lãi

Tổng lãi tính từ bảng là cơ sở kiểm tra chi phí lãi, nhưng cần xét:

- Số dư chi phí lãi đã ghi nhận trong kỳ.
- Các bút toán dự trả/đảo dự trả.
- Điều chỉnh do thay đổi gốc, lãi suất hoặc ngày tính.
- Lãi trả trước và phân bổ theo kỳ nếu sản phẩm có cấu trúc này.
- Phân loại tài khoản kế toán và đồng tiền.

Nếu chi phí lãi đã được dự trả theo tháng, khi trả lãi tại đáo hạn không được ghi chi phí thêm lần nữa. Nếu có chênh lệch giữa lãi tính và lãi dự trả, phải ghi nhận phần điều chỉnh đúng kỳ và có căn cứ.

### Đối chiếu thanh toán

Đối với từng khoản trả lãi, so khớp:

- Mã khoản tiền gửi và mã kỳ trả lãi.
- Mã lệnh thanh toán/phiếu chi.
- Chủ thể hưởng lãi và tài khoản nhận.
- Đồng tiền, số tiền gộp, số tiền khấu trừ và số tiền ròng.
- Ngày lập lệnh, ngày ghi sổ và ngày quyết toán.
- Trạng thái: chờ duyệt, đã duyệt, đã gửi, thành công, thất bại, trả lại hoặc chưa rõ kết quả.

Một lệnh đã được duyệt nhưng chưa gửi không phải lãi đã trả. Một lệnh đã gửi nhưng chưa quyết toán cũng chưa chắc đã hoàn tất. Chỉ kết luận đã trả khi có bằng chứng phù hợp với phương thức thanh toán.

## 7. Các sai lệch thường gặp và cách xử lý

| Sai lệch | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| Bảng tính cao hơn sổ dự trả | Sai số ngày, sai cơ sở ngày, sai lãi suất hoặc thiếu bút toán dự trả | So sánh điều khoản, ngày giá trị, gốc từng đoạn và lịch bút toán |
| Bảng tính thấp hơn sổ dự trả | Dự trả trùng kỳ, lãi suất/gốc bị nhập cao, chưa đảo dự trả kỳ trước | Truy vết mã khoản tiền gửi và các bút toán đã ghi nhận |
| Lãi tính đúng nhưng số tiền trả thấp hơn | Có khấu trừ hợp lệ, trả một phần hoặc lệnh bị trả lại | Đối chiếu lãi gộp, khoản khấu trừ, số ròng và trạng thái thanh toán |
| Lãi phải trả cuối kỳ còn số dư dù đã trả | Bút toán thanh toán chưa ghi Nợ lãi phải trả hoặc ghép sai mã | Kiểm tra tài khoản đối ứng, mã khoản tiền gửi và mã thanh toán |
| Lãi phải trả âm | Trả trùng, thanh toán lớn hơn nghĩa vụ hoặc nhập gốc hai lần | Dừng thanh toán tiếp theo, tra soát bút toán và xử lý điều chỉnh có phê duyệt |
| Chi phí lãi cao hơn bảng tính | Ghi chi phí hai lần khi dự trả và thanh toán, hoặc bút toán trùng | Kiểm tra có Nợ chi phí trực tiếp khi số lãi đã nằm trong lãi phải trả không |
| Tiền gửi gốc thay đổi nhưng lãi không đổi | Bảng tính dùng gốc cuối kỳ cho toàn kỳ hoặc không chia đoạn | Tính lại theo lịch sử biến động gốc và ngày hiệu lực |
| Số ngày lệch một ngày | Quy tắc bao gồm ngày đầu/cuối hoặc giờ cắt ngày không thống nhất | Đối chiếu điều khoản và ngày giá trị, không tự sửa ngày |
| Sai lệch do làm tròn | Làm tròn theo ngày ở bảng nhưng theo kỳ ở sổ | Xác định quy tắc làm tròn chuẩn và tính lại cùng cấp |
| Lãi trả sai tài khoản | Hồ sơ tài khoản nhận cũ, sai chủ thể hoặc chỉ thị thay đổi chưa hiệu lực | Kiểm tra quyền nhận, lịch sử chỉ thị và trạng thái lệnh |
| Giao dịch thanh toán timeout | Mất phản hồi sau khi lệnh đã ghi nhận hoặc đã quyết toán | Tra cứu mã lệnh và trạng thái tại hệ thống thanh toán; không gửi lại ngay |
| Một khoản lãi xuất hiện hai lần | Retry tạo thanh toán trùng hoặc hai lần chạy batch | Kiểm tra khóa chống trùng, mã kỳ lãi và bút toán đã ghi sổ |

### Sai cơ sở ngày

Với ví dụ gốc 500 triệu đồng, lãi suất 4,8%/năm và 90 ngày:

- Theo cơ sở 365 ngày: khoảng 5.917.808 VND.
- Theo cơ sở 360 ngày: 6.000.000 VND.
- Chênh lệch: khoảng 82.192 VND.

Sai lệch này không thể được sửa bằng cách điều chỉnh thủ công số lãi nếu chưa xác định hợp đồng quy định cơ sở nào. Phải sửa dữ liệu hoặc quy tắc tính đúng, tính lại các khoản bị ảnh hưởng và tạo bút toán điều chỉnh có kiểm soát.

### Sai số ngày

Với gốc 500 triệu đồng và lãi suất 4,8%/năm theo cơ sở 365 ngày, một ngày lãi tương đương khoảng 65.753 VND trước làm tròn. Nếu một hệ thống tính 90 ngày và hệ thống khác tính 91 ngày, chênh lệch có thể gần một ngày lãi. Cần kiểm tra ngày giá trị, ngày kết thúc và quy tắc ngày đầu/cuối trước khi kết luận lỗi tính lãi.

### Sai lệch làm tròn

Nếu bảng tính làm tròn từng ngày còn hệ thống ngân hàng giữ nhiều chữ số thập phân và làm tròn khi trả lãi, tổng có thể khác vài đồng hoặc nhiều hơn tùy số ngày và số khoản. Bảng đối chiếu phải lưu giá trị trước làm tròn và giá trị sau làm tròn, cùng quy tắc áp dụng. Không dùng một ngưỡng sai lệch tùy ý để tự động bỏ qua chênh lệch.

## 8. Ngoại lệ ảnh hưởng đến bảng tính và bút toán

### Tất toán trước hạn

Nếu khách hàng rút trước hạn, lãi phải được tính lại theo điều khoản rút trước hạn. Bảng tính ban đầu có thể đã dự trả theo lãi suất kỳ hạn; ngân hàng phải xác định phần dự trả cần điều chỉnh, lãi thực được hưởng và khoản đã trả trước đó. Không dùng lãi suất ban đầu để trả đủ kỳ hạn khi hợp đồng quy định giảm lãi.

### Rút trước hạn một phần

Nếu sản phẩm cho phép rút một phần, phần gốc rút và phần gốc còn lại có thể có cách tính lãi khác nhau. Cần tách mã/phần theo quy tắc sản phẩm, ngày hiệu lực và mức lãi áp dụng. Không tính lãi toàn bộ kỳ trên gốc ban đầu sau ngày phần gốc đã rút.

### Tái tục gốc và lãi

Khi tái tục gốc và lãi, lãi của kỳ cũ được thanh toán bằng cách nhập vào gốc kỳ mới theo chỉ thị. Bảng tính kỳ mới phải bắt đầu bằng số gốc mới; bút toán phải giảm lãi phải trả kỳ cũ và tăng nghĩa vụ tiền gửi kỳ mới. Không vừa ghi Có tiền gửi thanh toán cho khách hàng vừa cộng cùng khoản lãi vào gốc nếu khách hàng chỉ chọn một phương thức.

### Trả lãi định kỳ

Với sản phẩm trả lãi tháng/quý, bảng tính cần lưu từng kỳ đã trả. Khi đến đáo hạn, số lãi phải trả cuối cùng không được bao gồm lại các kỳ đã thanh toán. Nếu lãi suất thay đổi hoặc khách hàng rút trước hạn, phải tính lại tổng lãi được hưởng và đối chiếu số đã trả.

### Khoản tiền gửi bị cầm cố hoặc phong tỏa

Việc khoản tiền gửi bị cầm cố/phong tỏa không tự động làm mất quyền hưởng lãi. Ngân hàng phải xem hợp đồng và quyết định áp dụng: lãi tiếp tục tích lũy, được ghi nhận nhưng chưa trả, được nhập gốc hay bị xử lý theo nghĩa vụ bảo đảm. Không chuyển lãi cho người khác hoặc tất toán gốc chỉ vì người nhận bảo đảm yêu cầu nếu chưa có quyền xử lý hợp lệ.

### Khoản tiền gửi đã đóng hoặc chủ sở hữu thay đổi

Nếu chủ sở hữu qua đời, khoản tiền gửi được thừa kế, chuyển nhượng hoặc thay đổi chủ thể theo căn cứ hợp lệ, phải xác định người được nhận lãi tại từng thời điểm và hồ sơ quyền. Không chỉ cập nhật tên người nhận trong bảng tính mà bỏ qua quyền sở hữu và bút toán chuyển giao.

### Tiền gửi ngoại tệ

Lãi phải được tính và đối chiếu theo nguyên tệ của khoản tiền gửi. Nếu báo cáo tổng hợp quy đổi sang VND, cần nêu tỷ giá và thời điểm quy đổi; không lấy số lãi USD cộng trực tiếp với số lãi VND. Bút toán ngoại tệ phải cân đối theo quy tắc hạch toán và quy đổi của ngân hàng.

## 9. Phân biệt lệnh trả lãi gửi lại với hai khoản trả hợp lệ

Một khoản lãi có thể được thanh toán qua batch, API hoặc yêu cầu tại quầy. Khi không nhận được phản hồi, hệ thống có thể gửi lại lệnh. Cần phân biệt lần gửi lại cùng lệnh với hai khoản trả lãi độc lập.

| Tình huống | Dấu hiệu nhận diện | Kết quả đúng |
|---|---|---|
| Một lệnh trả lãi gửi lại do timeout | Cùng mã thanh toán/khóa chống trùng, cùng mã khoản tiền gửi, kỳ lãi và số tiền | Trả trạng thái lệnh gốc; chỉ ghi giảm lãi phải trả và ghi có người nhận một lần |
| Cùng khóa nhưng số tiền hoặc tài khoản nhận khác | Nội dung khác với lệnh gốc | Báo xung đột; không ghi đè lệnh đã tiếp nhận |
| Hai kỳ trả lãi độc lập | Mã kỳ lãi và mã thanh toán khác nhau, mỗi kỳ có căn cứ riêng | Có thể thanh toán cả hai nếu cả hai nghĩa vụ hợp lệ và chưa được trả |
| Hai khoản tiền gửi khác nhau | Mã khoản tiền gửi riêng, chủ thể và số tiền riêng | Đối chiếu và thanh toán riêng từng khoản |
| Lệnh trả lãi cũ đã thành công nhưng batch chạy lại | Trùng mã kỳ và mã thanh toán hoặc khóa chống trùng | Bỏ qua lần chạy lại và trả kết quả gốc; không trả lần hai |

Ví dụ, lãi kỳ 1 của khoản tiền gửi TD-EX-001 là 2.038.356 VND. Lệnh thanh toán đã ghi sổ và ghi có tài khoản khách hàng nhưng phản hồi batch bị mất. Batch gửi lại cùng mã lệnh. Ngân hàng phải trả trạng thái thành công của lệnh gốc; số dư tài khoản khách hàng không tăng thêm và lãi phải trả không bị ghi Nợ lần hai.

Nếu cùng khách hàng có khoản tiền gửi TD-EX-002 cũng đến kỳ trả lãi, khoản lãi của TD-EX-002 là nghĩa vụ riêng. Dù số tiền bằng TD-EX-001, ngân hàng vẫn thanh toán riêng khi có mã khoản tiền gửi và mã kỳ riêng. Không gộp hai khoản vì cùng chủ sở hữu; cũng không coi khoản thứ hai là retry chỉ vì số tiền trùng.

Khóa chống trùng cần gắn với mã thanh toán, mã khoản tiền gửi, kỳ lãi, đồng tiền và người nhận. Cùng khóa nhưng nội dung thay đổi phải báo xung đột. Mỗi khoản trả lãi cần lưu trạng thái cuối cùng để lần gửi lại không tạo thêm bút toán hoặc tiêu hao hạn mức.

## 10. Tải cao, độ trễ và đối soát giao dịch chưa rõ kết quả

Vào ngày trả lãi hàng loạt hoặc ngày đáo hạn lớn, ngân hàng có thể xử lý đồng thời nhiều bảng tính và lệnh thanh toán. Nghiệp vụ cần bảo đảm lãi tính đúng, chi phí và nghĩa vụ phải trả được ghi nhận một lần, tiền đến đúng người nhận và tổng số dư lãi phải trả khớp sau batch.

Các yêu cầu nghiệp vụ:

- Mỗi khoản tiền gửi/kỳ lãi có định danh duy nhất; chạy lại cùng batch không tạo thêm nghĩa vụ hoặc thanh toán.
- Bảng tính phải dùng cùng phiên bản gốc, lãi suất, ngày giá trị, quy ước ngày và quy tắc làm tròn đã được chấp nhận.
- Việc xác định lãi, ghi nhận chi phí, tăng lãi phải trả và thanh toán phải liên kết theo mã khoản tiền gửi/kỳ.
- Hai kỳ lãi hoặc hai khoản tiền gửi độc lập được xử lý riêng, dù cùng khách hàng và số tiền.
- Số dư lãi phải trả không được âm do thanh toán trùng hoặc nhập gốc trùng.
- Số dư gốc tiền gửi không thay đổi khi chỉ dự trả lãi; chỉ thay đổi khi lãi được nhập gốc theo chỉ thị hoặc sản phẩm.
- Các khoản trả thất bại, trả lại hoặc chưa rõ kết quả phải nằm trong danh sách tra soát, không tự động phát lệnh mới.

### Độ trễ và SLA

SLA nên tách thời gian:

1. Tính lãi và tạo bảng kết quả theo khoản tiền gửi.
2. Kiểm tra/duyệt tổng bảng tính.
3. Ghi nhận bút toán dự trả.
4. Lập và phê duyệt lệnh trả lãi.
5. Gửi lệnh và nhận xác nhận thanh toán.
6. Cập nhật số dư tài khoản nhận và trạng thái khoản tiền gửi.
7. Đối soát sổ chi tiết, sổ cái và hệ thống thanh toán.

Ngân hàng có thể quy định p95/p99, thông lượng theo batch, tỷ lệ lỗi và thời gian hoàn tất theo từng mốc. Giá trị cụ thể phải theo SLA sản phẩm và năng lực vận hành. Không đánh giá đạt chỉ vì batch hoàn thành nhanh nếu bảng tính sai, lãi phải trả âm, có khoản trả trùng hoặc thiếu giao dịch chưa rõ kết quả.

### Xử lý timeout hoặc trạng thái chưa rõ

Khi lệnh trả lãi không nhận được phản hồi, trạng thái có thể là chưa tiếp nhận, đang chờ duyệt, đã gửi, đã ghi nhận tại ngân hàng, đã quyết toán, thất bại hoặc trả lại. Timeout không chứng minh lệnh chưa thanh toán.

Quy trình xử lý:

1. Giữ nguyên mã thanh toán và khóa chống trùng của lệnh ban đầu.
2. Tra cứu trạng thái tại hệ thống trả lãi, sổ chi tiết, sổ cái và hệ thống thanh toán.
3. Nếu đã thành công, trả kết quả gốc; không gửi lại lệnh mới.
4. Nếu đang xử lý, giữ trạng thái chờ và tiếp tục tra soát.
5. Nếu thất bại trước khi ghi nhận thanh toán, giữ nguyên nghĩa vụ lãi phải trả và lập lại lệnh theo quy trình sau khi xác nhận lệnh cũ kết thúc.
6. Nếu đã ghi Nợ lãi phải trả nhưng chưa có xác nhận ghi Có cho khách hàng, đối chiếu tài khoản trung gian và trạng thái quyết toán; không ghi Nợ lãi phải trả lần hai.
7. Nếu thanh toán bị trả lại, ghi nhận khoản tiền quay về đúng tài khoản đối ứng, khôi phục nghĩa vụ phải trả theo quy tắc và tạo lệnh mới chỉ sau khi xác minh thông tin nhận.
8. Nếu phát hiện bút toán sai, tạo bút toán điều chỉnh/đảo có tham chiếu giao dịch gốc, lý do và phê duyệt; không xóa lịch sử.

### Đối soát cuối ngày

Đối chiếu ít nhất bốn lớp:

| Lớp đối chiếu | Chỉ tiêu |
|---|---|
| Bảng tính lãi | Tổng lãi theo khoản tiền gửi, kỳ, đồng tiền và trạng thái |
| Sổ chi tiết khoản tiền gửi/lãi phải trả | Gốc, lãi dự trả, lãi đã trả, lãi nhập gốc và số còn phải trả |
| Sổ cái | Chi phí lãi, lãi phải trả, tiền gửi khách hàng, tiền mặt và tài khoản trung gian |
| Thanh toán | Mã lệnh, người nhận, số tiền, trạng thái gửi/nhận/quyết toán/trả lại |

Các sai khác phải có mã khoản tiền gửi, mã kỳ lãi, mã thanh toán, số tiền, đồng tiền, chủ sở hữu xử lý và hạn xử lý. Không sửa trực tiếp tổng lãi hoặc số dư sổ cái để làm báo cáo khớp. Mọi điều chỉnh cần liên kết với dòng bảng tính và bút toán gốc.

## 11. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây kiểm tra tính đúng của bảng tính, bút toán dự trả, thanh toán và đối soát. Lãi suất, cơ sở ngày, quy tắc làm tròn, thuế/phí và SLA phải lấy từ điều khoản sản phẩm được phê duyệt; số liệu minh họa không phải mức áp dụng chung.

| Mã | Dữ kiện và thao tác | Kết quả cần đạt |
|---|---|---|
| INT-01 | Khoản tiền gửi gốc 500 triệu VND, lãi suất 4,8%/năm, 90 ngày, cơ sở 365 | Lãi trước làm tròn khoảng 5.917.808,219 VND; số hạch toán theo quy tắc làm tròn đã cấu hình |
| INT-02 | Chia kỳ 90 ngày thành 31, 28 và 31 ngày | Tổng số ngày bằng 90; tổng lãi các đoạn khớp lãi toàn kỳ theo cùng quy tắc làm tròn |
| INT-03 | Điều khoản quy định cơ sở ngày 360 thay vì 365 | Bảng tính dùng 360 và cho kết quả tương ứng; không mặc định 365 |
| INT-04 | Gốc thay đổi giữa kỳ | Chia khoảng theo ngày hiệu lực của gốc mới; không dùng gốc cuối kỳ cho toàn bộ số ngày |
| INT-05 | Lãi suất thay đổi trong kỳ | Áp dụng từng mức lãi theo ngày hiệu lực; tổng lãi là tổng các đoạn |
| INT-06 | Ngày đầu/cuối và ngày nghỉ có quy tắc riêng | Số ngày tính lãi theo đúng điều khoản; lưu ngày giá trị và ngày hạch toán riêng |
| INT-07 | Bảng tính dùng phiên bản lãi suất khác hồ sơ khoản tiền gửi | Phát hiện sai khác và không duyệt thanh toán trước khi dùng đúng phiên bản |
| INT-08 | Dự trả lãi một kỳ 2.038.356 VND | Ghi Nợ chi phí lãi/Có lãi phải trả cùng số tiền; số dư gốc tiền gửi không đổi |
| INT-09 | Lãi đã dự trả đủ 5.917.808 VND, sau đó thanh toán vào tài khoản thanh toán | Ghi Nợ lãi phải trả/Có tiền gửi thanh toán; không ghi chi phí lãi lần hai |
| INT-10 | Trả đồng thời gốc 500 triệu và lãi 5.917.808 VND vào tài khoản thanh toán | Ghi Nợ tiền gửi có kỳ hạn và lãi phải trả; ghi Có tài khoản nhận tổng 505.917.808 VND |
| INT-11 | Lãi được trả bằng tiền mặt | Giảm lãi phải trả và giảm tiền mặt đúng số tiền, có chứng từ bàn giao |
| INT-12 | Lãi được nhập gốc khi tái tục | Giảm lãi phải trả và tăng tiền gửi kỳ mới theo chỉ thị; không đồng thời trả cùng khoản vào tài khoản thanh toán |
| INT-13 | Không có dự trả trước đó và sản phẩm ghi nhận lãi tại thời điểm trả | Ghi nhận chi phí lãi một lần; không tạo thêm khoản dự trả trùng |
| INT-14 | Bảng tính có lãi 5.917.808 VND nhưng chỉ trả 4.000.000 VND | Lãi phải trả còn 1.917.808 VND nếu không có điều chỉnh khác |
| INT-15 | Lãi gộp có khoản khấu trừ hợp lệ | Tách lãi gộp, khấu trừ, số ròng và tài khoản đối ứng; có căn cứ |
| INT-16 | Khách hàng rút trước hạn | Tính lại lãi theo điều khoản rút trước hạn và điều chỉnh dự trả; không dùng lãi suất ban đầu nếu không còn áp dụng |
| INT-17 | Khách hàng đã nhận lãi định kỳ trước đó | Trừ phần đã trả khỏi nghĩa vụ còn lại; không trả trùng ở kỳ đáo hạn |
| INT-18 | Bảng tính và sổ có chênh lệch do làm tròn | Hiển thị giá trị trước/sau làm tròn và quy tắc; xử lý chênh lệch theo chính sách |
| INT-19 | Một lệnh trả lãi thành công bị gửi lại cùng mã | Trả trạng thái gốc; chỉ ghi giảm lãi phải trả và ghi có người nhận một lần |
| INT-20 | Cùng khóa thanh toán nhưng đổi số tiền hoặc tài khoản nhận | Báo xung đột; không ghi đè lệnh gốc |
| INT-21 | Hai kỳ lãi độc lập cùng trả cho một khách hàng | Đối chiếu theo từng kỳ và mã riêng; có thể thanh toán cả hai nếu đều hợp lệ |
| INT-22 | Hai khoản tiền gửi khác nhau có cùng số tiền lãi | Thanh toán và hạch toán riêng theo mã khoản tiền gửi; không gộp chỉ vì số tiền trùng |
| INT-23 | Lệnh thanh toán timeout sau khi đã ghi Nợ lãi phải trả | Tra cứu trạng thái và tài khoản trung gian; không ghi Nợ lãi phải trả lần hai |
| INT-24 | Lệnh trả lãi bị trả lại | Khôi phục/duy trì nghĩa vụ lãi phải trả theo bút toán; chỉ lập lệnh mới sau khi xác minh tài khoản nhận |
| INT-25 | Đối chiếu số dư lãi phải trả đầu kỳ, dự trả, thanh toán và nhập gốc | Số dư cuối kỳ khớp phương trình đối chiếu theo từng khoản và đồng tiền |
| INT-26 | Đối chiếu chi phí lãi với bảng tính | Chi phí lãi khớp số lãi ghi nhận sau các điều chỉnh hợp lệ; không ghi chi phí hai lần |
| INT-27 | Tải cao với batch trả lãi nhiều khoản | p95/p99 và thông lượng đạt SLA; không mất, ghi trùng hoặc trả sai người nhận |
| INT-28 | Một khoản lãi chưa rõ kết quả thanh toán cuối ngày | Có mã thanh toán, mã khoản tiền gửi, số tiền, đồng tiền, trạng thái, chủ sở hữu và hạn xử lý |
| INT-29 | Tổng sổ chi tiết lãi phải trả khác sổ cái | Xác định được chênh lệch đến khoản/bút toán cụ thể; không sửa tổng trực tiếp để làm khớp |

### Những lỗi nghiệp vụ cần tránh

- Đồng nhất lãi tính được, lãi dự trả, lãi phải trả và lãi đã thanh toán.
- Dùng sai gốc, lãi suất, cơ sở ngày hoặc ngày giá trị.
- Làm tròn ở các cấp khác nhau mà không lưu quy tắc và giá trị trước làm tròn.
- Ghi chi phí lãi lần hai khi thanh toán khoản đã dự trả.
- Coi bút toán dự trả là tiền khách hàng đã nhận.
- Không trừ lãi định kỳ đã trả khi tính số tiền cuối kỳ.
- Nhập lãi vào gốc đồng thời với việc ghi có cùng khoản lãi vào tài khoản thanh toán.
- Trả lãi theo tên khách hàng mà không xác minh mã khoản tiền gửi và quyền nhận.
- Gửi lại lệnh trả lãi khi timeout mà chưa tra cứu kết quả gốc.
- Gộp hai khoản trả hợp lệ vì cùng số tiền hoặc cùng khách hàng.
- Coi lệnh đã gửi là lệnh đã quyết toán.
- Xóa bút toán gốc hoặc sửa trực tiếp số dư để làm khớp bảng tính và sổ cái.
- Đánh giá batch chỉ bằng tốc độ mà không đối chiếu lãi phải trả, chi phí lãi và số tiền thực nhận.

Một bảng tính lãi chỉ được coi là đã đối chiếu khi số lãi tính theo đúng điều khoản, số chi phí và lãi phải trả khớp bút toán dự trả, số lãi đã thanh toán có bằng chứng đến đúng người nhận, và số dư lãi phải trả cuối kỳ giải thích được bằng các khoản còn chưa trả. Mã khoản tiền gửi, kỳ lãi, mã bút toán và mã thanh toán phải nối được với nhau để phát hiện trả trùng, bỏ sót và giao dịch chưa rõ kết quả.
