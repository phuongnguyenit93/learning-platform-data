# Tính số tiền tất toán tại ngày khách hàng thực trả

Số tiền tất toán khoản vay phải được tính theo ngày ngân hàng thực nhận được tiền và có thể hạch toán thu nợ theo điều khoản hợp đồng. Báo giá tất toán được lập trước đó chỉ phản ánh dư nợ và lãi tích lũy tại ngày báo giá; nếu khách hàng trả vào ngày khác, ngân hàng phải cập nhật lãi đến ngày giá trị thực tế, các khoản phí còn phải thu và mọi nghĩa vụ đến hạn.

Trong bài thực hành này, khách hàng vay 600 triệu đồng, trả gốc đều mỗi tháng. Khách hàng đã thanh toán đủ ba kỳ đầu, sau đó yêu cầu báo giá tất toán ngày 20/06/2026 nhưng thực tế tiền chỉ được ngân hàng nhận và áp dụng vào khoản vay ngày 22/06/2026. Người học phải xác định dư nợ gốc, lãi đã tích lũy, phí trả trước hạn, phí dịch vụ còn thiếu và tổng số tiền cần thu tại ngày thực trả.

Các con số, lãi suất và biểu phí là giả định học tập. Khi áp dụng vào khoản vay thực tế, phải dùng hợp đồng tín dụng, lịch trả nợ, phương pháp tính lãi, ngày giá trị, biểu phí và chính sách thu nợ được phê duyệt.

## 1. Mục tiêu nghiệp vụ

Sau khi hoàn thành bài, cần xác định được:
- Dư nợ gốc còn lại tại ngày tất toán.
- Lãi đã phát sinh từ kỳ trả lãi gần nhất đến ngày thực trả.
- Phí trả nợ trước hạn theo dư nợ gốc còn lại.
- Phí dịch vụ đã đến hạn nhưng chưa thu.
- Số tiền tất toán theo báo giá và số tiền tất toán tại ngày thực trả.
- Chênh lệch do khách hàng thanh toán muộn hơn ngày báo giá.
- Cách phân bổ khoản tiền khách hàng trả vào gốc, lãi và phí.
- Bút toán thu nợ và điều kiện chuyển khoản vay sang trạng thái tất toán.

## 2. Hồ sơ khoản vay và giả định

Khách hàng An vay tại ngân hàng A theo hợp đồng LN-2026-031.

| Thuộc tính | Dữ liệu |
|---|---:|
| Số tiền giải ngân ban đầu | 600.000.000 đồng |
| Ngày giải ngân | 01/03/2026 |
| Thời hạn vay | 12 tháng |
| Phương thức trả gốc | Gốc đều, 50.000.000 đồng mỗi tháng |
| Ngày trả nợ định kỳ | Ngày 01 hằng tháng |
| Lãi suất trong hạn | 12%/năm, cố định trong ví dụ |
| Cơ sở tính lãi | Actual/365 |
| Quy tắc đếm ngày | Không tính ngày đầu kỳ, tính ngày cuối kỳ |
| Phí trả nợ trước hạn | 1% dư nợ gốc tại ngày tất toán toàn bộ |
| Phí dịch vụ khoản vay còn phải thu | 100.000 đồng, đã lập hóa đơn/ghi nhận phải thu |
| Phí và thuế khác | Không có trong ví dụ |
| Tình trạng quá hạn | Không có gốc hoặc lãi quá hạn |
| Lãi trên lãi | Không tính lãi kép; lãi kỳ trước đã thanh toán đầy đủ |

Giả định bổ sung:
- Các kỳ trả nợ ngày 01/04, 01/05 và 01/06/2026 đã được thanh toán đủ, đúng hạn.
- Mỗi kỳ khách hàng trả 50 triệu đồng gốc và toàn bộ lãi phát sinh đến ngày trả.
- Lãi được tính trên dư nợ gốc thực tế của từng khoảng thời gian.
- Ngân hàng làm tròn tiền lãi đến đồng tại thời điểm thu.
- Phí trả nợ trước hạn 1% được tính trên dư nợ gốc còn lại tại ngày tất toán thực tế.
- Phí dịch vụ 100.000 đồng đã được ghi nhận vào tài khoản phải thu phí, chưa thu từ khách hàng.
- Khách hàng yêu cầu báo giá ngày 20/06/2026 nhưng ngân hàng chỉ nhận đủ tiền có hiệu lực và áp dụng thu nợ ngày 22/06/2026.
- Không có khoản phạt quá hạn, bảo hiểm, phí pháp lý hoặc khoản phải thu khác.

## 3. Lịch trả nợ và dư nợ gốc

Gốc trả đều 50 triệu đồng mỗi kỳ. Sau mỗi kỳ, dư nợ gốc giảm 50 triệu đồng.

| Mốc | Dư nợ đầu kỳ | Gốc phải trả | Dư nợ sau trả gốc |
|---|---:|---:|---:|
| Giải ngân 01/03/2026 | 0 | Giải ngân 600.000.000 | 600.000.000 |
| Trả kỳ 01/04/2026 | 600.000.000 | 50.000.000 | 550.000.000 |
| Trả kỳ 01/05/2026 | 550.000.000 | 50.000.000 | 500.000.000 |
| Trả kỳ 01/06/2026 | 500.000.000 | 50.000.000 | 450.000.000 |
| Tất toán dự kiến 22/06/2026 | 450.000.000 | 450.000.000 | 0 |

Sau kỳ trả nợ ngày 01/06/2026:
- Tổng gốc đã trả: 150.000.000 đồng.
- Dư nợ gốc còn lại: 450.000.000 đồng.
- Kỳ lãi gần nhất đã được thanh toán đến hết ngày 01/06 theo giả định.
- Lãi mới phát sinh từ ngày 02/06 đến ngày thực trả 22/06, tương ứng 21 ngày theo quy tắc đếm ngày đã nêu.

Không lấy số tiền giải ngân ban đầu 600 triệu làm căn cứ tính lãi tất toán. Lãi sau ngày 01/06 chỉ tính trên dư nợ gốc còn lại 450 triệu.

## 4. Kiểm tra lãi đã thu ở các kỳ trước

Để kiểm tra dư nợ và tránh tính lặp lãi, có thể dựng lại ba kỳ đã thanh toán:

Công thức:

**Lãi kỳ = Dư nợ gốc trong kỳ × Lãi suất năm × Số ngày thực tế / 365.**

| Kỳ | Dư nợ tính lãi | Số ngày | Phép tính | Lãi thu |
|---|---:|---:|---|---:|
| 01/03–01/04 | 600.000.000 | 31 | 600.000.000 × 12% × 31/365 | 6.115.068 |
| 01/04–01/05 | 550.000.000 | 30 | 550.000.000 × 12% × 30/365 | 5.424.658 |
| 01/05–01/06 | 500.000.000 | 31 | 500.000.000 × 12% × 31/365 | 5.095.890 |
| **Tổng lãi đã thu** | | **92** | | **16.635.616** |

Các khoản lãi này đã được khách hàng thanh toán tại kỳ tương ứng nên không được cộng lại vào số tiền tất toán ngày 22/06. Khi tính tất toán, chỉ tính phần lãi phát sinh sau ngày trả lãi gần nhất.

## 5. Xác định ngày khách hàng thực trả

Cần phân biệt ba mốc:
- Ngày khách hàng yêu cầu tất toán hoặc đề nghị báo giá.
- Ngày ngân hàng lập báo giá.
- Ngày ngân hàng thực nhận được tiền có hiệu lực và có thể áp dụng vào khoản vay.

Trong tình huống:
- Ngày lập báo giá: 20/06/2026.
- Ngày khách hàng thực trả theo giá trị tiền vào ngân hàng: 22/06/2026.
- Ngày giá trị áp dụng thu nợ: 22/06/2026.

Không dùng ngày khách hàng tạo lệnh chuyển tiền làm ngày tất toán nếu tiền chưa vào và chưa đủ điều kiện áp dụng vào khoản vay. Nếu khách hàng khởi tạo chuyển khoản ngày 22/06 nhưng ngân hàng chỉ nhận tiền có hiệu lực ngày 23/06, phải tính lãi đến ngày 23/06 theo hợp đồng và lịch thanh toán.

Trong bài này, giả định tiền đã vào tài khoản thanh toán của ngân hàng A và được ghi nhận có hiệu lực ngày 22/06/2026.

## 6. Tính lãi tích lũy đến ngày thực trả 22/06/2026

Ngày trả lãi gần nhất là 01/06/2026. Theo quy tắc không tính ngày đầu kỳ và tính ngày cuối kỳ:
- Bắt đầu tính từ 02/06.
- Kết thúc ngày 22/06.
- Tổng số ngày tính lãi: 21 ngày.
- Dư nợ gốc tính lãi: 450.000.000 đồng.
- Lãi suất năm: 12%.
- Cơ sở: Actual/365.

Phép tính:

450.000.000 × 12% × 21 / 365 = 3.106.849,315 đồng.

Làm tròn đến đồng:

**Lãi tích lũy đến ngày thực trả = 3.106.849 đồng.**

Đây là phần lãi chưa được thu ở kỳ trước. Không cộng lại 16.635.616 đồng lãi đã thu từ tháng 03 đến ngày 01/06.

## 7. Tính phí trả nợ trước hạn

Theo giả định hợp đồng, khách hàng tất toán toàn bộ trước ngày đáo hạn và chịu phí 1% trên dư nợ gốc còn lại tại ngày tất toán.

Dư nợ gốc ngày 22/06/2026 là 450.000.000 đồng.

Phí trả nợ trước hạn:

450.000.000 × 1% = **4.500.000 đồng**.

Phí được tính trên dư nợ gốc, không tính trên tổng số tiền tất toán gồm lãi và các khoản phí khác. Không lấy 1% của 600 triệu ban đầu vì khách hàng đã trả 150 triệu gốc.

Nếu hợp đồng quy định phí theo thời gian còn lại, theo số kỳ trả trước hoặc theo mức tối thiểu/tối đa, phải dùng đúng công thức hợp đồng. Ví dụ này chỉ áp dụng mức 1% trên dư nợ gốc tại ngày tất toán.

## 8. Phí dịch vụ còn phải thu

Hồ sơ khoản vay có phí dịch vụ 100.000 đồng đã đến hạn, đã được ghi nhận là khoản phải thu nhưng chưa thu tiền.

Khoản này được cộng vào số tiền cần thu tại tất toán:

**Phí dịch vụ còn phải thu = 100.000 đồng.**

Không ghi nhận phí này lần thứ hai vào thu nhập nếu đã hạch toán khi lập khoản phải thu. Khi khách hàng trả, ngân hàng chỉ tất toán khoản phải thu phí.

Nếu khoản phí chưa được lập hóa đơn/ghi nhận trước đó, phải ghi nhận theo quy trình phí của ngân hàng tại thời điểm thu. Không tự thêm phí ngoài hợp đồng hoặc ngoài biểu phí đã công bố.

## 9. Bảng tính số tiền tất toán tại ngày thực trả

| Thành phần | Cách xác định | Số tiền |
|---|---|---:|
| Dư nợ gốc còn lại | 600 triệu − 3 kỳ × 50 triệu | 450.000.000 |
| Lãi tích lũy 02/06–22/06 | 450 triệu × 12% × 21/365 | 3.106.849 |
| Phí trả nợ trước hạn | 450 triệu × 1% | 4.500.000 |
| Phí dịch vụ chưa thu | Theo hồ sơ phải thu | 100.000 |
| Lãi/phạt quá hạn | Không có theo giả định | 0 |
| Phí khác | Không có theo giả định | 0 |
| **Tổng tiền tất toán ngày 22/06/2026** | | **457.706.849** |

Khách hàng cần thanh toán 457.706.849 đồng để tất toán toàn bộ khoản vay tại ngày 22/06/2026 theo các giả định của bài.

## 10. So sánh báo giá ngày 20/06 với số tiền thực trả ngày 22/06

Nếu ngân hàng lập báo giá vào ngày 20/06, số ngày lãi từ 01/06 đến 20/06 là 19 ngày:
- Dư nợ gốc: 450 triệu.
- Lãi: 450.000.000 × 12% × 19/365 = 2.810.959 đồng.
- Phí trả trước hạn: 4.500.000 đồng.
- Phí dịch vụ còn phải thu: 100.000 đồng.

Tổng báo giá ngày 20/06:

450.000.000 + 2.810.959 + 4.500.000 + 100.000 = **457.410.959 đồng**.

Khách hàng thực trả ngày 22/06:

450.000.000 + 3.106.849 + 4.500.000 + 100.000 = **457.706.849 đồng**.

| Chỉ tiêu | Báo giá 20/06 | Thực trả 22/06 |
|---|---:|---:|
| Dư nợ gốc | 450.000.000 | 450.000.000 |
| Lãi tích lũy | 2.810.959 | 3.106.849 |
| Phí trả trước hạn | 4.500.000 | 4.500.000 |
| Phí dịch vụ còn phải thu | 100.000 | 100.000 |
| **Tổng tất toán** | **457.410.959** | **457.706.849** |

Chênh lệch:

457.706.849 − 457.410.959 = **295.890 đồng**.

Chênh lệch phát sinh do thêm 2 ngày lãi trên dư nợ 450 triệu. Phí trả trước hạn và phí dịch vụ không đổi trong ví dụ.

Báo giá phải nêu ngày hiệu lực hoặc thời hạn giá trị. Không được thu đúng số tiền của báo giá ngày 20/06 rồi tự đánh dấu khoản vay tất toán ngày 22/06 nếu hợp đồng quy định lãi tiếp tục chạy đến ngày nhận tiền.

## 11. Bảng theo dõi dư nợ và lãi tại ngày thực trả

| Thành phần | Trước thu nợ ngày 22/06 | Sau tất toán thành công |
|---|---:|---:|
| Dư nợ gốc | 450.000.000 | 0 |
| Lãi tích lũy chưa thu | 3.106.849 | 0 |
| Phí trả trước hạn phải thu | 4.500.000 | 0 |
| Phí dịch vụ phải thu | 100.000 | 0 |
| Tổng nghĩa vụ tất toán | 457.706.849 | 0 |
| Trạng thái khoản vay | Đang hoạt động | Đã tất toán/đóng sau đối soát |

Chỉ chuyển khoản vay sang trạng thái đã tất toán khi:
- Đã nhận đủ 457.706.849 đồng có hiệu lực.
- Các khoản tiền đã được phân bổ đúng vào gốc, lãi và phí.
- Dư nợ gốc bằng 0.
- Lãi phải thu và phí phải thu liên quan bằng 0.
- Không còn khoản quá hạn hoặc nghĩa vụ khác chưa được xử lý.
- Các điều kiện giải chấp tài sản bảo đảm (nếu có) đã được kích hoạt theo quy trình.

Nếu khách hàng trả thiếu, khoản vay chưa được tất toán toàn bộ. Ngân hàng phải phân bổ tiền theo thứ tự thu nợ trong hợp đồng và cập nhật số dư còn lại.

## 12. Bút toán giải ngân và các kỳ trả nợ trước

Các bút toán dưới đây minh họa theo mô hình ngân hàng giải ngân vào tài khoản thanh toán của An. Tên tài khoản GL thực tế theo sơ đồ tài khoản của ngân hàng.

### 12.1. Giải ngân ngày 01/03/2026

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng – LN-2026-031 | 600.000.000 | |
| Tiền gửi khách hàng An | | 600.000.000 |
| **Tổng** | **600.000.000** | **600.000.000** |

### 12.2. Thu kỳ 01/04/2026

Khách hàng trả 50 triệu gốc và 6.115.068 đồng lãi:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng An | 56.115.068 | |
| Cho vay khách hàng – gốc | | 50.000.000 |
| Lãi phải thu khoản vay | | 6.115.068 |
| **Tổng** | **56.115.068** | **56.115.068** |

### 12.3. Thu kỳ 01/05/2026

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng An | 55.424.658 | |
| Cho vay khách hàng – gốc | | 50.000.000 |
| Lãi phải thu khoản vay | | 5.424.658 |
| **Tổng** | **55.424.658** | **55.424.658** |

### 12.4. Thu kỳ 01/06/2026

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng An | 55.095.890 | |
| Cho vay khách hàng – gốc | | 50.000.000 |
| Lãi phải thu khoản vay | | 5.095.890 |
| **Tổng** | **55.095.890** | **55.095.890** |

Trong thực tế, lãi phải thu có thể được ghi nhận hàng ngày bằng bút toán Nợ lãi phải thu/Có thu nhập lãi. Khi thu kỳ, bút toán thu tiền sẽ ghi Có lãi phải thu. Bảng trên trình bày bút toán thu nợ rút gọn để thể hiện phân bổ tiền.

## 13. Bút toán tất toán ngày 22/06/2026

Giả định tiền tất toán được trích từ tài khoản thanh toán của An tại ngân hàng A. Lãi 3.106.849 đồng đã được tích lũy vào lãi phải thu đến ngày 22/06; phí dịch vụ 100.000 đồng đã được ghi nhận là phải thu; phí trả trước hạn 4.500.000 đồng được ghi nhận khi thu.

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi khách hàng An | 457.706.849 | |
| Cho vay khách hàng – gốc LN-2026-031 | | 450.000.000 |
| Lãi phải thu khoản vay | | 3.106.849 |
| Thu nhập phí trả nợ trước hạn | | 4.500.000 |
| Phải thu phí dịch vụ khoản vay | | 100.000 |
| **Tổng** | **457.706.849** | **457.706.849** |

Sau bút toán:
- Dư nợ gốc về 0.
- Lãi phải thu của kỳ cuối về 0.
- Phải thu phí dịch vụ về 0.
- Phí trả trước hạn được ghi nhận theo biểu phí/hợp đồng.
- Tài khoản thanh toán của An giảm 457.706.849 đồng.
- Khoản vay có thể chuyển sang trạng thái tất toán sau khi các kiểm soát và đối soát hoàn tất.

Nếu lãi chưa được tích lũy vào tài khoản lãi phải thu trước đó, bút toán phải ghi nhận lãi theo quy trình kế toán tương ứng; không ghi Có lãi phải thu nếu tài khoản này chưa có số dư.

## 14. Nếu tiền thực nhận vào ngày khác ngày khách hàng khởi tạo

Ví dụ khách hàng lập lệnh chuyển tiền tất toán lúc 16:50 ngày 22/06 nhưng lệnh chỉ được quyết toán và tiền có giá trị vào ngày 23/06. Khi đó phải xác định:
- Điều khoản hợp đồng quy định ngày trả nợ là ngày ngân hàng nhận lệnh hay ngày tiền có hiệu lực?
- Kênh thanh toán có cut-off không?
- Lệnh chuyển có thể bị từ chối/trả lại không?
- Tiền đã được ngân hàng nhận không thể hủy ngang chưa?
- Ngày giá trị nào được áp dụng cho thu nợ?
- Lãi ngày 23/06 có tiếp tục phát sinh không?

Nếu ngày giá trị thực tế là 23/06, số ngày lãi từ 01/06 đến 23/06 là 22 ngày:

450.000.000 × 12% × 22/365 = 3.254.795 đồng.

Tổng tiền tất toán ngày 23/06 khi đó:

450.000.000 + 3.254.795 + 4.500.000 + 100.000 = **457.854.795 đồng**.

Phần tăng thêm so với ngày 22/06 là 147.946 đồng (theo số tiền đã làm tròn ở từng ngày). Ngân hàng phải dùng quy tắc làm tròn và ngày giá trị nhất quán theo hợp đồng, không tự lấy ngày tạo lệnh để dừng lãi.

## 15. Nếu khách hàng trả thiếu số tiền tất toán

Giả sử số tiền thực nhận chỉ là 457.000.000 đồng trong khi nghĩa vụ tại ngày 22/06 là 457.706.849 đồng. Thiếu 706.849 đồng.

Ngân hàng không được tự động đánh dấu khoản vay đã tất toán toàn bộ. Cần:
- Xác định khoản tiền nhận được và ngày giá trị.
- Phân bổ vào lãi, phí và gốc theo thứ tự hợp đồng.
- Tính số dư gốc còn lại sau phân bổ.
- Tiếp tục tính lãi trên dư nợ còn lại theo hợp đồng.
- Thông báo số tiền còn thiếu và ngày cần thanh toán.
- Chỉ đóng khoản vay khi toàn bộ nghĩa vụ đã được thanh toán hoặc được miễn/điều chỉnh hợp lệ.

Nếu hợp đồng cho phép tất toán một phần, khoản thanh toán được xử lý như trả nợ trước hạn một phần; phí trả trước hạn và lịch trả nợ mới phải tính theo điều khoản riêng. Không áp dụng phí tất toán toàn bộ cho một khoản trả một phần nếu hợp đồng không quy định.

## 16. Nếu có khoản quá hạn hoặc lãi phạt

Tình huống chính không có khoản quá hạn. Nếu hồ sơ thực tế có gốc quá hạn, lãi quá hạn hoặc lãi chậm trả, phải tách riêng:
- Gốc trong hạn còn lại.
- Gốc quá hạn.
- Lãi trong hạn chưa thu.
- Lãi quá hạn trên gốc quá hạn.
- Lãi chậm trả trên khoản lãi chưa thanh toán (nếu hợp đồng và quy định cho phép).
- Phí/phạt hợp lệ khác.

Không cộng lãi trong hạn và lãi quá hạn trên cùng một phần gốc cho cùng một khoảng thời gian nếu quy tắc sản phẩm không cho phép. Không tính lãi phạt trên một khoản phí chỉ vì khoản phí chưa thu, trừ khi có căn cứ hợp đồng/quy định rõ.

Bảng tất toán phải nêu rõ số tiền, thời gian, lãi suất và căn cứ cho từng khoản quá hạn. Không gộp thành một dòng “phạt” không thể kiểm tra.

## 17. Xử lý phí trả trước hạn và miễn/giảm phí

Phí trả trước hạn là khoản riêng, không phải tiền gốc hoặc tiền lãi. Cần xác minh:
- Khách hàng tất toán toàn bộ hay trả một phần.
- Ngày tất toán có nằm trong thời gian chịu phí không.
- Mức phí và cơ sở tính theo hợp đồng.
- Có mức tối thiểu/tối đa không.
- Có chương trình miễn/giảm phí đã được phê duyệt không.
- Ai có quyền phê duyệt miễn/giảm.
- Phí đã được thu trước đó chưa.

Nếu được miễn phí 1% theo quyết định hợp lệ, tổng tất toán ngày 22/06 giảm 4.500.000 đồng còn 453.206.849 đồng. Phải lưu quyết định miễn phí và người có thẩm quyền; không tự xóa phí trong bảng tính mà không có dấu vết.

Nếu phí đã thu trước nhưng sau đó được duyệt hoàn, phải tạo bút toán hoàn phí riêng và tham chiếu khoản thu ban đầu.

## 18. Đối chiếu số tiền tất toán với tài khoản khách hàng

Trước khi trích tiền, ngân hàng cần kiểm tra:
- Tài khoản nguồn thuộc khách hàng An và được phép dùng để trả nợ.
- Số dư khả dụng đủ 457.706.849 đồng.
- Không có phong tỏa hoặc khoản giữ làm giảm số dư khả dụng.
- Hạn mức giao dịch và quyền phê duyệt đáp ứng.
- Lệnh trích nợ/tất toán đã được khách hàng xác nhận.
- Không có lệnh tất toán trùng hoặc lệnh đang chờ chưa rõ kết quả.
- Ngày giá trị của tiền nhận phù hợp với ngày tính lãi.
- Báo giá chưa hết hiệu lực hoặc đã được tính lại.

Nếu tài khoản có số dư sổ 500 triệu nhưng bị phong tỏa 60 triệu và đang giữ 10 triệu, số dư khả dụng chỉ còn 430 triệu. Không thể trích đủ 457.706.849 đồng chỉ vì số dư sổ lớn hơn số tiền tất toán.

Nếu khách hàng chuyển tiền từ ngân hàng khác, phải đợi tiền có hiệu lực theo quy tắc thu nợ trước khi đóng khoản vay. Không giảm dư nợ chỉ dựa trên ảnh chụp lệnh chuyển hoặc thông báo khách hàng đã gửi.

## 19. Đối soát và hồ sơ tất toán

Hồ sơ cần lưu:
- Hợp đồng tín dụng và phụ lục lãi suất/phí.
- Lịch trả nợ gốc và lãi.
- Lịch sử giải ngân.
- Lịch sử thu gốc, lãi và phí.
- Bảng tính dư nợ tại 01/06/2026.
- Bảng tính lãi từ 02/06 đến ngày thực trả.
- Báo giá tất toán ngày 20/06 và thời hạn hiệu lực.
- Xác nhận ngày giá trị tiền thực nhận.
- Biểu phí trả trước hạn và chứng từ phí dịch vụ còn phải thu.
- Chỉ thị tất toán và xác thực của khách hàng.
- Bút toán thu gốc, lãi, phí.
- Xác nhận số dư khoản vay bằng 0.
- Hồ sơ giải chấp tài sản bảo đảm nếu có.

Đối soát phải kiểm tra:
- Dư nợ gốc trước tất toán: 450 triệu.
- Lãi tích lũy: 3.106.849 đồng.
- Phí trả trước hạn: 4.500.000 đồng.
- Phí dịch vụ phải thu: 100.000 đồng.
- Tổng tiền thu: 457.706.849 đồng.
- Dư nợ gốc, lãi phải thu và phí phải thu sau thu: 0.
- Số tiền trích tài khoản khách hàng khớp tổng tiền phân bổ.
- Không có khoản thu lặp hoặc bút toán chưa đối ứng.

Nếu hệ thống khoản vay báo dư nợ 0 nhưng GL vẫn còn lãi phải thu hoặc phí phải thu, không đóng hồ sơ đối soát cho đến khi xác định và xử lý chênh lệch.

## 20. Tải cao, ngày giá trị và tính đúng của số tiền tất toán

Vào ngày cuối tháng, ngày đáo hạn hoặc khi nhiều khách hàng tất toán cùng lúc, ngân hàng phải bảo đảm:
- Lãi được tính theo đúng dư nợ và số ngày thực tế.
- Báo giá có ngày lập và ngày hết hiệu lực.
- Ngày khách hàng khởi tạo lệnh được tách khỏi ngày tiền có giá trị.
- Phí trả trước hạn chỉ thu một lần cho cùng yêu cầu tất toán.
- Một lệnh tất toán retry không ghi Nợ tài khoản hoặc giảm dư nợ hai lần.
- Hai yêu cầu tất toán độc lập của hai khoản vay được xử lý riêng.
- Dư nợ gốc không về 0 trước khi tiền đủ điều kiện được nhận.
- Khoản tiền trả thiếu được phân bổ theo đúng thứ tự hợp đồng.
- Lãi và phí được làm tròn nhất quán.
- Sổ khoản vay, sổ phụ khách hàng và GL khớp.

Chỉ tiêu vận hành có thể theo dõi:
- Thời gian tính lại payoff quote.
- Độ trễ p95/p99 từ khi nhận tiền đến khi cập nhật dư nợ.
- Số báo giá hết hiệu lực nhưng vẫn được dùng.
- Số giao dịch tất toán bị retry hoặc ghi nhận trùng.
- Số khoản vay có dư nợ bằng 0 nhưng còn lãi/phí phải thu.
- Số chênh lệch giữa hệ thống khoản vay, sổ phụ và GL.
- Số hồ sơ giải chấp đang chờ sau khi đã tất toán.

Ngưỡng SLA phải theo sản phẩm và vận hành của ngân hàng. Không ưu tiên đóng khoản vay nhanh hơn việc xác minh ngày giá trị, số tiền thực nhận và phân bổ đúng nghĩa vụ.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| Tình huống kiểm thử | Điều kiện và thao tác | Kết quả phải đạt |
|---|---|---|
| Giải ngân ban đầu | LN-2026-031 giải ngân 600 triệu ngày 01/03/2026. | Dư nợ gốc tăng 600 triệu; bút toán Nợ khoản vay/Có tiền gửi cân. |
| Kỳ trả 01/04 | Gốc 50 triệu, lãi 31 ngày trên 600 triệu. | Thu gốc 50 triệu và lãi 6.115.068 đồng; dư gốc 550 triệu. |
| Kỳ trả 01/05 | Gốc 50 triệu, lãi 30 ngày trên 550 triệu. | Thu gốc 50 triệu và lãi 5.424.658 đồng; dư gốc 500 triệu. |
| Kỳ trả 01/06 | Gốc 50 triệu, lãi 31 ngày trên 500 triệu. | Thu gốc 50 triệu và lãi 5.095.890 đồng; dư gốc 450 triệu. |
| Lập báo giá 20/06 | Tính lãi 19 ngày trên dư gốc 450 triệu. | Lãi 2.810.959; tổng báo giá 457.410.959 đồng. |
| Thực trả 22/06 | Tiền có hiệu lực ngày 22/06, tính 21 ngày lãi. | Lãi 3.106.849; tổng tất toán 457.706.849 đồng. |
| So sánh báo giá và thực trả | Khách hàng trả muộn hơn báo giá 2 ngày. | Chênh lệch 295.890 đồng do lãi tăng; phí trả trước và phí dịch vụ giữ nguyên. |
| Phí trả trước hạn | Dư gốc 450 triệu, mức phí 1%. | Thu 4.500.000 đồng; không tính trên 600 triệu ban đầu hoặc trên tổng payoff. |
| Phí dịch vụ còn phải thu | Phí 100.000 đồng đã ghi nhận phải thu. | Cộng vào payoff và tất toán phải thu một lần; không ghi nhận thu nhập hai lần. |
| Tiền đến ngày 23/06 | Lệnh khởi tạo 22/06 nhưng tiền có giá trị 23/06. | Tính lãi 22 ngày: 3.254.795 đồng; tổng 457.854.795 đồng theo giả định. |
| Khách hàng trả thiếu | Chỉ nhận 457 triệu, thiếu 706.849 đồng. | Không đóng khoản vay; phân bổ tiền và giữ dư nợ/nghĩa vụ còn lại theo hợp đồng. |
| Có khoản quá hạn | Hồ sơ có gốc/lãi quá hạn. | Tách từng thành phần, lãi suất và kỳ tính; không tính trùng lãi trên cùng khoản gốc. |
| Miễn phí trả trước | Có quyết định miễn phí 1% hợp lệ. | Không thu 4.500.000 đồng; lưu người duyệt và căn cứ miễn. |
| Số dư khả dụng không đủ | Số dư sổ 500 triệu nhưng phong tỏa 60 triệu và hold 10 triệu. | Khả dụng 430 triệu; không tất toán nếu chưa đủ nguồn. |
| Retry yêu cầu tất toán | Cùng mã yêu cầu và nội dung được gửi lại sau timeout. | Tra cứu kết quả gốc; không trừ tiền hoặc giảm dư nợ lần hai. |
| Hai khoản vay độc lập | Khách hàng tất toán hai hợp đồng có mã riêng. | Tính payoff, phí, lãi và bút toán riêng cho từng hợp đồng. |
| Ngày giá trị khác ngày khởi tạo | Tiền được gửi 22/06 nhưng có hiệu lực 23/06. | Dùng ngày giá trị đúng theo hợp đồng để tính lãi; lưu cả hai thời điểm. |
| Thu nợ tất toán | Nhận đủ 457.706.849 đồng ngày 22/06. | Gốc, lãi phải thu, phí trả trước và phí dịch vụ đều về 0; tổng Nợ/Có cân. |
| Đóng khoản vay | Sau thu nợ và đối soát. | Chỉ chuyển trạng thái tất toán khi không còn nghĩa vụ và chênh lệch chưa xử lý. |
| Đối soát cuối ngày | So sánh hệ thống khoản vay, tài khoản khách hàng và GL. | Khớp số tiền thu, dư nợ gốc 0, lãi/phí phải thu 0 và chứng từ đầy đủ. |
| Tải cao | Nhiều yêu cầu báo giá/tất toán đồng thời. | Không dùng báo giá hết hiệu lực, không thu trùng, p95/p99 theo SLA và số dư chính xác. |

Nghiệm thu chỉ đạt khi ngân hàng dùng đúng dư nợ gốc sau các kỳ trả đã hạch toán; tính lãi từ ngày sau kỳ thu gần nhất đến ngày tiền có hiệu lực theo hợp đồng; tách ngày báo giá khỏi ngày thực trả; áp dụng đúng phí trả trước và khoản phí còn phải thu; phân bổ đủ tiền vào gốc, lãi và phí; không đóng khoản vay khi khách hàng trả thiếu hoặc tiền chưa có hiệu lực; retry không tạo giao dịch thu nợ thứ hai; và số dư khoản vay, sổ phụ khách hàng, GL cùng hồ sơ tất toán đối soát được.
