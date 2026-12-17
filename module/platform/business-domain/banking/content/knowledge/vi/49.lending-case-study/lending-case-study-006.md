# Phân bổ khoản trả thiếu qua nhiều kỳ gốc và lãi

Case study đặt người học vào vai BA nghiệp vụ quản lý thu nợ của một khoản vay trả góp. Khách hàng đã bỏ lỡ nhiều kỳ trả nợ, sau đó nộp một khoản tiền nhỏ hơn tổng nghĩa vụ quá hạn. Vài ngày sau, khách hàng tiếp tục nộp thêm một khoản khác. Ngân hàng phải phân bổ từng khoản theo đúng thứ tự ưu tiên trong hợp đồng, cập nhật dư nợ gốc, lãi, phí, số tiền quá hạn và ngày quá hạn; đồng thời bảo đảm một yêu cầu thu nợ gửi lại không tạo ra lần ghi Nợ thứ hai.

Trọng tâm của bài là phân biệt **tiền đã thu**, **tiền đang chờ phân bổ**, **phần gốc đã thực sự được thanh toán** và **nghĩa vụ quá hạn còn lại**. Tổng tiền khách hàng nộp không đồng nghĩa toàn bộ số tiền đó làm giảm dư nợ gốc. Mỗi cấu phần phải được ghi nhận đúng khoản phải thu và đúng kỳ trả nợ.

Các điều khoản, mức phí và quy tắc phân bổ dưới đây là giả định của sản phẩm trong case study. Khi phân tích khoản vay thực tế, phải căn cứ hợp đồng tín dụng, phụ lục lịch trả nợ, thỏa thuận thu phí, chính sách phân bổ và quy định áp dụng tại ngân hàng.

## 1. Hồ sơ khoản vay

Khách hàng doanh nghiệp Minh Thành có khoản vay tại ngân hàng:

| Thuộc tính | Giá trị |
|---|---|
| Mã khách hàng | C-490 |
| Tài khoản thanh toán thu nợ | CASA-490-01 |
| Số dư CASA đầu ngày 08/04/2026 | 30.000.000 VND |
| Hold/phong tỏa hoặc lệnh chi khác trên CASA trong case | Không có |
| Mã khoản vay | L-49001 |
| Mục đích vay | Bổ sung vốn lưu động |
| Số tiền giải ngân ban đầu | 120.000.000 VND |
| Ngày giải ngân/ngày giá trị | 05/01/2026 |
| Thời hạn | 12 tháng |
| Phương thức trả gốc | Gốc đều 10.000.000 VND mỗi tháng |
| Lãi suất | 12%/năm, cố định trong case |
| Cơ sở tính lãi | Actual/365, tính trên dư nợ gốc thực tế theo ngày |
| Ngày đến hạn hàng tháng | Ngày 05 |
| Phương thức thu nợ | Trích nợ CASA-490-01 theo chỉ thị đã đăng ký |
| Phạt chậm trả | Phí cố định 100.000 VND cho mỗi kỳ sau 2 ngày ân hạn |
| Lãi phạt quá hạn bổ sung | Không áp dụng trong dữ kiện tính toán của case |
| Vốn hóa lãi/phí vào gốc | Không được phép |

Khách hàng không thanh toán ba kỳ đầu. Không có khoản trả gốc, lãi hoặc phí nào được thu trước ngày 08/04/2026. Vì vậy, dư nợ gốc thực tế vẫn là 120.000.000 VND trong toàn bộ ba kỳ tính lãi đầu tiên.

## 2. Lịch trả nợ và nghĩa vụ đến hạn

Lãi được tính theo dư nợ gốc thực tế từng ngày:

\[
I = P \times r \times \frac{d}{365}
\]

Trong đó \(P\) là dư nợ gốc thực tế trong kỳ, \(r=12\%\) mỗi năm và \(d\) là số ngày thực tế. Lãi từng kỳ được làm tròn đến đồng trước khi cộng vào số tiền phải thu.

Do khách hàng chưa trả gốc ở các kỳ trước, dư nợ thực tế vẫn là 120 triệu trong cả ba kỳ:

| Kỳ | Khoảng tính lãi | Số ngày | Gốc đến hạn | Lãi đến hạn từ Core | Phí chậm trả đã đánh giá | Tổng nghĩa vụ kỳ |
|---|---|---:|---:|---:|---:|---:|
| 1 | 05/01–05/02/2026 | 31 | 10.000.000 | 1.223.014 | 100.000 | 11.323.014 |
| 2 | 05/02–05/03/2026 | 28 | 10.000.000 | 1.104.658 | 100.000 | 11.204.658 |
| 3 | 05/03–05/04/2026 | 31 | 10.000.000 | 1.223.014 | 100.000 | 11.323.014 |
| **Tổng** |  | **90** | **30.000.000** | **3.550.686** | **300.000** | **33.850.686** |

Kiểm tra lãi:

\[
I_1 = 120.000.000 \times 12\% \times \frac{31}{365}
= 1.223.013,6986\ldots \approx 1.223.014
\]

\[
I_2 = 120.000.000 \times 12\% \times \frac{28}{365}
= 1.104.657,5342\ldots \approx 1.104.658
\]

\[
I_3 = 120.000.000 \times 12\% \times \frac{31}{365}
= 1.223.013,6986\ldots \approx 1.223.014
\]

Tổng lãi đến hạn là 3.550.686 VND. Phí chậm trả 100.000 VND mỗi kỳ đã được đánh giá theo hợp đồng sau thời gian ân hạn hai ngày. Case không tính thêm lãi phạt quá hạn và không cộng lãi/phí vào gốc.

Tổng nghĩa vụ đã đến hạn tại ngày 08/04 trước khi thu tiền:

\[
30.000.000 + 3.550.686 + 300.000
= 33.850.686\text{ VND}
\]

Kỳ thứ tư có ngày đến hạn 05/05/2026, chưa đến hạn tại các thời điểm trong case. Lãi dự thu của kỳ tiếp theo được tính riêng theo dư nợ thực tế; không cộng vào nghĩa vụ quá hạn của ba kỳ đầu.

## 3. Quy tắc phân bổ tiền trả nợ của sản phẩm

Hợp đồng và cấu hình thu nợ của L-49001 quy định thứ tự phân bổ theo **nhóm nghĩa vụ**, sau đó theo tuổi kỳ đến hạn:

1. Phí đến hạn chưa thu, từ kỳ cũ nhất đến kỳ mới nhất.
2. Lãi đến hạn chưa thu, từ kỳ cũ nhất đến kỳ mới nhất.
3. Gốc đến hạn chưa thu, từ kỳ cũ nhất đến kỳ mới nhất.
4. Chỉ sau khi toàn bộ nghĩa vụ quá hạn được xử lý mới xét khoản đến hạn hiện tại hoặc trả trước gốc, nếu khách hàng có chỉ thị riêng và sản phẩm cho phép.

Các nguyên tắc bổ sung:

- Khoản trả thiếu được phân bổ tuần tự theo thứ tự trên; không tự chọn cấu phần có lợi cho một kỳ.
- Lãi đã dự thu nhưng chưa đến hạn không nằm trong nhóm lãi đến hạn để thu ở case này.
- Tiền trả không được tự động phân bổ vào gốc của kỳ tương lai.
- Không vốn hóa phí hoặc lãi quá hạn thành dư nợ gốc.
- Số tiền ghi giảm gốc chỉ bằng phần được phân bổ vào gốc, không bằng toàn bộ số tiền thu.
- Nếu khoản thu đã vào tài khoản thu nợ chờ phân bổ, phải theo dõi riêng cho đến khi subledger phân bổ xong.

Đây là waterfall cụ thể của case. Một sản phẩm khác có thể quy định phân bổ theo từng kỳ (phí, lãi, gốc của kỳ cũ nhất rồi mới sang kỳ kế tiếp). Hai cách có thể tạo kết quả khác nhau với cùng khoản tiền. BA phải xác định đúng quy tắc trong hợp đồng/cấu hình; không trộn hai cách hoặc để nhân viên tự chọn.

## 4. Lần thu nợ thứ nhất: 17.500.000 VND ngày 08/04

Khách hàng yêu cầu trích 17.500.000 VND từ CASA-490-01 để trả nợ L-49001.

| Thời điểm | Sự kiện |
|---|---|
| 08/04/2026 09:59:50 | Người lập tạo chỉ thị thu nợ RP-0804, số tiền 17.500.000 VND. |
| 08/04/2026 09:59:55 | Người có quyền phê duyệt xác nhận chỉ thị theo hạn mức tài khoản. |
| 08/04/2026 10:00:00 | Ngân hàng nhận yêu cầu thực hiện RP-0804. |
| 08/04/2026 10:00:01 | Ghi Nợ CASA-490-01 17.500.000 VND và ghi Có tài khoản thu nợ chờ phân bổ. |
| 08/04/2026 10:00:02 | Kênh giao dịch bị timeout trước khi khách hàng nhận được phản hồi cuối. |
| 08/04/2026 10:00:15 | Kênh gửi lại cùng RP-0804, cùng instruction ID và idempotency key. |
| 08/04/2026 10:00:15 | Ngân hàng trả lại kết quả của lần thực hiện đã ghi nhận; không ghi Nợ CASA lần hai. |
| 08/04/2026 10:05:00 | Bộ phận thu nợ phân bổ 17.500.000 VND vào phí, lãi và gốc theo waterfall. |

Tại thời điểm 10:02, tiền đã rời CASA nhưng còn nằm trong tài khoản thu nợ chờ phân bổ. Khi đó:

- CASA giảm từ 30.000.000 xuống 12.500.000 VND.
- Tài khoản thu nợ chờ phân bổ có số dư Có 17.500.000 VND.
- Dư nợ gốc trên sổ chi tiết khoản vay chưa giảm cho đến khi phân bổ.
- Không được tạo thêm một lần thu nợ vì yêu cầu retry chỉ là lần gửi lại của RP-0804.

## 5. Phân bổ lần thu thứ nhất

Tổng số tiền 17.500.000 VND được phân bổ theo nhóm:

| Nhóm nghĩa vụ | Số tiền được phân bổ | Cách xác định |
|---|---:|---|
| Phí chậm trả | 300.000 | Thu đủ phí của cả ba kỳ, mỗi kỳ 100.000. |
| Lãi đến hạn | 3.550.686 | Thu đủ lãi của kỳ 1, kỳ 2 và kỳ 3. |
| Gốc đến hạn | 13.649.314 | Phần còn lại sau khi thu phí và lãi. |
| **Tổng** | **17.500.000** | Khớp khoản tiền đã nhận. |

Phần gốc 13.649.314 VND được phân bổ theo kỳ gốc cũ nhất:

- Kỳ 1: trả đủ 10.000.000 VND gốc.
- Kỳ 2: trả 3.649.314 VND gốc.
- Kỳ 3: chưa trả gốc.

Sau phân bổ:

| Kỳ | Phí còn phải trả | Lãi đến hạn còn phải trả | Gốc còn phải trả | Tổng còn quá hạn |
|---|---:|---:|---:|---:|
| 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 0 | 6.350.686 | 6.350.686 |
| 3 | 0 | 0 | 10.000.000 | 10.000.000 |
| **Tổng** | **0** | **0** | **16.350.686** | **16.350.686** |

Số dư gốc khoản vay:

\[
120.000.000 - 13.649.314 = 106.350.686\text{ VND}
\]

Số dư quá hạn giảm còn 16.350.686 VND, toàn bộ là gốc. Lãi và phí đến hạn của ba kỳ đã được thu đủ. Khoản gốc kỳ 2 còn thiếu 6.350.686 VND và gốc kỳ 3 còn thiếu 10.000.000 VND.

## 6. Lãi dự thu chưa đến hạn sau lần thu thứ nhất

Ngày 05/04 là ngày kết thúc kỳ tính lãi thứ ba. Từ 05/04 đến ngày giá trị thu nợ 08/04, dư nợ gốc thực tế vẫn là 120.000.000 VND. Lãi dự thu chưa đến hạn trong ba ngày này:

\[
120.000.000 \times 12\% \times \frac{3}{365}
= 118.356,1643\ldots \approx 118.356\text{ VND}
\]

Khoản 118.356 VND là lãi dự thu của kỳ tiếp theo, chưa đến hạn tại thời điểm phân bổ 08/04. Nó không nằm trong 3.550.686 VND lãi đến hạn của ba kỳ đầu và không được tự động lấy từ khoản trả 17.500.000 VND theo waterfall của case.

Khi khoản trả có ngày giá trị 08/04 làm giảm gốc xuống 106.350.686 VND, lãi tiếp tục được tính trên dư nợ thực tế từ ngày giá trị đó. Nếu ngày giá trị hoặc quy tắc ghi nhận của hợp đồng khác ngày phân bổ kỹ thuật, phải áp dụng đúng quy tắc hợp đồng và lưu cả hai mốc.

## 7. Lần thu nợ thứ hai: 5.500.000 VND ngày 10/04

Ngày 10/04/2026, khách hàng tạo chỉ thị RP-1004 để trích thêm 5.500.000 VND từ cùng CASA-490-01 trả khoản vay L-49001. RP-1004 có instruction ID, idempotency key và phê duyệt riêng; đây là khoản trả hợp lệ thứ hai, không phải retry của RP-0804.

| Thời điểm | Sự kiện |
|---|---|
| 10/04/2026 08:58 | Người lập tạo chỉ thị RP-1004, số tiền 5.500.000 VND. |
| 10/04/2026 08:59 | Người duyệt độc lập phê duyệt RP-1004. |
| 10/04/2026 09:00 | Ngân hàng ghi Nợ CASA-490-01 5.500.000 VND và ghi Có tài khoản thu nợ chờ phân bổ. |
| 10/04/2026 09:02 | Tiền đang chờ phân bổ vào các cấu phần nghĩa vụ. |
| 10/04/2026 09:05 | Phân bổ 5.500.000 VND vào gốc quá hạn cũ nhất. |

Tại 09:02:

- CASA giảm từ 12.500.000 xuống 7.000.000 VND.
- Tài khoản thu nợ chờ phân bổ có số dư Có 5.500.000 VND.
- Sổ chi tiết khoản vay chưa giảm gốc cho đến khi phân bổ.

## 8. Phân bổ lần thu thứ hai

Sau lần thu thứ nhất, toàn bộ phí và lãi đến hạn đã được thanh toán. Vì vậy, RP-1004 được phân bổ vào gốc quá hạn cũ nhất:

| Kỳ | Gốc quá hạn trước lần thu 2 | Phân bổ từ RP-1004 | Gốc quá hạn còn lại |
|---|---:|---:|---:|
| 2 | 6.350.686 | 5.500.000 | 850.686 |
| 3 | 10.000.000 | 0 | 10.000.000 |
| **Tổng** | **16.350.686** | **5.500.000** | **10.850.686** |

Sau lần thu thứ hai:

- Gốc đã trả lũy kế: 13.649.314 + 5.500.000 = 19.149.314 VND.
- Dư nợ gốc còn lại: 120.000.000 − 19.149.314 = **100.850.686 VND**.
- Gốc quá hạn còn lại: **10.850.686 VND**.
- Lãi đến hạn còn phải trả: 0 VND.
- Phí chậm trả còn phải trả: 0 VND.
- Gốc kỳ 2 còn thiếu 850.686 VND; gốc kỳ 3 còn thiếu 10.000.000 VND.

Ngày 10/04, phần gốc kỳ 2 vẫn còn 850.686 VND chưa trả. Ngày đến hạn cũ nhất còn nghĩa vụ chưa thanh toán vẫn là 05/03/2026. Theo quy ước DPD của case:

\[
DPD = 10/04/2026 - 05/03/2026 = 36\text{ ngày}
\]

Khoản vay vẫn ở trạng thái quá hạn; khoản trả thêm đã giảm số tiền quá hạn nhưng chưa tất toán nghĩa vụ gốc cũ nhất. Không được đặt DPD về 0 chỉ vì khách hàng đã nộp thêm tiền.

## 9. Lãi dự thu tại ngày 10/04

Lãi dự thu từ 05/04 đến 08/04 là 118.356 VND như mục 6. Sau ngày giá trị 08/04, dư nợ gốc là 106.350.686 VND. Lãi dự thu từ 08/04 đến 10/04:

\[
106.350.686 \times 12\% \times \frac{2}{365}
= 69.929,216\ldots \approx 69.929\text{ VND}
\]

Tổng lãi dự thu chưa đến hạn tại ngày 10/04:

\[
118.356 + 69.929 = 188.285\text{ VND}
\]

Khoản 188.285 VND được theo dõi riêng là lãi dự thu của kỳ tiếp theo. Nó chưa phải lãi quá hạn và không được cộng vào dư nợ gốc. RP-1004 được phân bổ vào gốc vì các khoản phí và lãi đến hạn đã được thanh toán; lãi dự thu chưa đến hạn không nằm trong waterfall thu nợ của case.

## 10. Tổng hợp số dư sau từng sự kiện

| Chỉ tiêu | Đầu ngày 08/04 | Sau phân bổ RP-0804 | Sau phân bổ RP-1004 |
|---|---:|---:|---:|
| Số dư CASA-490-01 | 30.000.000 | 12.500.000 | 7.000.000 |
| Dư nợ gốc L-49001 | 120.000.000 | 106.350.686 | 100.850.686 |
| Gốc quá hạn | 30.000.000 | 16.350.686 | 10.850.686 |
| Lãi đến hạn còn thiếu | 3.550.686 | 0 | 0 |
| Phí chậm trả còn thiếu | 300.000 | 0 | 0 |
| Tổng nghĩa vụ quá hạn | 33.850.686 | 16.350.686 | 10.850.686 |
| Lãi dự thu chưa đến hạn | 118.356 | 118.356 | 188.285 |
| Tiền trong tài khoản thu nợ chờ phân bổ sau khi hoàn tất | 0 | 0 | 0 |
| DPD theo nghĩa vụ gốc chưa trả cũ nhất | 62 ngày tại 08/04 trước thu nợ | 34 ngày | 36 ngày |

DPD đầu ngày 08/04 trước lần thu thứ nhất tính từ kỳ gốc đầu tiên đến hạn 05/02. Sau RP-0804, kỳ 1 đã được thanh toán hết, kỳ gốc chưa trả cũ nhất chuyển sang ngày 05/03 nên DPD là 34 ngày. Sau RP-1004, kỳ 2 vẫn còn 850.686 VND gốc chưa trả nên DPD tiếp tục tăng lên 36 ngày; không chuyển sang ngày 05/04.

Tại ngày 10/04, dư nợ gốc 100.850.686 VND gồm:

- Gốc quá hạn 10.850.686 VND.
- Gốc chưa đến hạn của chín kỳ còn lại 90.000.000 VND.

Lãi dự thu 188.285 VND được theo dõi riêng, không cộng vào gốc. Lãi kỳ tiếp theo tiếp tục thay đổi theo dư nợ thực tế và ngày giá trị của các khoản thu.

## 11. Bút toán minh họa

Các tài khoản dưới đây thể hiện bản chất nghiệp vụ. Giả định lãi và phí phải thu đã được ghi nhận trước khi thu nợ; tài khoản thu nợ chờ phân bổ được dùng làm tài khoản clearing tạm thời. Số hiệu và tài khoản cụ thể phải theo hệ thống kế toán của ngân hàng.

### 11.1. Nhận RP-0804 từ CASA

Khi ghi Nợ CASA và chuyển tiền vào tài khoản thu nợ chờ phân bổ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán CASA-490-01 | 17.500.000 |  |
| Tài khoản thu nợ chờ phân bổ |  | 17.500.000 |

### 11.2. Phân bổ RP-0804

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tài khoản thu nợ chờ phân bổ | 17.500.000 |  |
| Phải thu phí chậm trả |  | 300.000 |
| Lãi phải thu khoản vay |  | 3.550.686 |
| Cho vay khách hàng – dư nợ gốc |  | 13.649.314 |

Tổng Có bằng tổng Nợ. Phần giảm dư nợ gốc chỉ là 13.649.314 VND.

### 11.3. Nhận và phân bổ RP-1004

Khi nhận tiền:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tiền gửi thanh toán CASA-490-01 | 5.500.000 |  |
| Tài khoản thu nợ chờ phân bổ |  | 5.500.000 |

Khi phân bổ:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Tài khoản thu nợ chờ phân bổ | 5.500.000 |  |
| Cho vay khách hàng – dư nợ gốc |  | 5.500.000 |

Sau khi phân bổ, tài khoản thu nợ chờ phân bổ của hai khoản RP-0804 và RP-1004 đều về 0.

### 11.4. Lãi dự thu chưa đến hạn

Nếu ngân hàng ghi nhận lãi dự thu hàng ngày, bút toán minh họa là:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Lãi phải thu khoản vay | 118.356 |  |
| Thu nhập lãi cho vay |  | 118.356 |

và phần lãi phát sinh tiếp theo:

| Tài khoản kế toán minh họa | Nợ | Có |
|---|---:|---:|
| Lãi phải thu khoản vay | 69.929 |  |
| Thu nhập lãi cho vay |  | 69.929 |

Khi thu khoản lãi này ở kỳ sau, ghi giảm lãi phải thu; không ghi nhận lại thu nhập lãi đã trích trước. Nếu chính sách kế toán ghi nhận theo cách khác, phải dùng tài khoản đối ứng phù hợp và tránh ghi nhận doanh thu hai lần.

## 12. Phân biệt tiền đã thu và tiền đã phân bổ

Một khoản thanh toán có thể trải qua các trạng thái:

| Trạng thái | Ý nghĩa | Tác động đến CASA | Tác động đến khoản vay |
|---|---|---|---|
| Instruction received | Ngân hàng nhận chỉ thị thu nợ. | Chưa giảm nếu chưa ghi Nợ. | Chưa giảm nghĩa vụ. |
| Debit committed | CASA đã bị ghi Nợ. | Giảm theo số tiền thu. | Chưa chắc dư nợ đã giảm; tiền có thể đang ở clearing. |
| Received in suspense | Tiền đã vào tài khoản thu nợ chờ phân bổ. | Đã giảm. | Dư nợ gốc/lãi/phí trên subledger chưa đổi cho đến khi phân bổ. |
| Allocated | Tiền đã được phân bổ vào phí, lãi và gốc. | Không đổi thêm. | Các cấu phần nghĩa vụ giảm đúng phần được phân bổ. |
| Partially allocated | Một phần đã phân bổ, phần còn lại vẫn chờ. | Đã giảm theo tiền thu. | Chỉ cấu phần đã phân bổ được cập nhật. |
| Reversed/returned | Khoản thu bị đảo hoặc tiền bị trả lại hợp lệ. | Có thể được ghi Có lại theo bút toán return. | Phải phục hồi đúng cấu phần đã giảm và cập nhật lại quá hạn. |

Nếu tiền nằm trong tài khoản thu nợ chờ phân bổ qua thời điểm chốt ngày, báo cáo phải hiển thị số tiền chưa phân bổ, mã giao dịch, tuổi tồn và người xử lý. Không coi khoản clearing là khoản gốc đã trả hoặc lãi đã tất toán khi subledger chưa ghi nhận.

## 13. Retry và hai khoản trả hợp lệ

### 13.1. Retry của cùng chỉ thị RP-0804

Kênh gửi RP-0804 bị timeout sau khi ngân hàng đã ghi Nợ CASA 17.500.000 VND. Kênh gửi lại cùng instruction ID và idempotency key.

Đây là cùng một chỉ thị. Hệ thống phải trả lại kết quả lần thực hiện đã commit, không tạo debit thứ hai, không tăng số dư tài khoản thu nợ chờ phân bổ và không tạo khoản thanh toán thứ hai trên loan subledger.

### 13.2. Khoản trả RP-1004 độc lập

Ngày 10/04, khách hàng tạo RP-1004 trị giá 5.500.000 VND. RP-1004 có:

- Instruction ID khác RP-0804.
- Idempotency key riêng.
- Thời điểm và phê duyệt riêng.
- Số tiền và posting reference riêng.

Đây là khoản trả nợ hợp lệ thứ hai từ cùng CASA vào cùng khoản vay. Ngân hàng phải ghi Nợ thêm 5.500.000 VND và phân bổ theo số dư nghĩa vụ còn lại. Không được gộp RP-1004 vào retry RP-0804 chỉ vì cùng tài khoản nguồn và cùng khoản vay.

### 13.3. Quy tắc nhận diện

| Tiêu chí | Retry RP-0804 | Khoản trả độc lập RP-1004 |
|---|---|---|
| Instruction ID | Giống nhau | Khác nhau |
| Idempotency key | Giống nhau | Khác nhau |
| Sự kiện debit | Một lần commit | Một debit mới được phê duyệt |
| Số tiền | 17.500.000 VND của cùng chỉ thị | 5.500.000 VND của chỉ thị mới |
| Loan posting | Một lần phân bổ | Một lần phân bổ riêng |
| Xử lý | Trả lại kết quả gốc | Ghi nhận khoản trả mới |

Hai khoản trả riêng biệt có thể cùng ghi Nợ một tài khoản trong cùng ngày. Điều quyết định là căn cứ chỉ thị, ID, phê duyệt và nghĩa vụ thanh toán, không phải việc tài khoản nguồn giống nhau.

## 14. Ngoại lệ nghiệp vụ cần xử lý

### 14.1. Khoản trả nhỏ hơn tổng phí và lãi đến hạn

Nếu khách hàng chỉ nộp 2.000.000 VND khi phí và lãi đến hạn theo waterfall lớn hơn số này, toàn bộ khoản trả được phân bổ vào phí đến hạn trước, sau đó mới đến lãi. Không ghi giảm gốc khi chưa có phần tiền được phân bổ vào gốc.

### 14.2. Khoản trả đúng bằng phí và lãi

Nếu số tiền chỉ đủ trả phí 300.000 và lãi đến hạn 3.550.686 VND, dư nợ gốc không thay đổi. Khoản vay vẫn quá hạn nếu còn gốc đến hạn chưa trả.

### 14.3. Khoản trả vượt nghĩa vụ quá hạn

Nếu khoản trả lớn hơn toàn bộ phí, lãi và gốc quá hạn, phần dư chỉ được phân bổ vào kỳ hiện tại hoặc trả trước gốc khi hợp đồng, sản phẩm và chỉ thị khách hàng cho phép. Không tự động giảm gốc tương lai hoặc thay đổi lịch trả nợ.

### 14.4. Giao dịch thu nợ bị đảo sau phân bổ

Nếu RP-0804 bị trả lại hoặc phát hiện ghi Nợ sai sau khi đã phân bổ, phải liên kết bút toán đảo với từng cấu phần đã ghi nhận: phí, lãi và gốc. Khi phục hồi gốc, dư nợ tăng lại đúng số đã giảm; phí/lãi phải thu được khôi phục đúng số; DPD và trạng thái quá hạn được tính lại theo ngày giá trị và quy tắc hợp đồng.

Không xóa bút toán thu nợ cũ và không ghi một khoản Có CASA mà bỏ qua việc phục hồi dư nợ trên loan subledger.

### 14.5. Số tiền nhận được nhưng không xác định được khoản vay

Nếu nội dung chuyển tiền thiếu loan ID hoặc khách hàng có nhiều khoản vay, đưa khoản tiền vào suspense/exception. Không tự phân bổ theo khoản vay có số tiền đến hạn gần nhất nếu chưa có căn cứ chỉ thị.

### 14.6. Khoản vay có nhiều đồng tiền

Không cộng khoản thu VND vào dư nợ ngoại tệ bằng phép so sánh trực tiếp. Cần xác định đồng tiền thanh toán, tỷ giá được chấp thuận, phí chuyển đổi và ngày giá trị trước khi phân bổ.

### 14.7. Khách hàng yêu cầu ưu tiên trả gốc

Nếu khách hàng yêu cầu bỏ qua phí/lãi để trả gốc, ngân hàng chỉ thực hiện nếu hợp đồng và chính sách cho phép thay đổi waterfall. Yêu cầu phải được phê duyệt và lưu căn cứ; nhân viên không được tự thay đổi thứ tự phân bổ.

## 15. Hồ sơ và dữ liệu phải lưu

| Nhóm dữ liệu | Trường cần lưu |
|---|---|
| Hợp đồng vay | loan_id, customer_id, principal, currency, disbursement_date, tenor, interest_rate, day_count_basis, repayment_method. |
| Lịch trả nợ | installment_id, due_date, principal_due, interest_due, fee_due, opening_balance, schedule_version. |
| Lãi | accrual_start, accrual_end, actual_days, principal_basis, rate, unrounded_amount, rounded_amount, value_date. |
| Phí | fee_id, installment_id, fee_type, fee_amount, grace_period, assessed_date, reason_code. |
| Chỉ thị thu nợ | instruction_id, idempotency_key, source_account, loan_id, amount, currency, maker, checker, approval_time. |
| Giao dịch tiền | payment_id, debit_posting_id, suspense_posting_id, received_time, value_date, status, channel_reference. |
| Phân bổ | allocation_id, payment_id, installment_id, fee_allocated, interest_allocated, principal_allocated, allocation_time. |
| Dư nợ | principal_before, principal_paid, principal_after, overdue_principal, overdue_interest, overdue_fee, DPD. |
| Bút toán | journal_id, journal_line_id, debit_account, credit_account, amount, currency, posting_date, value_date. |
| Audit trail | old_status, new_status, actor, timestamp, reason, approval_reference, source_evidence. |

Phải giữ được phiên bản hợp đồng/lịch trả nợ và quy tắc waterfall đã áp dụng. Nếu quy tắc phân bổ thay đổi, phải biết phiên bản nào có hiệu lực cho từng khoản thu; không áp dụng cấu hình mới hồi tố nếu không có căn cứ.

## 16. Đối soát cuối ngày

Cuối ngày, ngân hàng cần đối chiếu:

1. Tổng tiền ghi Nợ CASA để trả nợ.
2. Tổng tiền vào tài khoản thu nợ chờ phân bổ.
3. Tổng tiền đã phân bổ vào phí, lãi và gốc.
4. Tổng tiền còn treo trong suspense.
5. Tổng giảm dư nợ gốc trên loan subledger.
6. Tổng thu lãi và phí phải thu.
7. Số dư gốc, gốc quá hạn, lãi quá hạn, phí quá hạn và DPD.
8. Số giao dịch retry, duplicate và giao dịch bị đảo.

Với case này, sau cả hai lần phân bổ:

| Đối chiếu | Số tiền |
|---|---:|
| Tổng ghi Nợ CASA | 23.000.000 |
| Tổng phân bổ phí | 300.000 |
| Tổng phân bổ lãi đến hạn | 3.550.686 |
| Tổng phân bổ gốc | 19.149.314 |
| Tổng tiền còn trong suspense sau phân bổ | 0 |
| Dư nợ gốc còn lại | 100.850.686 |
| Gốc quá hạn còn lại | 10.850.686 |
| Lãi dự thu chưa đến hạn | 188.285 |
| Phí quá hạn còn lại | 0 |

Tổng phân bổ phải bằng tổng tiền đã thu. Tổng Nợ/Có từng bút toán phải cân bằng. Nếu tổng tiền CASA đã ghi Nợ nhưng tổng phân bổ nhỏ hơn, phần chênh phải nằm trong suspense với mã giao dịch và tuổi tồn, không được tự ghi giảm dư nợ gốc.

## 17. Yêu cầu khi tải giao dịch cao

Khi batch thu nợ xử lý hàng nghìn khoản thanh toán cùng lúc, ngân hàng phải bảo đảm:

- Mỗi payment ID chỉ có một lần debit được commit.
- Retry cùng instruction ID/idempotency key trả về kết quả gốc.
- Hai chỉ thị hợp lệ khác ID vẫn được ghi nhận thành hai khoản thu độc lập.
- Không phân bổ vượt số tiền thực nhận hoặc vượt số dư nghĩa vụ của cấu phần.
- Thứ tự waterfall và thứ tự kỳ đến hạn được áp dụng nhất quán.
- Cập nhật dư nợ gốc, lãi, phí và DPD phải nhất quán sau phân bổ.
- Giao dịch chờ phân bổ được hiển thị trong suspense và đối soát sau batch.

Mục tiêu hiệu năng nội bộ tham khảo ở tải thiết kế:

| Chỉ số | Mục tiêu |
|---|---:|
| Phản hồi trạng thái một khoản thu | p95 ≤ 2 giây; p99 ≤ 5 giây |
| Phân bổ batch 10.000 khoản thu | p95 ≤ 30 giây; p99 ≤ 90 giây |
| Đối soát suspense sau batch | p95 ≤ 60 giây; p99 ≤ 120 giây |

Đây là SLA nội bộ giả định để kiểm thử, không phải thời hạn pháp định. Không được đánh đổi tính đúng số dư lấy tốc độ xử lý. Nếu batch timeout, hệ thống phải cho phép chạy lại mà không ghi Nợ, phân bổ hoặc giảm gốc lần hai.

## 18. Yêu cầu người học

Hãy đóng vai BA phụ trách nghiệp vụ thu nợ và trả lời:

1. Xác định tổng phí, lãi và gốc đã đến hạn tại 08/04/2026 trước khi nhận RP-0804.
2. Kiểm tra ba số tiền lãi đến hạn từ dữ liệu Actual/365 và giải thích vì sao dư nợ thực tế vẫn là 120 triệu trong ba kỳ.
3. Áp dụng waterfall để phân bổ RP-0804 trị giá 17.500.000 VND. Nêu rõ phí, lãi và gốc được thu.
4. Xác định số gốc được trả ở kỳ 1, kỳ 2 và kỳ 3 sau RP-0804.
5. Tính gốc quá hạn, tổng quá hạn và dư nợ gốc còn lại sau lần thu thứ nhất.
6. Giải thích khoản lãi dự thu 118.356 VND từ 05/04 đến 08/04 có được phân bổ từ RP-0804 không.
7. Phân biệt trạng thái tại 10:02 và 10:05 ngày 08/04 đối với CASA, suspense và loan subledger.
8. Phân bổ RP-1004 trị giá 5.500.000 VND vào ngày 10/04 và xác định kỳ nào còn thiếu gốc.
9. Tính dư nợ gốc, gốc quá hạn, lãi dự thu chưa đến hạn và DPD sau RP-1004.
10. Phân biệt retry RP-0804 với khoản trả hợp lệ RP-1004. Nêu điều kiện để hệ thống không ghi Nợ trùng.
11. Liệt kê bút toán nhận tiền và phân bổ cho cả hai lần thu.
12. Xác định các báo cáo và trường dữ liệu cần có để đối soát cuối ngày.

## 19. Kết quả tự đối chiếu

Kết quả chính của case:

| Chỉ tiêu | Trước RP-0804 | Sau RP-0804 | Sau RP-1004 |
|---|---:|---:|---:|
| Tiền thu lũy kế | 0 | 17.500.000 | 23.000.000 |
| Phí đã phân bổ lũy kế | 0 | 300.000 | 300.000 |
| Lãi đến hạn đã phân bổ lũy kế | 0 | 3.550.686 | 3.550.686 |
| Gốc đã phân bổ lũy kế | 0 | 13.649.314 | 19.149.314 |
| Dư nợ gốc | 120.000.000 | 106.350.686 | 100.850.686 |
| Gốc quá hạn | 30.000.000 | 16.350.686 | 10.850.686 |
| Lãi đến hạn còn thiếu | 3.550.686 | 0 | 0 |
| Phí còn thiếu | 300.000 | 0 | 0 |
| CASA-490-01 | 30.000.000 | 12.500.000 | 7.000.000 |
| Lãi dự thu chưa đến hạn | 118.356 | 118.356 | 188.285 |
| DPD theo gốc quá hạn cũ nhất | 62 | 34 | 36 |

Kết quả không được hiểu là khách hàng đã tất toán khoản vay. Sau hai lần trả, khách hàng vẫn còn 10.850.686 VND gốc quá hạn và 100.850.686 VND dư nợ gốc tổng cộng. Lãi dự thu 188.285 VND được theo dõi riêng và chưa đến hạn tại ngày 10/04.

## 20. Tiêu chí nghiệm thu nghiệp vụ

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| LC-006-01 | Khoản vay L-49001 giải ngân 120 triệu, gốc đều 10 triệu/tháng, chưa có khoản trả trước 08/04. | Dư nợ gốc thực tế vẫn là 120 triệu trước khi phân bổ khoản thu. |
| LC-006-02 | Ba kỳ đến hạn 05/02, 05/03 và 05/04; không có khoản trả gốc trước đó. | Gốc đến hạn cộng dồn là 30 triệu. |
| LC-006-03 | Lãi Actual/365 trên 120 triệu trong các kỳ 31, 28, 31 ngày. | Lãi lần lượt 1.223.014; 1.104.658; 1.223.014 VND sau làm tròn; tổng 3.550.686 VND. |
| LC-006-04 | Mỗi kỳ đã qua 2 ngày ân hạn mà chưa trả. | Phí chậm trả 100.000 VND/kỳ; tổng phí 300.000 VND. |
| LC-006-05 | Tổng nghĩa vụ ba kỳ trước RP-0804. | 33.850.686 VND, gồm gốc 30 triệu, lãi 3.550.686 và phí 300.000. |
| LC-006-06 | RP-0804 thu 17.500.000 VND theo waterfall phí, lãi, gốc. | Phân bổ phí 300.000, lãi 3.550.686 và gốc 13.649.314 VND. |
| LC-006-07 | Phân bổ gốc RP-0804 theo tuổi kỳ đến hạn. | Trả đủ gốc kỳ 1 là 10 triệu; trả 3.649.314 ở kỳ 2; kỳ 3 chưa được trả gốc. |
| LC-006-08 | Sau RP-0804 được phân bổ. | Gốc kỳ 2 còn 6.350.686; kỳ 3 còn 10 triệu; tổng gốc quá hạn 16.350.686 VND. |
| LC-006-09 | Sau RP-0804 được phân bổ. | Dư nợ gốc tổng còn 106.350.686 VND. |
| LC-006-10 | Lãi từ 05/04 đến ngày giá trị 08/04. | Ghi nhận lãi dự thu chưa đến hạn 118.356 VND; không đưa vào waterfall RP-0804. |
| LC-006-11 | RP-0804 bị timeout sau khi debit đã commit và được gửi lại cùng instruction ID/idempotency key. | Chỉ một debit 17.500.000 VND; retry trả kết quả gốc, không ghi Nợ hoặc phân bổ lần hai. |
| LC-006-12 | Tại 10:02 ngày 08/04, tiền đã rời CASA nhưng chưa phân bổ. | CASA còn 12.500.000 VND; suspense có 17.500.000 VND; loan principal chưa giảm trên subledger. |
| LC-006-13 | RP-0804 được phân bổ lúc 10:05. | Suspense về 0; loan principal giảm đúng 13.649.314 VND; phí/lãi được tất toán đúng. |
| LC-006-14 | RP-1004 có instruction ID, idempotency key và phê duyệt riêng, số tiền 5.500.000 VND. | Ghi nhận là khoản trả hợp lệ thứ hai, không gộp vào retry RP-0804. |
| LC-006-15 | RP-1004 được phân bổ sau khi phí và lãi đến hạn đã được trả hết. | Toàn bộ 5.500.000 VND được phân bổ vào gốc quá hạn kỳ 2 cũ nhất. |
| LC-006-16 | Sau RP-1004. | Kỳ 2 còn 850.686 VND gốc; kỳ 3 còn 10 triệu; tổng gốc quá hạn 10.850.686 VND. |
| LC-006-17 | Sau RP-1004. | Dư nợ gốc tổng còn 100.850.686 VND; không cộng lãi dự thu vào gốc. |
| LC-006-18 | Lãi dự thu từ 08/04 đến 10/04 trên 106.350.686 VND. | Ghi nhận 69.929 VND; tổng lãi dự thu chưa đến hạn tại 10/04 là 188.285 VND. |
| LC-006-19 | Kỳ 2 còn 850.686 VND gốc chưa trả, ngày đến hạn 05/03, snapshot 10/04. | DPD là 36 ngày theo quy ước case; khoản vay vẫn quá hạn. |
| LC-006-20 | Tổng tiền thu RP-0804 và RP-1004. | CASA giảm tổng 23 triệu; số dư CASA còn 7 triệu nếu không có biến động khác. |
| LC-006-21 | Payment đã debit CASA và đang ở suspense. | Không giảm dư nợ gốc trên loan subledger trước khi allocation posting hoàn tất. |
| LC-006-22 | Một khoản trả nhỏ hơn tổng phí và lãi đến hạn. | Phân bổ theo thứ tự ưu tiên; không ghi giảm gốc nếu chưa có phần tiền tới cấu phần gốc. |
| LC-006-23 | Khoản thu vượt toàn bộ nghĩa vụ quá hạn. | Chỉ phân bổ phần dư theo chỉ thị trả trước và chính sách; không tự giảm gốc kỳ tương lai. |
| LC-006-24 | Khoản thu đã phân bổ sau đó bị return/reversal hợp lệ. | Tạo bút toán đảo liên kết từng cấu phần; phục hồi gốc/lãi/phí và tính lại DPD theo ngày giá trị. |
| LC-006-25 | Batch thu nợ 10.000 giao dịch có retry và hai khoản trả riêng hợp lệ. | Đạt SLA p95/p99 nội bộ, không duplicate debit/allocation; mọi khoản suspense được đối soát. |
| LC-006-26 | Kiểm tra cuối ngày L-49001. | Tổng tiền thu 23 triệu = phí 300.000 + lãi đến hạn 3.550.686 + gốc 19.149.314; dư nợ gốc 100.850.686; suspense bằng 0. |

## 21. Thuật ngữ nghiệp vụ

- **Installment/kỳ trả nợ:** nghĩa vụ gốc, lãi và phí đến hạn theo lịch.
- **Principal due/gốc đến hạn:** phần gốc khách hàng phải trả tại một kỳ.
- **Interest due/lãi đến hạn:** tiền lãi đã đến hạn theo hợp đồng.
- **Accrued interest/lãi dự thu:** lãi đã phát sinh nhưng chưa đến hạn thu.
- **Overdue principal/gốc quá hạn:** phần gốc đã đến hạn nhưng chưa được phân bổ thanh toán.
- **Late fee/phí chậm trả:** khoản phí phát sinh khi không thanh toán đúng hạn theo điều khoản.
- **Allocation waterfall/thứ tự phân bổ:** thứ tự dùng tiền thu để thanh toán phí, lãi và gốc.
- **Loan repayment suspense/tài khoản thu nợ chờ phân bổ:** tài khoản tạm giữ tiền đã thu nhưng chưa được phân bổ vào nghĩa vụ khoản vay.
- **DPD/Days Past Due:** số ngày quá hạn tính từ ngày đến hạn cũ nhất còn nghĩa vụ chưa thanh toán theo quy tắc sản phẩm.
- **Idempotency key:** khóa nhận diện các lần gửi lại cùng một chỉ thị.
- **Recovery/reversal:** quy trình thu hồi hoặc đảo giao dịch đã ghi nhận, có liên kết với bút toán gốc.

## 22. Nguyên tắc vận hành

Khoản trả thiếu phải được phân bổ theo đúng waterfall đã thỏa thuận và cấu hình cho sản phẩm. Chỉ phần được phân bổ vào gốc mới làm giảm dư nợ gốc; lãi dự thu chưa đến hạn, phí và tiền đang chờ phân bổ phải được theo dõi riêng. Sau mỗi lần thu, ngân hàng phải cập nhật đúng số dư gốc, nghĩa vụ quá hạn, DPD, CASA, suspense và bút toán. Retry cùng một chỉ thị chỉ tạo một lần thu; khoản trả thứ hai có chỉ thị và phê duyệt riêng vẫn là giao dịch hợp lệ. Đối soát cuối ngày phải chứng minh tổng tiền đã thu bằng tổng phí, lãi, gốc đã phân bổ cộng số còn treo.
