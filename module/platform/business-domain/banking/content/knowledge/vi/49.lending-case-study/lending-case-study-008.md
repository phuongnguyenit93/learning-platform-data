# Đối chiếu nghĩa vụ trước và sau quyết định cơ cấu

Case study mô phỏng một khoản vay doanh nghiệp đã giải ngân, phát sinh nợ gốc quá hạn và lãi/phí chưa thanh toán. Ngân hàng xem xét cơ cấu lại thời hạn trả nợ, điều chỉnh lãi suất cho thời gian tiếp theo và phân bổ các khoản quá hạn vào lịch thu mới. Người học phải đối chiếu nghĩa vụ trước và sau quyết định, xác định khoản nào vẫn là gốc, khoản nào là lãi/phí phải thu riêng, lịch nào có hiệu lực và bút toán nào thực sự phát sinh.

Quyết định cơ cấu không tự tạo ra tiền mới, không tự xóa nợ và không tự động làm khoản vay trở lại trạng thái bình thường. Nếu chỉ thay đổi lịch trả nợ và điều khoản lãi suất theo phụ lục có hiệu lực, dư nợ gốc vẫn được theo dõi đúng một lần; lãi đã phát sinh, phí và lãi phạt vẫn được theo dõi riêng trừ khi có quyết định miễn/giảm hoặc xử lý khác được phê duyệt. Lịch sử quá hạn và phân loại rủi ro phải được lưu theo chính sách áp dụng.

Các số liệu, khách hàng và điều khoản trong bài là giả lập. Đây là ví dụ phân tích nghiệp vụ và hạch toán minh họa; hệ thống tài khoản, cách phân loại nợ, dự phòng, miễn giảm lãi/phí và điều kiện cơ cấu thực tế phải tuân theo hợp đồng, chính sách tín dụng, thẩm quyền và quy định hiện hành của ngân hàng.

## 1. Mục tiêu của case study

Sau khi xử lý tình huống, người học cần:

- Đọc hồ sơ khoản vay và xác định dư nợ gốc, phần gốc quá hạn, lãi phải thu, phí và lãi phạt.
- Phân biệt tổng dư nợ gốc với tổng nghĩa vụ phải trả tại một ngày chốt.
- Xác định điều kiện, thẩm quyền và thời điểm quyết định cơ cấu có hiệu lực.
- Đối chiếu lịch trả nợ cũ với lịch trả nợ sau cơ cấu.
- Xác định khoản nào được dời kỳ hạn, khoản nào được điều chỉnh lãi suất, khoản nào tiếp tục phải trả riêng.
- Lập biến động số dư và bút toán khi cơ cấu, dự thu lãi, thu nợ và xử lý thanh toán thiếu.
- Kiểm tra hạn mức tín dụng, dư nợ cam kết và trạng thái khoản vay sau cơ cấu.
- Phân biệt một lần thanh toán bị gửi lại với hai lệnh thanh toán độc lập cùng giảm tiền trên tài khoản khách hàng.
- Xử lý timeout, kết quả thu nợ chưa rõ và đối soát giữa tài khoản khách hàng, sổ khoản vay, GL và tài khoản thu hộ.
- Đưa ra tiêu chí nghiệm thu nghiệp vụ dựa trên nghĩa vụ và số dư có thể kiểm chứng.

## 2. Hồ sơ khách hàng và khoản vay

### 2.1. Hồ sơ khách hàng giả lập

| Trường | Giá trị |
|---|---|
| Khách hàng | Công ty An Phú |
| Mã khách hàng | CIF-BIZ-0205 |
| Loại khách hàng | Doanh nghiệp |
| Ngành nghề | Phân phối thiết bị công nghiệp |
| Tài khoản thanh toán | DDA-BIZ-0205 |
| Đồng tiền khoản vay | VND |
| Trạng thái KYC | Đã xác minh theo hồ sơ ngân hàng |
| Tình trạng hoạt động | Đang hoạt động |
| Nguồn trả nợ dự kiến | Dòng tiền thu từ khách hàng mua hàng |

Thông tin doanh nghiệp và mã định danh trong case là dữ liệu học tập. Hồ sơ thực tế cần có người đại diện, chủ sở hữu hưởng lợi, người được ủy quyền, thông tin tài chính, tài sản bảo đảm và kết quả kiểm tra theo quy trình tín dụng.

### 2.2. Hợp đồng vay ban đầu

| Thuộc tính | Điều khoản ban đầu |
|---|---|
| Mã khoản vay | LN-2025-014 |
| Hạn mức được phê duyệt | 1.200.000.000 VND |
| Số tiền đã giải ngân | 1.200.000.000 VND |
| Dư nợ gốc tại ngày chốt | 720.000.000 VND |
| Lãi suất ban đầu | 10%/năm |
| Phương thức trả nợ | Trả gốc định kỳ và lãi theo dư nợ thực tế |
| Tài khoản thu nợ | DDA-BIZ-0205 |
| Tài sản bảo đảm | Quyền tài sản/hàng tồn kho theo hồ sơ giả lập |
| Ngày chốt phân tích | 30/09/2026 |

Hạn mức đã được giải ngân hết 1,2 tỷ. Tại ngày chốt, dư nợ gốc còn 720 triệu; phần hạn mức chưa giải ngân bằng 0. Việc cơ cấu không làm tăng hạn mức được phê duyệt và không phát sinh giải ngân mới.

### 2.3. Thành phần nghĩa vụ tại ngày 30/09/2026

Trong 720 triệu dư nợ gốc:

- 120.000.000 VND là gốc đã đến hạn nhưng chưa trả.
- 600.000.000 VND là gốc chưa đến hạn theo lịch cũ.

Các khoản phải thu khác:

- Lãi trong hạn/quá hạn đã phát sinh nhưng chưa thu: 18.000.000 VND.
- Lãi phạt chậm trả đã xác định theo hợp đồng: 2.000.000 VND.
- Phí còn phải thu: 1.000.000 VND.

| Thành phần | Số tiền | Phân loại tại ngày chốt |
|---|---:|---|
| Gốc chưa đến hạn | 600.000.000 | Gốc phải thu |
| Gốc quá hạn | 120.000.000 | Gốc phải thu quá hạn |
| **Tổng dư nợ gốc** | **720.000.000** | **Không cộng trùng hai dòng trên** |
| Lãi đã phát sinh chưa thu | 18.000.000 | Lãi phải thu |
| Lãi phạt | 2.000.000 | Lãi phạt phải thu |
| Phí | 1.000.000 | Phí phải thu |
| **Tổng nghĩa vụ đã ghi nhận** | **741.000.000** | **Gốc + lãi + lãi phạt + phí** |

Con số 741 triệu là tổng các khoản gốc và khoản phải thu đã ghi nhận tại ngày chốt, chưa bao gồm lãi tương lai chưa phát sinh. Không được gọi toàn bộ 741 triệu là dư nợ gốc.

## 3. Nguyên nhân xin cơ cấu và bằng chứng

Công ty An Phú bị chậm thu tiền từ hai khách hàng lớn, khiến dòng tiền ngắn hạn không đủ trả các kỳ gốc đã đến hạn. Hoạt động kinh doanh vẫn tiếp tục; doanh nghiệp cung cấp kế hoạch thu hồi công nợ và dòng tiền dự kiến cho các kỳ tiếp theo.

Hồ sơ đề nghị cơ cấu gồm:

- Đơn đề nghị điều chỉnh thời hạn trả nợ, nêu rõ khoản vay và kỳ hạn cần điều chỉnh.
- Báo cáo tài chính và báo cáo quản trị gần nhất.
- Sao kê tài khoản, công nợ phải thu/phải trả và lịch thu tiền dự kiến.
- Hợp đồng bán hàng, hóa đơn và bằng chứng khoản phải thu bị chậm.
- Dự báo dòng tiền theo tháng trong thời gian đề nghị cơ cấu.
- Tình trạng tài sản bảo đảm, giá trị định giá gần nhất và bảo hiểm nếu có.
- Lịch sử trả nợ, số ngày quá hạn và các lần cơ cấu trước đó nếu có.
- Phương án khắc phục nguyên nhân thiếu hụt dòng tiền.
- Cam kết bổ sung chứng từ và điều kiện kiểm soát sau cơ cấu.

Ngân hàng phải đánh giá khả năng trả nợ sau cơ cấu, không chỉ dựa trên mong muốn giảm số tiền phải trả ngay. Nếu dòng tiền dự kiến vẫn không đủ trả lãi và gốc theo lịch mới, phương án cần được điều chỉnh hoặc từ chối theo thẩm quyền.

## 4. Phương án cơ cấu được phê duyệt

Sau khi thẩm định, cấp có thẩm quyền phê duyệt phụ lục cơ cấu với hiệu lực từ ngày 01/10/2026. Khách hàng ký chấp thuận trước khi lịch mới được kích hoạt.

### 4.1. Điều khoản mới

| Thuộc tính | Điều khoản sau cơ cấu |
|---|---|
| Ngày hiệu lực | 01/10/2026 |
| Dư nợ gốc được cơ cấu | 720.000.000 VND |
| Lãi suất từ ngày hiệu lực | 9%/năm |
| Kỳ hạn mới | 24 tháng |
| Ân hạn gốc | 3 tháng đầu, từ 01/10 đến 31/12/2026 |
| Trả lãi trong ân hạn | Trả lãi hàng tháng trên dư nợ thực tế |
| Trả gốc | 21 kỳ hàng tháng từ 31/01/2027 đến 30/09/2028 |
| Phương pháp trả gốc | Gốc đều, kỳ cuối điều chỉnh phần làm tròn |
| Lãi suất tính lãi tương lai | 9%/năm kể từ ngày hiệu lực |
| Lãi đã phát sinh 18 triệu | Không nhập gốc; thu dần theo lịch mới |
| Lãi phạt 2 triệu | Không miễn; thu tại kỳ tháng 9 của lịch mới |
| Phí 1 triệu | Không miễn; thu tại kỳ đầu tiên có trả gốc |
| Giải ngân mới | Không |
| Tài khoản thu nợ | DDA-BIZ-0205 |

Các khoản lãi, phí và lãi phạt đã phát sinh được giữ thành các khoản phải thu riêng. Không nhập 21 triệu này vào dư nợ gốc 720 triệu. Phụ lục chỉ thay đổi thời hạn, lãi suất tương lai và thời điểm thu các khoản đã phát sinh theo phê duyệt.

### 4.2. Lịch phân bổ khoản phải thu cũ

Khoản lãi đã phát sinh 18 triệu được chia thành sáu kỳ, mỗi kỳ 3 triệu, từ tháng 01 đến tháng 06/2027. Phí 1 triệu thu tại kỳ tháng 01/2027. Lãi phạt 2 triệu thu tại kỳ tháng 06/2027.

| Kỳ mới | Lãi cũ phải thu | Phí cũ | Lãi phạt cũ | Tổng khoản cũ thu trong kỳ |
|---|---:|---:|---:|---:|
| 31/01/2027 | 3.000.000 | 1.000.000 | 0 | 4.000.000 |
| 28/02/2027 | 3.000.000 | 0 | 0 | 3.000.000 |
| 31/03/2027 | 3.000.000 | 0 | 0 | 3.000.000 |
| 30/04/2027 | 3.000.000 | 0 | 0 | 3.000.000 |
| 31/05/2027 | 3.000.000 | 0 | 0 | 3.000.000 |
| 30/06/2027 | 3.000.000 | 0 | 2.000.000 | 5.000.000 |
| **Tổng** | **18.000.000** | **1.000.000** | **2.000.000** | **21.000.000** |

Lịch thu 21 triệu là lịch thu các khoản phải thu cũ. Các khoản này không làm tăng gốc và không phát sinh lại thành lãi mới khi đưa vào lịch thu.

### 4.3. Lịch trả gốc mới

Sau ba tháng ân hạn gốc, 720 triệu được phân bổ thành 21 kỳ:

- 20 kỳ đầu: 34.285.714 VND/kỳ.
- Kỳ cuối: 34.285.720 VND để xử lý phần làm tròn.

Kiểm tra:

\[
20 \times 34.285.714 + 34.285.720
= 720.000.000\ VND
\]

Tổng gốc trong lịch mới bằng đúng dư nợ gốc được cơ cấu. Phần gốc 120 triệu đã quá hạn theo lịch cũ nằm trong 720 triệu này; không cộng thêm 120 triệu lần nữa.

## 5. Đối chiếu nghĩa vụ trước và sau cơ cấu

### 5.1. Trước quyết định cơ cấu

Tại ngày 30/09/2026, nghĩa vụ đã ghi nhận:

| Loại nghĩa vụ | Số dư | Trạng thái |
|---|---:|---|
| Gốc | 720.000.000 | Trong đó 120 triệu quá hạn |
| Lãi đã phát sinh chưa thu | 18.000.000 | Phải thu |
| Lãi phạt | 2.000.000 | Phải thu |
| Phí | 1.000.000 | Phải thu |
| **Tổng** | **741.000.000** | **Đã ghi nhận** |

Theo lịch cũ, 120 triệu gốc và các khoản lãi/phí nêu trên đang quá hạn hoặc đến hạn chưa trả. 600 triệu gốc còn lại chưa đến hạn.

### 5.2. Sau quyết định cơ cấu có hiệu lực

Tại ngày 01/10/2026, ngay sau khi phụ lục có hiệu lực và trước khi phát sinh khoản thu/chi mới:

| Loại nghĩa vụ | Số dư sau cơ cấu | Cách theo dõi |
|---|---:|---|
| Gốc | 720.000.000 | Theo lịch trả gốc mới |
| Lãi cũ đã phát sinh | 18.000.000 | Khoản phải thu riêng, chia sáu kỳ |
| Lãi phạt cũ | 2.000.000 | Khoản phải thu riêng, thu tháng 06/2027 |
| Phí cũ | 1.000.000 | Khoản phải thu riêng, thu tháng 01/2027 |
| **Tổng** | **741.000.000** | **Không thay đổi do chỉ ký cơ cấu** |

Sau ngày hiệu lực, lãi mới phát sinh theo dư nợ thực tế và mức 9%/năm. Lãi tương lai chưa phát sinh không được cộng ngay vào tổng 741 triệu.

### 5.3. So sánh thay đổi

| Nội dung | Trước cơ cấu | Sau cơ cấu |
|---|---|---|
| Dư nợ gốc | 720 triệu | 720 triệu |
| Gốc quá hạn theo lịch cũ | 120 triệu | Được phân bổ lại trong lịch mới; lịch sử quá hạn vẫn lưu |
| Lãi đã phát sinh | 18 triệu phải thu | Vẫn 18 triệu, thu theo sáu kỳ |
| Lãi phạt | 2 triệu phải thu | Vẫn 2 triệu, thu theo lịch được duyệt |
| Phí | 1 triệu phải thu | Vẫn 1 triệu, thu theo lịch được duyệt |
| Lãi suất tương lai | 10%/năm theo hợp đồng cũ | 9%/năm từ 01/10/2026 |
| Kỳ hạn | Lịch cũ | 24 tháng, đến 30/09/2028 |
| Ân hạn gốc | Không có trong lịch cũ | 3 tháng |
| Giải ngân mới | Không | Không |
| Tổng gốc + khoản phải thu đã ghi nhận tại thời điểm chuyển đổi | 741 triệu | 741 triệu |

Quyết định cơ cấu thay đổi thời điểm phải trả và điều kiện áp dụng trong tương lai. Nó không tự làm giảm 720 triệu gốc, không xóa 21 triệu khoản phải thu và không tạo khoản giải ngân mới.

## 6. Lịch trả nợ sau cơ cấu

### 6.1. Ba kỳ ân hạn gốc

Trong tháng 10, 11 và 12/2026, khách hàng trả lãi theo dư nợ thực tế, chưa trả gốc. Lãi được tính theo Actual/365 và số ngày thực tế trong từng kỳ.

Để minh họa, giả sử kỳ lãi đầu tiên có 30 ngày:

\[
720.000.000 \times 9\% \times \frac{30}{365}
= 5.326.027,40\ VND
\]

Lãi kỳ đầu làm tròn theo giả định của case là 5.326.027 VND. Khi thanh toán:

- Dư nợ gốc vẫn là 720 triệu.
- Lãi phải thu hiện tại giảm theo số tiền đã thu.
- Số dư tài khoản thanh toán khách hàng giảm theo số tiền thanh toán.
- Không ghi giảm gốc trong ba kỳ ân hạn.

Số ngày thực tế và quy tắc làm tròn phải lấy từ lịch sản phẩm và hợp đồng; 30 ngày chỉ là giả định minh họa.

Trong case, giả định ba kỳ lãi tháng 10, 11 và 12/2026 được khách hàng thanh toán đúng hạn. Vì vậy, kỳ lãi 31 ngày kết thúc ngày 31/01/2027 được tính riêng trên dư nợ 720 triệu, không cộng dồn lãi của ba kỳ ân hạn đã trả.

### 6.2. Các kỳ trả gốc từ tháng 01/2027

Từ 31/01/2027, khách hàng trả gốc đều. Tiền lãi mỗi kỳ tính trên dư nợ gốc đầu kỳ và số ngày thực tế của kỳ:

\[
Lãi\ kỳ = Dư\ nợ\ gốc\ đầu\ kỳ \times 9\% \times \frac{Số\ ngày\ thực\ tế}{365}
\]

Kỳ trả gốc đầu tiên kết thúc ngày 31/01/2027, tính từ ngày 31/12/2026, có 31 ngày theo giả định lịch của case:

- Gốc đến hạn: 34.285.714 VND.
- Lãi hiện tại: 5.503.562 VND.
- Lãi cũ thu theo lịch: 3.000.000 VND.
- Phí cũ thu theo lịch: 1.000.000 VND.
- Lãi phạt cũ: 0 VND.

Tổng kỳ phải thu:

\[
34.285.714 + 5.503.562 + 3.000.000 + 1.000.000
= 43.789.276\ VND
\]

Sau khi thu đủ, dư nợ gốc:

\[
720.000.000 - 34.285.714
= 685.714.286\ VND
\]

### 6.3. Ví dụ bảng lịch rút gọn

Bảng dưới đây minh họa cấu trúc lịch, không thay thế lịch tính lãi chi tiết theo từng ngày:

| Kỳ | Ngày đến hạn | Gốc đến hạn | Lãi hiện tại | Khoản phải thu cũ | Ghi chú |
|---|---|---:|---|---:|---|
| 1 | 31/10/2026 | 0 | Theo dư nợ 720 triệu, 9% | 0 | Ân hạn gốc |
| 2 | 30/11/2026 | 0 | Theo dư nợ thực tế | 0 | Ân hạn gốc |
| 3 | 31/12/2026 | 0 | Theo dư nợ thực tế | 0 | Ân hạn gốc |
| 4 | 31/01/2027 | 34.285.714 | Theo dư nợ đầu kỳ | 4.000.000 | Lãi cũ 3m + phí 1m |
| 5 | 28/02/2027 | 34.285.714 | Theo dư nợ đầu kỳ | 3.000.000 | Thu lãi cũ |
| 6 | 31/03/2027 | 34.285.714 | Theo dư nợ đầu kỳ | 3.000.000 | Thu lãi cũ |
| 7 | 30/04/2027 | 34.285.714 | Theo dư nợ đầu kỳ | 3.000.000 | Thu lãi cũ |
| 8 | 31/05/2027 | 34.285.714 | Theo dư nợ đầu kỳ | 3.000.000 | Thu lãi cũ |
| 9 | 30/06/2027 | 34.285.714 | Theo dư nợ đầu kỳ | 5.000.000 | Lãi cũ 3m + phạt 2m |
| 10–24 | Hàng tháng đến 30/09/2028 | 34.285.714/kỳ, kỳ cuối điều chỉnh | Theo dư nợ đầu kỳ | 0 | Trả gốc và lãi hiện tại |

Các ngày cuối tháng cần được xác định theo lịch sản phẩm, ngày làm việc và quy tắc ngày nghỉ đã ký. Bảng rút gọn không được dùng để thay thế số tiền lãi chính xác trên thông báo thu nợ.

## 7. Điều kiện để quyết định cơ cấu có hiệu lực

Một quyết định phê duyệt nội bộ chưa nhất thiết làm thay đổi nghĩa vụ hợp đồng ngay lập tức. Case này chỉ áp dụng lịch mới từ 01/10/2026 khi hoàn tất các điều kiện:

1. Cấp có thẩm quyền phê duyệt phương án cơ cấu cho dư nợ và điều khoản nêu trong hồ sơ.
2. Bộ phận tín dụng kiểm tra điều kiện phê duyệt, giới hạn thẩm quyền và các điều kiện kèm theo.
3. Bộ phận pháp lý/kiểm soát hợp đồng rà soát phụ lục và các văn bản bảo đảm liên quan.
4. Khách hàng ký chấp thuận lãi suất, kỳ hạn, lịch trả nợ và cách xử lý khoản phải thu cũ.
5. Tài sản bảo đảm và cam kết liên quan được xác minh/cập nhật nếu quyết định yêu cầu.
6. Hệ thống khoản vay tạo lịch mới, giữ liên kết với hợp đồng cũ và lưu phiên bản.
7. Người kiểm soát độc lập xác nhận dư nợ gốc, lãi, phí, lãi phạt và lịch mới khớp với quyết định.
8. Ngày hiệu lực được ghi đúng; không lùi ngày hiệu lực để xóa trạng thái quá hạn trong quá khứ.

Nếu khách hàng chưa ký phụ lục hoặc điều kiện hiệu lực chưa hoàn tất, lịch cũ vẫn được áp dụng theo hợp đồng. Trạng thái có thể là “đã phê duyệt, chờ hoàn tất điều kiện”, không được cập nhật như khoản vay đã cơ cấu hiệu lực.

## 8. Thẩm quyền phê duyệt và kiểm soát

Trong case, dư nợ gốc 720 triệu và việc điều chỉnh kỳ hạn/lãi suất thuộc thẩm quyền Hội đồng tín dụng cấp vùng theo ma trận giả lập của ngân hàng.

| Vai trò | Trách nhiệm |
|---|---|
| Quan hệ khách hàng | Tiếp nhận đề nghị, kiểm tra hồ sơ ban đầu và làm rõ nhu cầu |
| Chuyên viên tín dụng | Phân tích dòng tiền, lịch sử trả nợ, tài sản bảo đảm và phương án |
| Quản lý rủi ro tín dụng | Đánh giá độc lập khả năng trả nợ và tác động rủi ro |
| Pháp chế/kiểm soát hợp đồng | Kiểm tra phụ lục, điều khoản, hiệu lực và bảo đảm |
| Hội đồng tín dụng | Quyết định cơ cấu trong phạm vi thẩm quyền |
| Vận hành tín dụng | Cập nhật điều khoản, lịch thu và trạng thái khoản vay |
| Kế toán/GL control | Kiểm tra số dư gốc, lãi phải thu, phí, phạt và bút toán |
| Người kiểm soát độc lập | Đối chiếu nội dung quyết định với dữ liệu được cập nhật |

Người lập đề xuất không tự phê duyệt thay đổi điều khoản. Người nhập lịch mới không tự kiểm soát chính dữ liệu mình vừa nhập. Mọi miễn/giảm lãi, miễn phí, xóa lãi phạt hoặc thay đổi tài sản bảo đảm phải có quyết định riêng nếu vượt ngoài nội dung đã được duyệt.

## 9. Bút toán và tác động sổ cái

Các bút toán dưới đây minh họa trên sổ ngân hàng. Tên tài khoản chi tiết và việc phân loại lại theo danh mục nợ cơ cấu phải theo hệ thống tài khoản và chính sách kế toán của ngân hàng.

### 9.1. Bút toán giải ngân ban đầu

Khi giải ngân 1,2 tỷ vào tài khoản thanh toán của doanh nghiệp:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Cho vay khách hàng – gốc | 1.200.000.000 | |
| Tiền gửi thanh toán khách hàng | | 1.200.000.000 |

Đây là bút toán lịch sử tại thời điểm giải ngân, không được tạo lại khi cơ cấu.

### 9.2. Bút toán tại ngày cơ cấu

Trong case, quyết định cơ cấu chỉ thay đổi kỳ hạn, lãi suất tương lai và lịch thu khoản phải thu cũ. Không có tiền mới giải ngân, không có tiền khách hàng thanh toán và không có khoản nợ nào được miễn.

Vì vậy, bản thân việc ký phụ lục không tạo bút toán tiền mặt mới:

- Dư nợ gốc vẫn 720.000.000 VND.
- Lãi phải thu cũ vẫn 18.000.000 VND.
- Lãi phạt vẫn 2.000.000 VND.
- Phí phải thu vẫn 1.000.000 VND.
- Tổng các khoản đã ghi nhận vẫn 741.000.000 VND.

Hệ thống cập nhật lịch trả nợ và thuộc tính cơ cấu trong hồ sơ khoản vay. Nếu ngân hàng sử dụng tài khoản GL riêng để phân loại khoản vay cơ cấu, bút toán phân loại lại phải theo mapping đã phê duyệt; tổng dư nợ gốc và tổng giá trị phải thu không được tăng chỉ vì đổi nhóm tài khoản.

### 9.3. Dự thu lãi sau cơ cấu

Ví dụ kỳ lãi đầu tiên trong thời gian ân hạn gốc (01/10 đến 31/10/2026), giả định 30 ngày, dư nợ đầu kỳ 720 triệu, lãi suất 9%:

\[
Lãi = 720.000.000 \times 9\% \times \frac{30}{365}
= 5.326.027,40\ VND
\]

Theo quy tắc làm tròn của case, số lãi phải thu là 5.326.027 VND:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Lãi cho vay phải thu | 5.326.027 | |
| Thu nhập lãi cho vay | | 5.326.027 |

Lãi mới phát sinh sau ngày hiệu lực theo 9%. Không tính lại 18 triệu lãi cũ theo lãi suất mới nếu quyết định không quy định hồi tố.

### 9.4. Thu kỳ đầu có cả gốc, lãi và khoản cũ

Giả sử ngày 31/01/2027 khách hàng thanh toán đủ 43.789.276 VND vào tài khoản thu nợ. Kỳ tính lãi có 31 ngày (từ 31/12/2026 đến 31/01/2027). Phân bổ theo thỏa thuận trong case:

- Phí cũ: 1.000.000 VND.
- Lãi cũ: 3.000.000 VND.
- Lãi hiện tại: 5.503.562 VND.
- Gốc: 34.285.714 VND.

Nếu thu từ tài khoản tiền gửi của khách hàng tại chính ngân hàng:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán khách hàng | 43.789.276 | |
| Phí phải thu | | 1.000.000 |
| Lãi cho vay phải thu cũ | | 3.000.000 |
| Lãi cho vay phải thu kỳ hiện tại | | 5.503.562 |
| Cho vay khách hàng – gốc | | 34.285.714 |

Sau bút toán:

- Dư nợ gốc giảm từ 720.000.000 xuống 685.714.286 VND.
- Lãi cũ phải thu giảm từ 18.000.000 xuống 15.000.000 VND.
- Phí phải thu giảm từ 1.000.000 xuống 0.
- Lãi hiện tại kỳ đầu được tất toán theo số tiền thu.
- Lãi phạt cũ 2.000.000 VND vẫn còn phải thu đến kỳ tháng 06/2027.

### 9.5. Nếu khách hàng thanh toán thiếu

Giả sử khách hàng chỉ thanh toán 20.000.000 VND trong kỳ đầu ngày 31/01/2027. Theo thứ tự phân bổ giả định của case: phí đến hạn, lãi phạt đến hạn, lãi cũ đến hạn, lãi hiện tại, sau đó mới đến gốc.

Trong kỳ đầu chưa đến hạn lãi phạt, nên số tiền được phân bổ:

- Phí cũ: 1.000.000 VND.
- Lãi cũ: 3.000.000 VND.
- Lãi hiện tại: 5.503.562 VND.
- Còn lại cho gốc: 10.496.438 VND.

Gốc đến hạn là 34.285.714 VND, do đó phần gốc chưa thu là:

\[
34.285.714 - 10.496.438 = 23.789.276\ VND
\]

Ngân hàng phải ghi nhận phần nghĩa vụ còn thiếu và trạng thái quá hạn theo quy tắc. Không được đánh dấu kỳ trả nợ đã hoàn tất chỉ vì khách hàng đã trả một phần.

Sau khi phân bổ 10.496.438 VND vào gốc, dư nợ gốc còn 709.503.562 VND; phần gốc đến hạn chưa thu 23.789.276 VND vẫn phải được theo dõi là nghĩa vụ còn thiếu theo chính sách.

### 9.6. Điều chỉnh khi có miễn/giảm được phê duyệt

Case chính không miễn khoản nào. Nếu một quyết định riêng cho phép miễn 2 triệu lãi phạt, hệ thống phải lưu người duyệt, căn cứ, ngày hiệu lực và khoản phải thu được miễn. Bút toán ghi giảm khoản phải thu và ghi nhận chi phí/điều chỉnh thu nhập theo chính sách kế toán. Không được xóa số dư phải thu chỉ bằng cách sửa trường dữ liệu hoặc thay đổi lịch thu.

## 10. Trạng thái khoản vay và lịch sử quá hạn

Khoản vay cần phân biệt trạng thái hợp đồng, trạng thái lịch trả nợ và phân loại rủi ro:

| Trạng thái | Ý nghĩa |
|---|---|
| Active – original terms | Khoản vay còn hiệu lực theo hợp đồng ban đầu |
| Restructure proposed | Khách hàng đề nghị cơ cấu, ngân hàng đang thẩm định |
| Restructure approved – pending effectiveness | Đã được duyệt nội bộ nhưng chưa đủ điều kiện hiệu lực |
| Restructured – effective | Phụ lục đã ký và lịch mới có hiệu lực |
| Past due | Có nghĩa vụ đến hạn chưa được thanh toán theo lịch đang có hiệu lực |
| Settled | Gốc và các khoản phải trả đã được tất toán |
| Written off | Xử lý theo quyết định và chính sách riêng; không đồng nghĩa đã thu được tiền |

Khi cơ cấu có hiệu lực, hệ thống giữ:

- Ngày quá hạn theo lịch cũ và lịch sử các kỳ bị chậm.
- Số dư gốc quá hạn tại thời điểm trước cơ cấu.
- Các khoản lãi, phí và lãi phạt đã phát sinh.
- Ngày phê duyệt, ngày khách hàng ký và ngày hiệu lực.
- Lịch cũ và lịch mới.
- Lý do thay đổi và người có thẩm quyền.

Không tự động xóa số ngày quá hạn hoặc chuyển khoản vay sang trạng thái tốt chỉ vì lịch mới đã được tạo. Phân loại nợ, nhóm nợ và dự phòng được xác định theo quy định và chính sách áp dụng cho khoản vay cơ cấu.

## 11. Hạn mức tín dụng và dư nợ cam kết

Trước cơ cấu:

| Chỉ tiêu | Số tiền |
|---|---:|
| Hạn mức được phê duyệt | 1.200.000.000 |
| Đã giải ngân lũy kế | 1.200.000.000 |
| Dư nợ gốc hiện tại | 720.000.000 |
| Gốc đã thu lũy kế | 480.000.000 |
| Hạn mức chưa giải ngân | 0 |

Sau cơ cấu:

- Hạn mức phê duyệt ban đầu vẫn là 1,2 tỷ, trừ khi có quyết định thay đổi hạn mức riêng.
- Dư nợ gốc vẫn là 720 triệu ngay sau khi cơ cấu.
- Không có khoản giải ngân mới.
- Hạn mức chưa giải ngân vẫn bằng 0.
- Kỳ hạn mới không làm tăng số tiền gốc.

Nếu ngân hàng báo cáo tổng mức rủi ro tín dụng, cần phân biệt dư nợ gốc, lãi phải thu, phí/lãi phạt và các cam kết ngoại bảng nếu có. Không cộng lãi tương lai chưa phát sinh vào dư nợ gốc hoặc hạn mức đã sử dụng.

## 12. Đối chiếu dữ liệu trước và sau cơ cấu

### 12.1. Các đối tượng phải khớp

| Đối tượng | Dữ liệu cần đối chiếu |
|---|---|
| Hồ sơ khách hàng | CIF, chủ thể vay, người đại diện, tài khoản thu nợ |
| Hợp đồng gốc | Mã hợp đồng, hạn mức, số tiền giải ngân, điều khoản ban đầu |
| Quyết định cơ cấu | Mã quyết định, thẩm quyền, điều kiện, ngày hiệu lực |
| Phụ lục hợp đồng | Lãi suất mới, kỳ hạn, ân hạn, lịch thu khoản cũ |
| Sổ khoản vay | Dư nợ gốc, gốc quá hạn, lãi, phí, lãi phạt |
| Lịch trả nợ | Lịch cũ, lịch mới, từng kỳ và số tiền đến hạn |
| Tài khoản khách hàng | Các khoản thu nợ, ngày giá trị, số tiền ghi Nợ |
| GL | Gốc cho vay, lãi phải thu, thu nhập lãi, phí và lãi phạt |
| Tài sản bảo đảm | Giá trị, trạng thái pháp lý, bảo hiểm và điều kiện duy trì |
| Báo cáo rủi ro | Lịch sử quá hạn, phân loại nợ và dự phòng theo chính sách |

### 12.2. Quy tắc kiểm tra không cộng trùng

- 120 triệu gốc quá hạn là một phần của 720 triệu gốc, không phải khoản cộng thêm.
- 18 triệu lãi cũ là khoản phải thu riêng, không được nhập vào gốc khi chưa có phê duyệt vốn hóa.
- 2 triệu lãi phạt không phải lãi hiện tại phát sinh sau cơ cấu.
- 1 triệu phí không phải dư nợ gốc.
- Lãi tương lai theo 9% chỉ được ghi nhận khi phát sinh theo thời gian và quy tắc kế toán.
- Thu tiền phải giảm đúng thành phần nghĩa vụ đã được phân bổ.
- Lịch mới phải cộng đủ 720 triệu gốc, không cộng thêm phần gốc quá hạn cũ.

### 12.3. Đối chiếu tổng sau kỳ thu đầu tiên

Sau khi thu đủ kỳ đầu 43.789.276 VND:

| Thành phần | Trước thu | Đã thu | Còn lại sau thu |
|---|---:|---:|---:|
| Gốc | 720.000.000 | 34.285.714 | 685.714.286 |
| Lãi cũ | 18.000.000 | 3.000.000 | 15.000.000 |
| Phí cũ | 1.000.000 | 1.000.000 | 0 |
| Lãi phạt cũ | 2.000.000 | 0 | 2.000.000 |
| Lãi hiện tại kỳ đầu | 5.503.562 phải thu | 5.503.562 | 0 |

Tổng các khoản gốc và khoản phải thu còn lại sau thu:

\[
685.714.286 + 15.000.000 + 0 + 2.000.000
= 702.714.286\ VND
\]

Con số này không bao gồm lãi tương lai chưa phát sinh. Nếu hệ thống có các khoản phí khác hoặc điều chỉnh riêng, phải thêm theo chứng từ và phân loại phù hợp.

## 13. Thanh toán bị gửi lại và hai khoản thanh toán độc lập

Khi khách hàng trả nợ qua tài khoản DDA-BIZ-0205, cần phân biệt một lệnh thanh toán bị gửi lại do timeout với hai chỉ thị trả nợ riêng.

**Retry cùng lệnh:** cùng mã yêu cầu gốc/idempotency key, cùng khoản vay, cùng số tiền và cùng nội dung phân bổ. Lần gửi lại phải trả trạng thái của giao dịch gốc; không ghi Nợ DDA lần hai, không giảm dư nợ gốc/lãi lần hai và không phát sinh thêm chứng từ thu.

**Hai lệnh hợp lệ riêng:** khách hàng tạo hai chỉ thị có mã riêng và xác nhận riêng. Mỗi lệnh được kiểm tra số dư và nghĩa vụ còn lại tại thời điểm xử lý. Nếu cả hai hợp lệ, hai khoản thanh toán được ghi nhận riêng và tổng thu nợ bằng tổng hai lệnh.

Ví dụ khách hàng có 50 triệu khả dụng trong DDA. Lệnh P-001 thanh toán 20 triệu cho LN-2025-014 đã được ghi Nợ DDA nhưng ứng dụng timeout. Khách hàng gửi lại P-001 cùng mã: ngân hàng không ghi Nợ lần hai và không phân bổ thu nợ lần hai. Sau đó khách hàng chủ động tạo P-002 thanh toán thêm 10 triệu với mã riêng. Nếu khoản vay còn nghĩa vụ và đủ số dư, P-002 được xử lý độc lập.

| Chỉ tiêu | Sau P-001 | Retry P-001 | Sau P-002 riêng |
|---|---:|---:|---:|
| Số tiền ghi Nợ DDA | 20.000.000 | 0 | 10.000.000 |
| Tổng tiền đã ghi Nợ do hai chỉ thị hợp lệ | 20.000.000 | 20.000.000 | 30.000.000 |
| Số lần phân bổ P-001 | 1 | Không tăng | 1 |
| Số lần phân bổ P-002 | 0 | 0 | 1 |

Nếu P-001 đã ghi Nợ DDA nhưng chưa rõ kết quả phân bổ khoản vay, phải giữ trạng thái pending/unknown và đối soát tài khoản thu hộ, sổ khoản vay, GL trước retry. Không ghi Có lại khách hàng hoặc gửi lại lệnh mới khi chưa xác định tiền đã được nhận hay chưa.

## 14. Ngoại lệ nghiệp vụ

| Ngoại lệ | Rủi ro | Cách xử lý |
|---|---|---|
| Chỉ có phê duyệt nội bộ, chưa ký phụ lục | Dùng lịch mới khi chưa có hiệu lực | Giữ trạng thái approved-pending; tiếp tục theo điều khoản cũ đến khi đủ điều kiện |
| Phụ lục ký sau ngày dự kiến | Lịch mới bị áp dụng hồi tố | Ghi đúng ngày hiệu lực được phê duyệt; không tự backdate |
| Dư nợ gốc giữa sổ khoản vay và GL lệch | Cơ cấu sai số tiền | Đối chiếu bút toán giải ngân/thu nợ trước khi cập nhật |
| Gốc quá hạn bị cộng thêm vào tổng gốc | Tăng dư nợ giả | Xác nhận gốc quá hạn là một phần của dư nợ gốc 720 triệu |
| Lãi cũ bị nhập vào gốc không có phê duyệt | Vốn hóa sai nghĩa vụ | Giữ lãi phải thu riêng; chỉ vốn hóa khi có căn cứ và phê duyệt |
| Lãi suất mới áp dụng hồi tố | Sai số lãi phải thu | Áp dụng từ ngày hiệu lực, trừ khi quyết định nêu rõ cách xử lý khác |
| Lịch mới không cộng đủ gốc | Còn dư nợ không có kỳ thu | Kiểm tra tổng 21 kỳ bằng 720 triệu |
| Lịch mới cộng thừa gốc quá hạn | Thu nợ hai lần | Không cộng 120 triệu quá hạn thêm lần nữa |
| Khách hàng trả thiếu | Đánh dấu kỳ đã hoàn tất sai | Phân bổ theo thứ tự đã ký, ghi nhận phần còn thiếu và trạng thái quá hạn |
| Thu nợ timeout sau ghi Nợ DDA | Trừ tiền hoặc giảm dư nợ hai lần khi retry | Tra cứu mã gốc, giao dịch tài khoản, tài khoản thu hộ và bút toán khoản vay |
| Hai khoản trả nợ độc lập bị gộp | Bỏ sót một khoản thu hợp lệ | Đối chiếu mã chỉ thị riêng và phân bổ từng khoản |
| Miễn lãi phạt không có quyết định | Xóa khoản phải thu trái thẩm quyền | Giữ số dư cho đến khi có phê duyệt và bút toán điều chỉnh |
| Tài sản bảo đảm thay đổi giá trị | Mức bảo đảm không còn đủ | Định giá/kiểm tra và xử lý điều kiện bổ sung theo phê duyệt |
| Khách hàng trả nợ vào ngày nghỉ | Sai ngày giá trị và số ngày tính lãi | Áp dụng quy tắc ngày làm việc và cut-off đã thỏa thuận |
| Batch dự thu chạy lại | Ghi nhận lãi hai lần | Dùng mã kỳ và mã batch để nhận diện lần đã hạch toán |
| GL phân loại lại nhưng sổ khoản vay chưa cập nhật | Báo cáo hai nguồn không khớp | Đối chiếu mã bút toán và lịch sử cập nhật trước khi đóng ngày |

## 15. Tình huống tải cao và kiểm soát số dư

Trong ngày cuối tháng, ngày trả lương hoặc ngày nhiều khoản vay đến hạn, ngân hàng có thể nhận nhiều yêu cầu thu nợ đồng thời từ cùng một tài khoản khách hàng. Cần bảo đảm số dư và nghĩa vụ khoản vay được cập nhật nhất quán.

- **Độ trễ:** đo riêng thời gian tiếp nhận chỉ thị, kiểm tra số dư, ghi Nợ DDA, phân bổ vào khoản vay và cập nhật trạng thái khách hàng; theo dõi p95/p99.
- **Tính đúng số dư:** mỗi lệnh thu nợ được chấp nhận phải chiếm/ghi Nợ số tiền tương ứng một lần; hai lệnh đồng thời không được dùng chung cùng một phần số dư khả dụng.
- **Phân bổ đúng:** tiền thu phải được phân bổ đúng khoản vay, kỳ hạn, gốc, lãi, phí và lãi phạt theo thỏa thuận.
- **Không giảm dư nợ hai lần:** retry cùng mã không tạo thêm lần ghi Có thu nợ hoặc giảm gốc/lãi.
- **Hai lệnh độc lập:** hai chỉ thị riêng có mã riêng được xử lý riêng nếu tài khoản đủ số dư và khoản vay còn nghĩa vụ.
- **Hạn mức/ủy quyền:** kiểm tra người ra lệnh, quyền thu nợ tự động, giới hạn giao dịch và trạng thái tài khoản.
- **Pending/unknown:** nếu DDA đã ghi Nợ nhưng phản hồi phân bổ bị timeout, giữ trạng thái chưa rõ và đối soát trước khi thử lại.
- **Đối soát:** nối mã giao dịch DDA, mã thu hộ, mã phân bổ khoản vay, mã bút toán GL và kỳ trả nợ.
- **Bảo vệ tải:** nếu không thể bảo đảm cập nhật số dư và phân bổ nhất quán, ngân hàng phải xếp hàng hoặc trả trạng thái chưa chấp nhận theo quy tắc; không thông báo đã thu nợ thành công trước khi có bằng chứng.

Đối với lịch trả nợ sau cơ cấu, batch tạo lịch và batch dự thu lãi phải có mã kỳ/mã lần chạy. Chạy lại sau timeout không được tạo thêm kỳ trả nợ, thêm khoản phải thu hoặc ghi nhận cùng một ngày lãi lần thứ hai.

## 16. Đề bài thực hành

Sử dụng dữ kiện của case:

- Dư nợ gốc ngày 30/09/2026: 720.000.000 VND, gồm 120 triệu gốc quá hạn và 600 triệu gốc chưa đến hạn.
- Lãi đã phát sinh chưa thu: 18.000.000 VND.
- Lãi phạt: 2.000.000 VND.
- Phí: 1.000.000 VND.
- Lãi suất cũ: 10%/năm.
- Phương án mới hiệu lực 01/10/2026: 9%/năm, 24 tháng, 3 tháng ân hạn gốc, sau đó 21 kỳ gốc đều.
- Lãi cũ thu 3 triệu/tháng từ tháng 01 đến tháng 06/2027; phí 1 triệu thu tháng 01/2027; lãi phạt 2 triệu thu tháng 06/2027.
- Không vốn hóa, không miễn khoản phải thu cũ, không giải ngân mới.

Hãy tự giải:

1. Tính tổng nghĩa vụ đã ghi nhận tại 30/09/2026 và giải thích vì sao không gọi 741 triệu là dư nợ gốc.
2. Đối chiếu dư nợ gốc và khoản phải thu ngay sau khi phụ lục có hiệu lực.
3. Tính gốc mỗi kỳ trong 21 kỳ và kiểm tra tổng bằng 720 triệu.
4. Tính lãi kỳ 31/01/2027 nếu có 31 ngày, dư nợ đầu kỳ 720 triệu và lãi suất 9%/năm theo Actual/365.
5. Tính tổng khoản phải thu kỳ 31/01/2027 gồm gốc, lãi hiện tại, lãi cũ và phí.
6. Lập bút toán thu đủ kỳ đầu từ DDA-BIZ-0205.
7. Nếu khách hàng chỉ trả 20 triệu, xác định phần được phân bổ theo thứ tự thu nợ và phần gốc còn thiếu.
8. Xác định điều kiện để lịch mới có hiệu lực và trạng thái khoản vay nếu khách hàng chưa ký phụ lục.
9. Phân biệt retry P-001 cùng mã với chỉ thị thanh toán P-002 riêng.
10. Nêu dữ liệu phải đối chiếu nếu DDA đã ghi Nợ nhưng sổ khoản vay chưa xác nhận phân bổ.

## 17. Lời giải và kiểm tra số liệu tham khảo

### 17.1. Tổng nghĩa vụ trước cơ cấu

\[
720.000.000 + 18.000.000 + 2.000.000 + 1.000.000
= 741.000.000\ VND
\]

Trong đó 720 triệu là gốc; 21 triệu còn lại là lãi, lãi phạt và phí phải thu.

### 17.2. Tổng gốc trong lịch mới

\[
20 \times 34.285.714 + 34.285.720
= 720.000.000\ VND
\]

### 17.3. Lãi kỳ đầu

\[
720.000.000 \times 9\% \times \frac{31}{365}
= 5.503.561,64\ VND
\]

Làm tròn theo case: 5.503.562 VND.

### 17.4. Khoản phải trả kỳ đầu

\[
34.285.714 + 5.503.562 + 3.000.000 + 1.000.000
= 43.789.276\ VND
\]

### 17.5. Số dư sau khi thu đủ kỳ đầu

- Gốc còn lại: 685.714.286 VND.
- Lãi cũ còn phải thu: 15.000.000 VND.
- Phí cũ còn phải thu: 0 VND.
- Lãi phạt cũ còn phải thu: 2.000.000 VND.
- Lãi hiện tại kỳ đầu: đã thu đủ theo giả định.

Tổng gốc và khoản phải thu cũ còn lại:

\[
685.714.286 + 15.000.000 + 2.000.000
= 702.714.286\ VND
\]

### 17.6. Thanh toán thiếu 20 triệu

Phân bổ: phí 1 triệu, lãi cũ 3 triệu, lãi hiện tại 5.503.562 đồng, còn lại 10.496.438 đồng vào gốc. Dư nợ gốc còn 709.503.562 đồng. Gốc đến hạn 34.285.714 đồng, do đó còn thiếu 23.789.276 đồng gốc đến hạn. Khoản vay không được đánh dấu kỳ trả nợ đã hoàn tất.

## 18. Tiêu chí nghiệm thu nghiệp vụ

Chức năng đối chiếu nghĩa vụ trước và sau quyết định cơ cấu được nghiệm thu khi đáp ứng:

1. **Hồ sơ khoản vay:** nhận diện đúng CIF, hợp đồng, tài khoản thu nợ và tài sản bảo đảm.
2. **Ảnh chụp nghĩa vụ trước cơ cấu:** tách dư nợ gốc, gốc quá hạn, lãi phải thu, lãi phạt và phí.
3. **Không cộng trùng:** gốc quá hạn là một phần của tổng dư nợ gốc; không cộng thêm vào gốc.
4. **Thẩm quyền:** quyết định cơ cấu được phê duyệt bởi cấp có thẩm quyền theo ma trận.
5. **Điều kiện hiệu lực:** lịch mới chỉ có hiệu lực khi phụ lục và điều kiện bắt buộc hoàn tất.
6. **Lịch sử hợp đồng:** lưu hợp đồng cũ, quyết định, phụ lục, người ký và ngày hiệu lực.
7. **Lịch cũ/lịch mới:** có thể tra cứu và đối chiếu từng kỳ trước/sau cơ cấu.
8. **Dư nợ gốc:** sau cơ cấu vẫn là 720 triệu, không phát sinh giải ngân mới hoặc vốn hóa tự động.
9. **Khoản phải thu cũ:** 18 triệu lãi, 2 triệu lãi phạt và 1 triệu phí được theo dõi riêng theo lịch đã duyệt.
10. **Lãi suất tương lai:** áp dụng 9% từ 01/10/2026; không hồi tố nếu không có điều khoản/phê duyệt.
11. **Lịch gốc:** ba tháng ân hạn gốc và 21 kỳ gốc cộng đúng 720 triệu.
12. **Tính lãi:** sử dụng dư nợ đầu kỳ, số ngày thực tế, cơ sở Actual/365 và quy tắc làm tròn.
13. **Phân bổ thu nợ:** tiền thu được phân bổ đúng phí, lãi phạt, lãi cũ, lãi hiện tại và gốc theo thỏa thuận.
14. **Thanh toán thiếu:** phần nghĩa vụ chưa thu vẫn được theo dõi; không đánh dấu kỳ đã hoàn tất.
15. **Bút toán:** thu nợ làm giảm đúng DDA và từng khoản phải thu; tổng Nợ/Có cân.
16. **Phân loại khoản vay:** lịch sử quá hạn và phân loại rủi ro không bị xóa chỉ vì cơ cấu.
17. **Hạn mức:** hạn mức phê duyệt, đã giải ngân, dư nợ và phần chưa giải ngân được báo cáo riêng.
18. **Retry:** cùng mã thanh toán không ghi Nợ DDA hoặc phân bổ khoản vay lần hai.
19. **Hai lệnh độc lập:** hai chỉ thị riêng có mã riêng được xử lý riêng nếu đủ số dư và còn nghĩa vụ.
20. **Timeout:** DDA đã ghi Nợ nhưng phân bổ chưa rõ phải ở trạng thái pending/unknown và được đối soát theo mã gốc.
21. **Đối soát:** DDA, tài khoản thu hộ, sổ khoản vay, GL và kỳ trả nợ nối được bằng mã tham chiếu.
22. **Kiểm soát thay đổi:** thay đổi lịch, lãi suất, miễn giảm hoặc tài sản bảo đảm có lịch sử và phê duyệt.
23. **Tải cao:** p95/p99, tỷ lệ timeout và backlog thu nợ được đo; không làm sai số dư hoặc phân bổ trùng.
24. **Kiểm toán:** lưu người lập/duyệt, chứng từ, ngày hiệu lực, bút toán và lịch sử trạng thái.

## 19. Kết luận

Đối chiếu trước và sau cơ cấu phải giữ riêng dư nợ gốc, lãi đã phát sinh, lãi phạt và phí. Trong case, dư nợ gốc 720 triệu bao gồm 120 triệu gốc quá hạn; các khoản phải thu khác là 21 triệu, vì vậy tổng nghĩa vụ đã ghi nhận tại ngày chốt là 741 triệu.

Sau khi phụ lục có hiệu lực, dư nợ gốc vẫn là 720 triệu, lãi cũ/phí/lãi phạt vẫn được theo dõi riêng và thu theo lịch đã phê duyệt. Lãi mới tính theo 9% từ ngày hiệu lực. Không có bút toán giải ngân hoặc xóa nợ chỉ vì thay đổi lịch trả nợ.

Khi thu nợ, ngân hàng phải phân bổ đúng thành phần nghĩa vụ, cập nhật dư nợ và trạng thái kỳ trả nợ. Retry cùng mã chỉ tạo một lần ghi Nợ và một lần phân bổ; hai lệnh thanh toán độc lập được ghi nhận riêng. Nếu kết quả thu nợ chưa rõ, phải tra cứu mã gốc và đối soát DDA, tài khoản thu hộ, sổ khoản vay và GL trước khi gửi lại hoặc điều chỉnh số dư.
