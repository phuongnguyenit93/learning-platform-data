# Hoàn tác khoản thu và khôi phục nghĩa vụ tương ứng

Khi ngân hàng đã thu nợ và phân bổ tiền vào gốc, lãi, lãi quá hạn hoặc phí, một giao dịch trả lại, bị thu hồi hoặc được xác nhận hạch toán sai có thể yêu cầu hoàn tác khoản thu. Hoàn tác phải khôi phục đúng những nghĩa vụ đã được tất toán bởi giao dịch gốc, theo đúng số tiền và ngày giá trị có căn cứ. Ngân hàng không được xóa lịch sử thu nợ, khôi phục toàn bộ khoản vay một cách máy móc hoặc đảo một khoản thu chỉ vì khách hàng yêu cầu tra soát.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Thu nợ và phân bổ**. Nội dung tập trung vào cách hoàn tác một khoản thu đã phân bổ, khôi phục dư nợ gốc, lãi, phí và trạng thái quá hạn; xử lý khoản thu bị trả lại toàn bộ/một phần, thu trùng, thu nhầm khoản vay, hoàn tiền hợp lệ và điều chỉnh ngày giá trị. Bài sử dụng hồ sơ khoản vay, dòng tiền và bút toán để phân biệt một lệnh thu bị gửi lại với hai khoản thu độc lập hợp lệ. Khi xử lý tải cao, cần bảo đảm một khoản thu chỉ được đảo đúng một lần, dư nợ và lãi được tính lại theo ngày có hiệu lực, đồng thời các khoản chưa rõ kết quả phải được tra cứu và đối soát trước khi tạo hiệu ứng tài chính mới.

## 1. Hoàn tác khoản thu là gì?

Thu nợ là việc ngân hàng nhận tiền và phân bổ số tiền đó vào các nghĩa vụ của khách hàng theo hợp đồng và chính sách thu nợ. Một khoản thu có thể được phân bổ vào:

- Gốc đến hạn hoặc gốc trả trước hạn.
- Lãi trong hạn đã đến hạn.
- Lãi quá hạn/lãi chậm trả.
- Phí đến hạn và các khoản phải thu hợp lệ khác.

Khi khoản tiền thu bị trả lại hoặc giao dịch gốc được xác định không hợp lệ, ngân hàng phải ghi nhận một giao dịch hoàn tác có tham chiếu đến khoản thu gốc. Kết quả là các nghĩa vụ đã được tất toán bởi khoản thu đó được khôi phục tương ứng.

**Hoàn tác khoản thu** không phải là xóa bút toán cũ. Ngân hàng giữ nguyên lịch sử giao dịch ban đầu, tạo bút toán bù trừ/đảo có mã riêng và liên kết hai giao dịch. Nhờ đó có thể truy vết:

1. Tiền đã vào từ nguồn nào và theo mã tham chiếu nào.
2. Khoản thu gốc được phân bổ vào từng nghĩa vụ ra sao.
3. Vì sao phải hoàn tác và bằng chứng nào xác nhận việc trả lại/ghi sai.
4. Phần nghĩa vụ nào được khôi phục và từ ngày nào.
5. Ai lập, ai duyệt và bút toán nào đã thực hiện việc khôi phục.

Không phải mọi khoản tiền chuyển ngược cho khách hàng đều là hoàn tác khoản thu. Cần phân biệt khoản thu gốc không còn hiệu lực, khoản hoàn tiền hợp lệ, khoản thu thừa và khoản điều chỉnh do ngân hàng ghi sai.

## 2. Phân biệt các nghiệp vụ thường bị gọi chung là hoàn tiền

| Nghiệp vụ | Bản chất | Tác động đến nghĩa vụ khoản vay |
|---|---|---|
| Hoàn tác khoản thu (reversal) | Khoản thu gốc bị trả lại, thu hồi hoặc hạch toán sai cần đảo hiệu ứng | Khôi phục đúng phần gốc/lãi/phí đã được khoản thu gốc tất toán |
| Trả lại giao dịch thanh toán (return) | Ngân hàng gửi/nhận nhận được kết quả trả lại tiền theo tuyến thanh toán | Khôi phục nghĩa vụ theo số tiền và ngày giá trị hoàn trả có hiệu lực |
| Thu hồi giao dịch (recall) | Yêu cầu thu hồi đang được gửi đi hoặc xử lý | Chưa khôi phục nghĩa vụ chỉ vì đã gửi yêu cầu; chờ kết quả tài chính |
| Hoàn tiền cho khách hàng (refund) | Ngân hàng trả tiền do thu thừa, miễn/giảm phí, khiếu nại được chấp thuận hoặc chính sách khác | Không tự động khôi phục nợ gốc đã trả hợp lệ; chỉ điều chỉnh nghĩa vụ nếu quyết định nêu rõ |
| Đảo do hạch toán sai | Tiền đã được ghi nhận nhầm khoản vay, sai thành phần hoặc sai số tiền | Đảo dòng sai và ghi nhận lại đúng khoản; không tạo khoản thu hoặc dư nợ giả |
| Thu trùng | Cùng một nghĩa vụ bị thu/ghi nhận hai lần | Chỉ đảo phần thu trùng; giữ nguyên phần thu hợp lệ đầu tiên |
| Chargeback/tranh chấp | Giao dịch bị bên thanh toán khiếu nại hoặc yêu cầu hoàn trả | Phân biệt trạng thái tranh chấp với kết quả tiền đã bị thu hồi; không khôi phục nợ trước căn cứ phù hợp |

Ví dụ, khách hàng đã trả đúng 50 triệu và khoản thu được quyết toán hợp lệ. Sau đó ngân hàng phê duyệt hoàn lại 500.000 VND phí do áp sai biểu phí. Đây là hoàn phí; không khôi phục 50 triệu dư nợ gốc/lãi. Ngược lại, nếu 50 triệu chuyển đến bị ngân hàng gửi trả và tiền đã rời tài khoản quyết toán của ngân hàng cho vay, phải hoàn tác các dòng phân bổ tương ứng.

## 3. Trạng thái khoản thu và điều kiện được hoàn tác

Chỉ thực hiện hoàn tác khi xác định được trạng thái tài chính của khoản thu và lý do nghiệp vụ.

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Đã khởi tạo | Khách hàng hoặc kênh thu tạo yêu cầu | Chưa làm giảm nghĩa vụ |
| Đang chờ thanh toán | Đang chờ ngân hàng gửi/nhận hoặc hệ thống thanh toán | Chưa hoàn tác nghĩa vụ đã tất toán vì chưa có hiệu ứng cuối cùng |
| Đã nhận tiền, chưa phân bổ | Tiền đã được ghi nhận nhưng chưa phân bổ vào khoản vay | Xử lý trả lại tiền/điều tra; chưa có các dòng nghĩa vụ đã tất toán để khôi phục |
| Đã phân bổ | Khoản thu đã làm giảm gốc/lãi/phí | Có thể cần hoàn tác khi có căn cứ |
| Đã quyết toán | Dòng tiền và khoản thu đã hoàn tất theo trạng thái thanh toán | Hoàn tác theo kết quả trả lại/thu hồi hoặc quyết định điều chỉnh được duyệt |
| Đang tra soát | Chưa rõ khoản tiền đã đến, bị trả lại hay bị ghi nhận trùng | Giữ ngoại lệ, truy vấn mã thanh toán và journal; không tự đảo |
| Có yêu cầu recall | Đã gửi yêu cầu thu hồi | Chờ kết quả; yêu cầu recall chưa phải là tiền hoàn |
| Đã trả lại một phần | Chỉ một phần số tiền của khoản thu gốc bị trả | Khôi phục phần phân bổ gắn với số tiền thực tế bị trả |
| Đã hoàn tác | Giao dịch đảo đã ghi nhận thành công | Chặn đảo lần hai cùng phạm vi |
| Đã hoàn tiền | Ngân hàng đã trả tiền theo quyết định refund | Cập nhật khoản phải trả/chi tiền; xử lý nghĩa vụ theo quyết định riêng |

### Điều kiện tối thiểu

- Xác định được khoản thu gốc và mã journal.
- Xác định được khoản thu đã phân bổ vào hợp đồng/khoản vay nào.
- Có trạng thái trả lại/thu hồi cuối cùng hoặc quyết định điều chỉnh có thẩm quyền.
- Xác định được số tiền thực tế bị trả và đồng tiền.
- Có ngày giá trị của khoản trả lại hoặc ngày hiệu lực điều chỉnh.
- Có bảng phân bổ gốc của khoản thu.
- Kiểm tra khoản thu đã bị hoàn tác một phần/toàn bộ trước đó chưa.
- Xác định người lập, người duyệt và căn cứ phê duyệt.

Nếu chỉ có email khiếu nại, yêu cầu tra soát hoặc thông báo “đang xử lý”, chưa đủ căn cứ khôi phục nghĩa vụ đã tất toán.

## 4. Phải giữ lại phân bổ gốc của khoản thu

Một khoản thu thường được chia thành nhiều dòng phân bổ. Khi hoàn tác, hệ thống phải dựa vào **phân bổ đã thực sự ghi nhận** của giao dịch gốc, không chạy lại thứ tự phân bổ hiện tại để tự suy ra số tiền cần khôi phục.

Lý do: biểu phí, thứ tự thu nợ, tình trạng quá hạn hoặc số dư nghĩa vụ có thể đã thay đổi sau ngày thu. Chạy lại quy tắc mới có thể khôi phục sai thành phần.

### Ví dụ khoản thu 50.000.000 VND

Trước khi thu:

| Nghĩa vụ | Số dư trước thu |
|---|---:|
| Gốc đến hạn/chưa đến hạn theo lịch | 120.000.000 |
| Lãi trong hạn đến hạn | 15.000.000 |
| Lãi quá hạn | 3.000.000 |
| Phí phải thu | 2.000.000 |
| **Tổng** | **140.000.000** |

Theo thứ tự phân bổ được cấu hình cho hợp đồng, khoản thu 50 triệu được ghi nhận:

| Dòng phân bổ gốc | Số tiền đã thu |
|---|---:|
| Gốc | 30.000.000 |
| Lãi trong hạn | 15.000.000 |
| Lãi quá hạn | 3.000.000 |
| Phí | 2.000.000 |
| **Tổng** | **50.000.000** |

Sau thu, dư nợ gốc còn 90 triệu; lãi trong hạn, lãi quá hạn và phí trong ví dụ đã được tất toán. Nếu khoản thu 50 triệu bị trả lại toàn bộ, hệ thống khôi phục:

- Gốc tăng lại 30 triệu, thành 120 triệu.
- Lãi trong hạn phải thu tăng lại 15 triệu.
- Lãi quá hạn phải thu tăng lại 3 triệu.
- Phí phải thu tăng lại 2 triệu.

Không khôi phục 50 triệu vào gốc. Làm vậy sẽ tạo dư nợ gốc 140 triệu và sai cơ cấu nghĩa vụ.

### Các trường dữ liệu cần lưu trên từng dòng phân bổ

- Mã khoản thu và mã dòng phân bổ.
- Mã hợp đồng, khoản vay và kỳ trả nợ.
- Loại nghĩa vụ: gốc, lãi trong hạn, lãi quá hạn, phí hoặc loại khác.
- Số tiền, đồng tiền, tỷ giá nếu có.
- Ngày đến hạn/ngày giá trị và số dư trước/sau phân bổ.
- Tài khoản kế toán đối ứng và mã journal.
- Trạng thái đã thu, đã đảo một phần hay đã đảo hết.
- Mã giao dịch đảo và số tiền đã khôi phục.

## 5. Hoàn tác toàn bộ khoản thu

Hoàn tác toàn bộ được áp dụng khi toàn bộ khoản thu gốc bị trả lại hoặc toàn bộ giao dịch gốc phải bị đảo theo quyết định hợp lệ.

### Ví dụ

Khoản thu 50 triệu đã được phân bổ:

- Gốc: 30 triệu.
- Lãi trong hạn: 15 triệu.
- Lãi quá hạn: 3 triệu.
- Phí: 2 triệu.

Ngân hàng nhận được khoản trả lại đủ 50 triệu và xác nhận tiền đã bị ghi Nợ khỏi tài khoản quyết toán. Hoàn tác phải đảo đủ bốn thành phần, khôi phục nghĩa vụ như trước khi thu, có xét các giao dịch khác đã phát sinh sau đó.

Không xóa trạng thái “đã thu” ban đầu. Giao dịch gốc vẫn tồn tại; trạng thái tổng hợp có thể chuyển thành “đã hoàn tác toàn bộ” và liên kết đến giao dịch đảo.

### Kết quả cần thể hiện

| Chỉ tiêu | Trước thu | Sau thu 50 triệu | Sau hoàn tác đủ 50 triệu |
|---|---:|---:|---:|
| Gốc | 120.000.000 | 90.000.000 | 120.000.000 |
| Lãi trong hạn | 15.000.000 | 0 | 15.000.000 |
| Lãi quá hạn | 3.000.000 | 0 | 3.000.000 |
| Phí | 2.000.000 | 0 | 2.000.000 |
| Tổng nghĩa vụ minh họa | 140.000.000 | 90.000.000 | 140.000.000 |

Bảng trên giả định không có lãi mới, phí mới, khoản thu khác hoặc điều chỉnh giữa các thời điểm. Trong thực tế phải tính lại các khoản phát sinh theo ngày hiệu lực hoàn tác.

## 6. Hoàn tác một phần khoản thu

Khoản trả lại có thể thấp hơn số tiền đã thu, chẳng hạn ngân hàng nhận trả lại một phần, chỉ một phần chuyển tiền bị thu hồi hoặc khoản điều chỉnh chỉ ảnh hưởng một dòng phân bổ.

Ngân hàng phải xác định phần tiền bị trả tương ứng với dòng phân bổ nào. Căn cứ có thể là thông điệp trả lại, xác nhận ngân hàng đối tác, kết quả tra soát hoặc quy tắc phân bổ một phần đã được phê duyệt.

### Ví dụ hoàn lại 10.000.000 VND

Từ khoản thu ban đầu 50 triệu, ngân hàng nhận trả lại 10 triệu. Hồ sơ xác nhận phần trả lại gồm 8 triệu gốc và 2 triệu lãi trong hạn:

| Thành phần | Phân bổ ban đầu | Đã hoàn tác lần này | Còn hiệu lực sau hoàn tác |
|---|---:|---:|---:|
| Gốc | 30.000.000 | 8.000.000 | 22.000.000 |
| Lãi trong hạn | 15.000.000 | 2.000.000 | 13.000.000 |
| Lãi quá hạn | 3.000.000 | 0 | 3.000.000 |
| Phí | 2.000.000 | 0 | 2.000.000 |
| **Tổng** | **50.000.000** | **10.000.000** | **40.000.000** |

Sau hoàn tác một phần, gốc tăng lại 8 triệu; lãi trong hạn tăng lại 2 triệu. Không đảo lãi quá hạn hoặc phí vì hai thành phần đó không thuộc phần trả lại theo hồ sơ.

### Nếu không xác định được thành phần bị trả

Không tự chọn gốc hay lãi để khôi phục chỉ dựa trên tổng số tiền. Cần:

1. Tra cứu mã giao dịch gốc và các dòng phân bổ.
2. Kiểm tra thông điệp trả lại có chỉ rõ giao dịch/thành phần không.
3. Áp dụng quy tắc hoàn tác một phần đã được ngân hàng phê duyệt.
4. Nếu quy tắc không đủ rõ, giữ khoản tiền ở trạng thái chờ xử lý và yêu cầu xác minh.

Quy tắc có thể yêu cầu hoàn tác theo tỷ lệ, theo thứ tự ngược của waterfall hoặc theo các dòng được xác nhận. Đây là lựa chọn chính sách phải được quy định trước; không được tùy tiện thay đổi theo từng giao dịch.

## 7. Hoàn tác khoản thu đã phân bổ cho nhiều kỳ hoặc nhiều khoản vay

Một khoản thu có thể được phân bổ cho nhiều kỳ trả nợ hoặc nhiều hợp đồng theo chỉ thị của khách hàng và quy tắc thu nợ. Khi bị trả lại, phải khôi phục đúng từng dòng đã sử dụng.

### Ví dụ một khoản tiền trả hai khoản vay

Khách hàng chuyển 70.000.000 VND theo chỉ thị trả hai khoản vay:

| Khoản vay | Gốc | Lãi/phí | Tổng phân bổ |
|---|---:|---:|---:|
| LN-A | 30.000.000 | 10.000.000 | 40.000.000 |
| LN-B | 20.000.000 | 10.000.000 | 30.000.000 |
| **Tổng** | **50.000.000** | **20.000.000** | **70.000.000** |

Nếu toàn bộ 70 triệu bị trả lại, cả hai khoản vay phải khôi phục đúng phần gốc và lãi/phí đã được tất toán. Nếu chỉ 20 triệu thuộc dòng phân bổ của LN-B bị trả, không khôi phục khoản LN-A.

Không dùng CIF để khôi phục một số tiền chung rồi để người vận hành tự phân bổ lại. Phải giữ liên kết đến hợp đồng, kỳ trả nợ và dòng phân bổ gốc.

### Khi khoản vay đã chuyển trạng thái sau thu

Ví dụ khoản vay được đánh dấu “đã tất toán” sau khi nhận khoản thu cuối cùng, nhưng khoản thu sau đó bị trả lại. Khi hoàn tác:

- Trạng thái khoản vay phải được mở lại theo số dư nghĩa vụ còn tồn.
- Kỳ trả nợ được thanh toán bởi khoản thu gốc phải được khôi phục.
- Lịch thu nợ, ngày đến hạn và tình trạng quá hạn được tính lại theo quy tắc hợp đồng.
- Các lệnh đóng tài khoản, giải chấp hoặc hoàn trả tài sản bảo đảm đã phát sinh cần được xem xét riêng; không tự động đảo các hành động pháp lý đã hoàn tất nếu chưa có quyết định phù hợp.

## 8. Khôi phục gốc, lãi, phí và tình trạng quá hạn

Hoàn tác không chỉ làm tăng số dư phải thu. Nó còn có thể làm thay đổi số ngày quá hạn, lãi dự thu, lịch trả nợ và trạng thái khoản vay.

### Khôi phục dư nợ gốc

Nếu khoản thu ban đầu đã giảm gốc 30 triệu, hoàn tác phần gốc đó làm dư nợ gốc tăng lại 30 triệu. Việc tăng lại gốc phải gắn với ngày hiệu lực hoàn tác và ảnh hưởng đến cơ sở tính lãi.

### Khôi phục lãi trong hạn

Nếu khoản thu đã tất toán 15 triệu lãi trong hạn, hoàn tác làm tăng lại khoản lãi phải thu tương ứng. Cần xác định đó là lãi đã phát sinh đến kỳ, lãi đã đến hạn hay lãi đã chuyển trạng thái quá hạn.

### Khôi phục lãi quá hạn

Nếu khoản thu đã trả 3 triệu lãi quá hạn, hoàn tác phần này có thể làm khoản lãi quá hạn xuất hiện trở lại. Không tự tạo một khoản lãi phạt mới nếu nghĩa vụ cũ chỉ được khôi phục; phải tránh tính trùng cùng một khoảng thời gian.

### Khôi phục phí

Phí được khôi phục chỉ khi khoản thu gốc đã tất toán phí và việc trả lại/đảo giao dịch làm nghĩa vụ phí đó còn phải thu. Nếu ngân hàng hoàn phí theo quyết định miễn/giảm phí thì không khôi phục khoản phí vào dư nợ.

### Tình trạng quá hạn và số ngày quá hạn

Khi khoản thu bị trả lại, cần xác định:

- Kỳ trả nợ nào được khoản thu gốc tất toán.
- Ngày đến hạn ban đầu của kỳ đó.
- Ngày giá trị khoản thu gốc.
- Ngày giá trị trả lại hoặc ngày hiệu lực đảo.
- Điều khoản quy định khoản thu bị trả lại được coi như chưa từng thanh toán từ ngày nào.
- Có khoản thu khác đã bù vào nghĩa vụ sau khoản thu gốc không.

Nếu theo hợp đồng khoản thu bị trả lại được coi như chưa từng thanh toán, kỳ nợ có thể trở lại quá hạn từ ngày đến hạn ban đầu. Nếu quy định áp dụng hiệu lực từ ngày trả lại, trạng thái quá hạn được tính theo mốc đó. Ngân hàng phải áp dụng đúng hợp đồng và quy định, không tùy tiện chọn ngày có lợi cho một bên.

## 9. Tác động đến lãi sau khi khôi phục dư nợ gốc

Khi hoàn tác phần gốc đã thu, số dư gốc tính lãi có thể tăng lại. Hệ thống phải tính lại lãi theo ngày hiệu lực đã xác định, đồng thời tránh tính lãi hai lần trên cùng một số dư.

### Ví dụ

Khoản thu đã giảm gốc 30.000.000 VND. Năm ngày sau, khoản tiền bị trả lại và hợp đồng/quy tắc thanh toán quy định phần gốc được khôi phục có hiệu lực từ ngày trả lại. Lãi suất giả định 12%/năm, Actual/365:

\[
30.000.000 \times 12\% \times \frac{5}{365}
\approx 49.315\text{ VND}
\]

Khoản lãi minh họa cho 5 ngày trên phần gốc được khôi phục khoảng 49.315 VND. Nếu hợp đồng quy định khoản thu bị trả lại có hiệu lực hồi tố từ ngày thu ban đầu, cách tính sẽ khác. Cần lưu rõ mốc ngày dùng để khôi phục gốc và mốc bắt đầu tính lãi.

### Không tính lãi hồi tố theo phỏng đoán

Ngày thông báo trả lại, ngày tiền thực sự bị trừ khỏi ngân hàng cho vay và ngày giá trị trả lại có thể khác nhau. Hệ thống phải lưu đủ các mốc và chọn ngày có hiệu lực theo quy tắc. Không dùng ngày nhận điện trả lại để thay cho ngày giá trị nếu thông điệp thanh toán xác nhận ngày khác.

## 10. Bút toán kế toán khi hoàn tác khoản thu

Bút toán phải đảo đúng các tài khoản đã được ghi nhận trong giao dịch thu gốc. Tên tài khoản và cách hạch toán phụ thuộc sơ đồ tài khoản của ngân hàng; các bảng dưới đây là ví dụ nguyên tắc.

### Bút toán thu nợ ban đầu

Khoản thu 50.000.000 VND được phân bổ: gốc 30 triệu, lãi trong hạn 15 triệu, lãi quá hạn 3 triệu và phí 2 triệu. Giả sử các khoản phải thu đã được ghi nhận trước đó:

| Journal gốc | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REC-001 | Tiền thanh toán/nostro | 50.000.000 |  |
| JRN-REC-001 | Phải thu gốc cho vay |  | 30.000.000 |
| JRN-REC-001 | Lãi phải thu trong hạn |  | 15.000.000 |
| JRN-REC-001 | Lãi quá hạn phải thu |  | 3.000.000 |
| JRN-REC-001 | Phí phải thu |  | 2.000.000 |
| **Tổng** |  | **50.000.000** | **50.000.000** |

### Bút toán đảo toàn bộ

Sau khi khoản trả lại 50 triệu đã được xác nhận và có hiệu lực:

| Journal đảo | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REV-001 | Phải thu gốc cho vay | 30.000.000 |  |
| JRN-REV-001 | Lãi phải thu trong hạn | 15.000.000 |  |
| JRN-REV-001 | Lãi quá hạn phải thu | 3.000.000 |  |
| JRN-REV-001 | Phí phải thu | 2.000.000 |  |
| JRN-REV-001 | Tiền thanh toán/nostro |  | 50.000.000 |
| **Tổng** |  | **50.000.000** | **50.000.000** |

Bút toán đảo có tham chiếu JRN-REC-001, mã giao dịch trả lại và mã khoản vay. Không xóa journal gốc.

### Nếu lãi/phí đã ghi thẳng vào thu nhập

Nếu khoản thu gốc được ghi Có trực tiếp vào tài khoản thu nhập thay vì tất toán tài khoản lãi/phí phải thu, bút toán đảo phải đảo đúng tài khoản đã ghi nhận ban đầu hoặc tài khoản điều chỉnh phù hợp theo chính sách kế toán. Không mặc định mọi khoản thu lãi đều có tài khoản “lãi phải thu” đối ứng.

### Bút toán đảo một phần

Nếu chỉ trả lại 10 triệu, gồm 8 triệu gốc và 2 triệu lãi trong hạn:

| Journal đảo một phần | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-REV-PART-001 | Phải thu gốc cho vay | 8.000.000 |  |
| JRN-REV-PART-001 | Lãi phải thu trong hạn | 2.000.000 |  |
| JRN-REV-PART-001 | Tiền thanh toán/nostro |  | 10.000.000 |
| **Tổng** |  | **10.000.000** | **10.000.000** |

Phần 40 triệu còn hiệu lực của khoản thu ban đầu không bị đảo. Trạng thái khoản thu tổng thể là “đã hoàn tác một phần”; phần còn lại vẫn được coi là đã thu nếu không có sự kiện khác.

## 11. Trả lại tiền nhưng không phải khôi phục khoản vay

Có các trường hợp ngân hàng phải trả tiền cho khách hàng nhưng không được khôi phục dư nợ đã thanh toán hợp lệ.

### Thu thừa

Khách hàng phải trả 50 triệu nhưng ngân hàng thu 55 triệu. Nếu 50 triệu đầu tiên được phân bổ hợp lệ và 5 triệu còn lại là tiền thu thừa chưa phân bổ:

- Giữ nguyên 50 triệu đã tất toán nghĩa vụ.
- Ghi nhận 5 triệu là khoản phải trả/tiền chờ hoàn khách hàng.
- Khi hoàn lại 5 triệu, không khôi phục dư nợ 50 triệu.

### Miễn hoặc giảm phí sau khi thu

Nếu ngân hàng phê duyệt hoàn lại 2 triệu phí do chương trình chăm sóc khách hàng, đây là điều chỉnh phí/hoàn phí. Không khôi phục gốc hoặc lãi đã thu đúng.

### Hủy một giao dịch chưa phân bổ

Nếu tiền đã vào tài khoản chờ nhưng chưa phân bổ vào khoản vay, ngân hàng có thể trả lại tiền theo quy trình mà không cần khôi phục nghĩa vụ khoản vay, vì chưa có dòng phân bổ làm giảm nghĩa vụ.

### Hoàn tiền theo thỏa thuận riêng

Nếu ngân hàng và khách hàng thống nhất hoàn tiền nhưng vẫn giữ nguyên lịch trả nợ hoặc điều chỉnh khoản vay bằng một quyết định riêng, phải ghi nhận đúng bản chất thỏa thuận. Không gọi đó là reversal của khoản thu nếu khoản thu ban đầu vẫn hợp lệ.

## 12. Thu trùng, hạch toán nhầm và cách khôi phục đúng

### Thu trùng cùng một nghĩa vụ

Khách hàng có nghĩa vụ 50 triệu. Do lỗi xử lý, hai khoản thu 50 triệu cùng được ghi nhận và cùng phân bổ vào khoản vay. Sau đối soát xác định khoản thứ hai là thu trùng:

- Giữ khoản thu đầu tiên hợp lệ.
- Hoàn tác khoản thu thứ hai.
- Khôi phục đúng các dòng gốc/lãi/phí mà khoản thu thứ hai đã làm giảm.
- Trả lại phần tiền thu trùng theo kết quả thanh toán và quy trình hoàn tiền.

Không đảo cả hai khoản thu khiến nghĩa vụ 50 triệu xuất hiện lại hai lần.

### Hạch toán nhầm sang khoản vay khác

Khách hàng chuyển tiền trả khoản LN-A nhưng giao dịch bị phân bổ nhầm sang LN-B:

1. Giữ nguyên chứng từ chuyển tiền và journal thu ban đầu.
2. Đảo các dòng phân bổ sai trên LN-B.
3. Khôi phục nghĩa vụ của LN-B đúng thành phần.
4. Ghi nhận khoản thu vào LN-A theo chỉ thị và ngày giá trị hợp lệ.
5. Đối chiếu lại dư nợ, lãi và tình trạng quá hạn của cả hai khoản vay.

Không sửa trực tiếp mã khoản vay trên journal cũ hoặc chuyển số dư giữa hai khoản mà không có bút toán điều chỉnh.

### Sai thành phần phân bổ

Nếu 10 triệu lẽ ra trả gốc nhưng bị phân bổ vào lãi, cần đảo dòng phân bổ sai và ghi nhận lại đúng thành phần. Tổng tiền mặt không thay đổi nhưng dư nợ gốc, lãi phải thu và lãi tương lai thay đổi. Cần tính lại lãi từ ngày giá trị theo quy tắc.

## 13. Retry một lệnh thu và hai khoản thu độc lập

Đây là điểm quan trọng khi xử lý khoản thu qua chuyển khoản, trích nợ tự động, quầy hoặc kênh số.

### Một lệnh thu bị gửi lại

Khách hàng có lệnh PAY-001 trả 20.000.000 VND cho khoản vay LN-01. Ngân hàng đã nhận tiền và phân bổ thành công nhưng kênh bị timeout nên gửi lại cùng lệnh:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh thu | PAY-001 | PAY-001 |
| Khóa chống gửi trùng | IDEM-PAY-001 | IDEM-PAY-001 |
| Mã request | REQ-01 | REQ-02 |
| Mã tham chiếu thanh toán | BANK-REF-001 | BANK-REF-001 |
| Khoản vay | LN-01 | LN-01 |
| Số tiền | 20.000.000 VND | 20.000.000 VND |
| Journal thu | JRN-REC-101 | Trả trạng thái JRN-REC-101 |
| Tác động thêm đến nghĩa vụ | Một lần 20 triệu | 0 VND |

Retry cùng lệnh chỉ trả về trạng thái đã xử lý. Không tạo thêm journal thu, không giảm gốc/lãi lần hai và không làm khoản vay có số dư âm giả.

### Hai khoản thu hợp lệ độc lập

Khách hàng có hai khoản tiền riêng:

- PAY-001: 20.000.000 VND, tham chiếu thanh toán BANK-REF-001.
- PAY-002: 10.000.000 VND, tham chiếu thanh toán BANK-REF-002.

Hai khoản có chỉ thị/nguồn tiền và mã nghiệp vụ riêng. Nếu đều hợp lệ:

| Chỉ tiêu | Trước thu | Sau PAY-001 | Sau PAY-002 |
|---|---:|---:|---:|
| Nghĩa vụ được thanh toán | 40.000.000 | 20.000.000 | 10.000.000 |
| Tiền đã thu lũy kế | 0 | 20.000.000 | 30.000.000 |

Hai khoản thu phải được ghi nhận riêng, kể cả khi cùng người trả, cùng khoản vay hoặc cùng ngày. Không gộp hoặc bỏ khoản thứ hai chỉ vì số tiền/tài khoản nguồn giống nhau.

### Dấu hiệu nhận diện

- Mã lệnh thu nghiệp vụ và khóa chống gửi trùng.
- Mã tham chiếu tài chính của ngân hàng gửi/nhận.
- Tài khoản trả tiền, chủ thể trả và ngày giá trị.
- Số tiền, đồng tiền và thông tin nội dung chuyển tiền.
- Khoản vay/kỳ trả nợ được chỉ định.
- Chứng từ trả nợ, ủy quyền trích nợ hoặc lịch thu tự động.
- Journal và các dòng phân bổ.

Mã request khác nhau không chứng minh hai khoản thu độc lập. Ngược lại, hai khoản thu có số tiền giống nhau cũng không chứng minh là retry. Phải xác định chúng đại diện cho một chỉ thị tài chính hay hai nghĩa vụ thanh toán riêng.

## 14. Khoản thu bị trả lại sau khi đã phân bổ

Khi khoản tiền đã được phân bổ và sau đó bị ngân hàng gửi trả, hệ thống phải xử lý theo trạng thái thanh toán cuối cùng.

### Các tình huống

| Tình huống | Tác động |
|---|---|
| Bị từ chối trước khi ghi nhận tiền | Không khôi phục nghĩa vụ vì chưa có hiệu ứng thu nợ |
| Tiền đã ghi Có tạm thời, chưa phân bổ | Xử lý khoản tiền chờ; chưa đảo các dòng nghĩa vụ |
| Tiền đã quyết toán và phân bổ, sau đó bị trả lại | Đảo dòng phân bổ tương ứng và khôi phục nghĩa vụ |
| Trả lại một phần | Đảo đúng số tiền/dòng nghĩa vụ được xác nhận |
| Chỉ có yêu cầu recall | Chờ kết quả; chưa đảo |
| Trả lại do sai tài khoản người gửi | Xác định khoản thu đã được ghi nhận cho khoản vay nào và đảo đúng khoản |
| Trả lại do tài khoản người trả không đủ tiền | Khôi phục nghĩa vụ theo số tiền thực tế bị thu hồi |

### Ngày hiệu lực của việc khôi phục

Ngày nhận thông báo trả lại có thể khác ngày giá trị của khoản trả lại. Cần phân biệt:

- Ngày ngân hàng nhận được thông báo.
- Ngày ngân hàng thực tế bị ghi Nợ khoản tiền đã nhận.
- Ngày giá trị của khoản trả lại.
- Ngày hợp đồng/quy tắc xác định khoản thu gốc mất hiệu lực.

Ngày khôi phục dư nợ và ngày bắt đầu tính lãi trên phần gốc khôi phục phải theo hợp đồng, quy tắc thanh toán và chứng từ. Nếu khoản thu bị coi như chưa từng có hiệu lực, có thể phải tính lại từ ngày giá trị khoản thu ban đầu; nếu nghĩa vụ chỉ được khôi phục từ ngày trả lại, áp dụng ngày đó. Không dùng một quy tắc chung cho mọi loại trả lại.

## 15. Thu nợ tự động, trích nợ định kỳ và lương chuyển khoản

Khoản thu có thể đến từ lệnh chuyển chủ động, trích nợ tự động, thu tại quầy, thu hộ hoặc nguồn tiền được chỉ định. Khi hoàn tác, phải xác định quyền trích nợ và nguồn tiền.

### Trích nợ tự động

- Kiểm tra ủy quyền còn hiệu lực tại ngày thu.
- Kiểm tra tài khoản nguồn và hạn mức/số dư tại thời điểm trích.
- Đối chiếu mã mandate, kỳ thu, số tiền và mã lệnh.
- Nếu ngân hàng nguồn trả lại giao dịch, khôi phục nghĩa vụ đã được phân bổ.
- Nếu khách hàng hủy ủy quyền sau khi khoản thu đã hoàn tất, không tự động đảo khoản thu cũ chỉ vì ủy quyền đã bị hủy về sau.

### Lương hoặc thu nhập chuyển vào

Nếu tiền lương được chuyển vào tài khoản và ngân hàng tự động thu nợ theo thỏa thuận, việc trả lại khoản tiền lương hoặc khiếu nại về quyền thu phải được xử lý theo căn cứ riêng. Không mặc định toàn bộ khoản lương là nguồn có thể thu nợ nếu có giới hạn pháp lý hoặc thỏa thuận bảo vệ.

### Thu tại quầy

Nếu biên lai thu tiền mặt đã được hạch toán và phân bổ, việc hoàn tác cần có biên bản kiểm quỹ/điều chỉnh và phê duyệt. Không xóa biên lai để cân quỹ; tạo chứng từ hoàn tác và đối chiếu tiền mặt thực tế.

## 16. Hoàn tác khoản thu bằng ngoại tệ

Nếu khoản vay và khoản thu cùng đồng tiền, hoàn tác có thể đảo theo số tiền danh nghĩa cùng đồng tiền. Nếu khác đồng tiền, cần giữ cả số tiền gốc, tỷ giá thu ban đầu, tỷ giá hoàn trả và chênh lệch tỷ giá.

### Ví dụ

Khoản vay bằng USD được thu 1.000 USD và quy đổi để thanh toán nghĩa vụ VND. Tại ngày thu, tỷ giá áp dụng là 25.000 VND/USD, tương đương 25.000.000 VND trước phí. Sau đó 1.000 USD bị trả lại khi tỷ giá là 25.200 VND/USD:

- Nghĩa vụ gốc/lãi bằng USD được khôi phục theo số tiền USD đã được thanh toán trước đó, nếu hợp đồng xác định nghĩa vụ bằng USD.
- Dòng tiền trả lại bằng VND tương đương 25.200.000 VND nếu ngân hàng nhận lại USD và quy đổi tại tỷ giá mới.
- Chênh lệch 200.000 VND là chênh lệch tỷ giá/chi phí theo chính sách kế toán, không tự cộng vào dư nợ gốc USD.

Nếu ngân hàng nhận lại đúng 1.000 USD, không khôi phục 1.008 USD chỉ vì giá trị VND tăng. Phải khôi phục nghĩa vụ bằng đồng tiền hợp đồng và ghi nhận chênh lệch riêng.

### Phí ngân hàng trung gian

Nếu khoản chuyển 1.000 USD bị trả lại nhưng ngân hàng trung gian khấu trừ 20 USD phí:

- Tiền thực nhận lại là 980 USD.
- Phần nghĩa vụ được khôi phục phải theo số tiền đã được thanh toán và quy tắc hợp đồng.
- Khoản phí 20 USD được hạch toán riêng theo thỏa thuận bên chịu phí.
- Không tự giảm dư nợ USD 20 chỉ vì tiền trả lại bị thiếu phí nếu nghĩa vụ thanh toán ban đầu đã được thực hiện đủ và phí thuộc khách hàng.

## 17. Hoàn tác sau khi đã chạy lãi cuối ngày hoặc chốt kỳ

Khoản thu có thể được hoàn tác sau khi hệ thống đã chạy tính lãi, tạo thông báo đến hạn hoặc chốt sổ. Khi đó phải tính lại các số dư phụ thuộc khoản thu.

Các nội dung cần rà soát:

- Dư nợ gốc từng ngày sau khi khôi phục.
- Lãi trong hạn, lãi quá hạn và lãi chậm trả.
- Số ngày quá hạn (DPD) theo mốc ngày có hiệu lực.
- Lịch trả nợ và số tiền đến hạn.
- Phí đã thu, miễn/giảm hoặc còn phải thu.
- Trạng thái khoản vay: đang trả nợ, quá hạn, đã tất toán hoặc đã đóng.
- Thông báo nhắc nợ và dữ liệu báo cáo đã gửi.

Nếu kỳ đã chốt, điều chỉnh phải có bút toán và dấu vết điều chỉnh kỳ. Không sửa trực tiếp báo cáo lịch sử đã phát hành mà không theo quy trình.

### Không tính trùng lãi

Khi gốc được khôi phục, hệ thống phải tính lãi tăng thêm trên phần gốc đó từ ngày hiệu lực. Nếu lãi đã được dự thu hoặc tính cho cùng khoảng thời gian, chỉ ghi nhận phần chênh lệch. Không cộng lại toàn bộ lãi của khoản vay như thể chưa từng có khoản thu nếu một phần nghĩa vụ vẫn được thanh toán hợp lệ.

## 18. Quyền phê duyệt và kiểm soát hoàn tác

Hoàn tác làm tăng lại nghĩa vụ của khách hàng và có thể thay đổi quá hạn, lãi, phí, báo cáo tín dụng và trạng thái khoản vay. Do đó, quyền thực hiện phải dựa trên nguyên nhân và giá trị giao dịch.

| Hành động | Kiểm soát cần có |
|---|---|
| Đảo khoản thu do ngân hàng gửi trả | Có thông điệp trả lại/settlement và đối chiếu khoản thu gốc |
| Đảo do hạch toán nhầm | Có chứng từ, lý do, khoản vay sai/đúng và người duyệt |
| Đảo khoản thu trùng | Chứng minh cùng một chỉ thị/nghĩa vụ đã bị thu hai lần |
| Đảo một phần | Xác định rõ số tiền và dòng phân bổ được khôi phục |
| Khôi phục ngày giá trị hồi tố | Có căn cứ, tính lại lãi và phê duyệt theo thẩm quyền |
| Miễn/giảm phí | Theo chính sách ưu đãi, không giả lập reversal khoản thu |
| Hoàn tiền cho khách hàng | Có quyết định refund và nguồn tiền hoàn |
| Mở lại khoản vay đã tất toán | Có kết quả hoàn tác và xác nhận trạng thái dư nợ |
| Điều chỉnh DPD/trạng thái quá hạn | Có quy tắc hợp đồng và dấu vết tính lại |
| Điều chỉnh báo cáo đã gửi | Theo quy trình báo cáo/đính chính có thẩm quyền |

Người lập không đồng thời tự duyệt ngoại lệ của chính mình nếu chính sách yêu cầu phân tách nhiệm vụ. Giao dịch giá trị lớn, đảo hồi tố hoặc mở lại khoản vay đã đóng có thể cần cấp phê duyệt cao hơn.

## 19. Đối soát khoản thu và khoản hoàn tác

Đối soát phải chứng minh tiền thực tế bị trả lại khớp với số nghĩa vụ được khôi phục và các bút toán đảo.

### Dữ liệu cần đối chiếu

1. Hợp đồng/khoản vay và lịch trả nợ.
2. Mã lệnh thu và mã tham chiếu thanh toán.
3. Tài khoản người trả, đồng tiền và số tiền ban đầu.
4. Journal thu gốc và các dòng phân bổ.
5. Số tiền đã được đảo trước đó.
6. Thông điệp return/recall/chargeback và trạng thái cuối.
7. Ngày nhận thông báo, ngày ghi sổ và ngày giá trị trả lại.
8. Sao kê nostro/tài khoản thanh toán và số tiền thực bị ghi Nợ.
9. Journal đảo và các dòng nghĩa vụ được khôi phục.
10. Dư nợ gốc, lãi, phí và tình trạng quá hạn trước/sau.
11. Bút toán dự thu/tính lãi lại.
12. Người lập, người duyệt và hồ sơ chứng minh.
13. Trạng thái hoàn tiền nếu có.
14. Các khoản thu khác phát sinh giữa ngày thu và ngày hoàn tác.

### Câu hỏi đối soát

- Khoản thu gốc đã thực sự quyết toán và phân bổ chưa?
- Tiền đã bị trả lại thực tế hay chỉ có yêu cầu recall/tra soát?
- Số tiền trả lại có khớp mã tham chiếu và đồng tiền gốc không?
- Đã hoàn tác một phần/toàn bộ bao nhiêu trước đó?
- Từng dòng gốc/lãi/phí được khôi phục có khớp phân bổ ban đầu không?
- Khoản thu có được phân bổ cho nhiều kỳ hoặc nhiều khoản vay không?
- Có khoản thu độc lập khác trong cùng ngày cần giữ nguyên không?
- Ngày hiệu lực khôi phục có đúng hợp đồng và chứng từ không?
- Lãi và DPD có được tính lại từ đúng mốc ngày không?
- Bút toán đảo có cân Nợ/Có và tham chiếu journal gốc không?
- Khoản vay đã tất toán có được mở lại đúng số dư không?
- Khoản hoàn tiền có bị nhầm thành hoàn tác nghĩa vụ không?
- Có giao dịch nào bị retry dẫn đến đảo hoặc thu trùng không?

### Công thức cầu nối nghĩa vụ

Với từng thành phần nghĩa vụ \(k\) (gốc, lãi trong hạn, lãi quá hạn, phí):

\[
\begin{aligned}
\text{Số dư cuối kỳ}_k ={}&
\text{Số dư đầu kỳ}_k\\
&+\text{Nghĩa vụ phát sinh}_k\\
&-\text{Khoản thu hợp lệ phân bổ}_k\\
&+\text{Khoản hoàn tác phân bổ}_k\\
&-\text{Miễn/giảm hợp lệ}_k
\end{aligned}
\]

Khoản thu hợp lệ phân bổ và khoản hoàn tác phải được theo dõi theo từng dòng. Không lấy tổng tiền vào/ra tài khoản thay cho phân bổ nghĩa vụ.

## 20. Tải cao, giao dịch đồng thời và kết quả chưa rõ

Khi nhiều khoản thu, hoàn tác và tính lãi chạy đồng thời, có thể phát sinh tình trạng cùng một dòng phân bổ bị đảo hai lần, khoản thu mới bị mất hoặc dư nợ không khớp.

### Độ trễ cần đo

- Thời gian nhận và xác minh thông điệp trả lại.
- Thời gian tra cứu journal gốc và các dòng phân bổ.
- Thời gian kiểm tra số tiền đã hoàn tác trước đó.
- Thời gian ghi bút toán đảo và cập nhật dư nợ.
- Thời gian tính lại lãi/DPD và lịch trả nợ.
- Thời gian đồng bộ trạng thái khoản vay đã tất toán/mở lại.
- Thời gian đối soát nostro, clearing và sổ chi tiết khoản vay.

SLA cần tách xử lý nội bộ với thời gian phụ thuộc ngân hàng đối tác. Ví dụ minh họa, sau khi có xác nhận trả lại cuối cùng, việc ghi nhận hoàn tác và cập nhật dư nợ nội bộ có thể đặt mục tiêu P95 không quá 2 giây, P99 không quá 5 giây ở tải mục tiêu. Đây là ngưỡng ví dụ; SLA thực tế do ngân hàng quy định.

### Hai sự kiện cùng tác động một khoản vay

Giả sử khoản vay LN-01 có gốc 100 triệu. Trong cùng thời điểm:

- PAY-101 là khoản thu hợp lệ 20 triệu.
- REV-100 là hoàn tác một khoản thu cũ, khôi phục 10 triệu gốc.

Nếu PAY-101 được ghi nhận trước, dư nợ giảm còn 80 triệu rồi REV-100 tăng lại thành 90 triệu. Nếu REV-100 được ghi nhận trước, dư nợ tăng lên 110 triệu rồi PAY-101 giảm còn 90 triệu. Kết quả cuối phải là 90 triệu trong cả hai trường hợp, đồng thời lãi và ngày giá trị phải được tính đúng theo từng sự kiện.

Không được để một giao dịch ghi đè số dư cũ khiến khoản thu mới hoặc khoản hoàn tác bị mất.

### Chống đảo trùng

- Mỗi yêu cầu hoàn tác có mã duy nhất và tham chiếu giao dịch gốc.
- Tổng số tiền đã đảo không vượt tổng số tiền đã phân bổ của khoản thu gốc.
- Không cho đảo lại cùng dòng phân bổ vượt phần chưa đảo.
- Nếu hai thông điệp return giống nhau được gửi lại, lần sau trả trạng thái hoàn tác đã xử lý.
- Hai khoản thu độc lập có mã thanh toán và phân bổ riêng thì hoàn tác riêng khi mỗi khoản có căn cứ.
- Khi chưa rõ trạng thái, giữ giao dịch ở hàng đợi tra soát và không tự tạo journal đảo mới.

### Giao dịch chưa rõ kết quả sau timeout

1. Giữ mã khoản thu gốc, mã return/recall và mã journal.
2. Tra cứu trạng thái settlement và sao kê tài khoản thanh toán.
3. Tra cứu trạng thái hoàn tác đã ghi nhận và số tiền đã đảo theo từng dòng.
4. Nếu đã hoàn tác, trả trạng thái gốc của giao dịch đảo; không ghi lần hai.
5. Nếu tiền chưa bị trả lại hoặc chưa có quyết định điều chỉnh, giữ ngoại lệ; không khôi phục nghĩa vụ.
6. Nếu chỉ một phần tiền bị trả, xác minh các dòng phân bổ tương ứng trước khi đảo.
7. Nếu có hai khoản thu độc lập, xử lý từng khoản theo mã và hồ sơ riêng.
8. Sau khi hoàn tác, đối chiếu lại gốc, lãi, phí, DPD và bút toán.

## 21. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| REV-REC-01 | Khoản thu mới khởi tạo/chưa nhận tiền | Không làm giảm nghĩa vụ và không cần khôi phục |
| REV-REC-02 | Tiền đã nhận nhưng chưa phân bổ | Trả lại/điều tra khoản tiền; không tạo dòng khôi phục gốc/lãi chưa từng giảm |
| REV-REC-03 | Khoản thu đã phân bổ và bị trả lại toàn bộ | Đảo đúng toàn bộ dòng phân bổ và khôi phục đúng nghĩa vụ |
| REV-REC-04 | Khoản thu bị trả lại một phần | Chỉ khôi phục số tiền và thành phần được xác nhận |
| REV-REC-05 | Phân bổ gồm gốc, lãi, lãi quá hạn và phí | Khôi phục từng thành phần theo journal gốc, không cộng toàn bộ vào gốc |
| REV-REC-06 | Khoản thu có nhiều dòng phân bổ | Giữ liên kết đến kỳ, khoản vay và dòng phân bổ gốc |
| REV-REC-07 | Một khoản thu phân bổ nhiều khoản vay | Hoàn tác đúng từng khoản vay và đúng phần bị trả |
| REV-REC-08 | Khoản thu đã tất toán khoản vay | Mở lại khoản vay theo nghĩa vụ thực sự được khôi phục |
| REV-REC-09 | Khoản thu làm giảm gốc trước đó | Khôi phục gốc và tính lại lãi từ ngày hiệu lực theo hợp đồng |
| REV-REC-10 | Khoản thu đã trả lãi quá hạn | Khôi phục đúng lãi quá hạn; không tạo khoản lãi phạt trùng |
| REV-REC-11 | Khoản thu đã trả phí | Chỉ khôi phục phí nếu khoản phí thực sự bị đảo, không áp dụng cho quyết định hoàn phí |
| REV-REC-12 | Chỉ có yêu cầu recall/tra soát | Chưa đảo nghĩa vụ cho đến khi có kết quả/căn cứ |
| REV-REC-13 | Khoản thu bị trả lại sau quyết toán | Ghi bút toán đảo có tham chiếu journal thu gốc |
| REV-REC-14 | Hoàn tiền thu thừa chưa phân bổ | Hoàn phần tiền thừa mà không khôi phục nghĩa vụ đã tất toán hợp lệ |
| REV-REC-15 | Hoàn phí theo quyết định | Ghi nhận hoàn phí riêng; không đảo khoản thu gốc |
| REV-REC-16 | Thu trùng cùng nghĩa vụ | Chỉ đảo khoản thu trùng; giữ khoản thu hợp lệ |
| REV-REC-17 | Hạch toán nhầm khoản vay | Đảo đúng khoản vay sai và ghi nhận lại khoản đúng có tham chiếu |
| REV-REC-18 | Sai thành phần phân bổ | Đảo dòng sai và ghi nhận dòng đúng; tổng tiền không bị nhân đôi |
| REV-REC-19 | Retry cùng lệnh thu | Chỉ có một hiệu ứng thu nợ và một bộ dòng phân bổ |
| REV-REC-20 | Hai khoản thu độc lập | Ghi nhận riêng; không gộp hoặc bỏ khoản thứ hai chỉ vì cùng khách hàng/khoản vay |
| REV-REC-21 | Thông điệp trả lại bị gửi lại | Chỉ hoàn tác một lần theo mã return/khóa chống trùng |
| REV-REC-22 | Khoản vay ngoại tệ | Khôi phục nghĩa vụ theo đồng tiền hợp đồng; chênh lệch tỷ giá hạch toán riêng |
| REV-REC-23 | Phí ngân hàng trung gian | Tách phí khỏi số tiền nghĩa vụ được khôi phục theo hợp đồng |
| REV-REC-24 | Ngày hiệu lực hoàn tác khác ngày nhận thông báo | Lưu các mốc và áp dụng đúng ngày giá trị/căn cứ |
| REV-REC-25 | Hoàn tác sau khi chạy lãi cuối ngày | Tính lại lãi và DPD, tránh ghi nhận trùng cùng khoảng thời gian |
| REV-REC-26 | Hoàn tác khoản thu đã chốt kỳ | Có bút toán điều chỉnh và dấu vết kỳ đã chốt |
| REV-REC-27 | Hai sự kiện thu và hoàn tác đồng thời | Kết quả số dư cuối đúng, không mất giao dịch và không ghi đè |
| REV-REC-28 | Tổng tiền hoàn tác vượt số tiền khoản thu gốc đã phân bổ | Từ chối hoặc đưa ngoại lệ; không cho số tiền đảo vượt phần chưa đảo |
| REV-REC-29 | Giao dịch timeout/chưa rõ | Tra cứu settlement/journal trước retry; có người phụ trách và thời hạn |
| REV-REC-30 | Đối soát cuối ngày | Tiền trả lại, journal đảo, dư nợ và phân bổ nghĩa vụ khớp hoặc có ngoại lệ |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — hoàn tác toàn bộ khoản thu nhiều thành phần**

- Khoản thu 50 triệu đã phân bổ: gốc 30 triệu, lãi trong hạn 15 triệu, lãi quá hạn 3 triệu, phí 2 triệu.
- Toàn bộ 50 triệu bị trả lại và đã có xác nhận tài chính.
- Kết quả đạt: khôi phục đúng 30 triệu gốc, 15 triệu lãi trong hạn, 3 triệu lãi quá hạn và 2 triệu phí; journal đảo cân 50 triệu.

**Tình huống 2 — hoàn tác một phần**

- Khoản thu gốc 50 triệu; phần trả lại 10 triệu được xác nhận gồm 8 triệu gốc và 2 triệu lãi trong hạn.
- Kết quả đạt: chỉ khôi phục 8 triệu gốc và 2 triệu lãi; 40 triệu còn lại vẫn là khoản thu có hiệu lực.

**Tình huống 3 — thu trùng**

- Hai lần ghi nhận 50 triệu cùng đại diện một chỉ thị trả nợ; lần đầu hợp lệ, lần thứ hai là thu trùng.
- Kết quả đạt: giữ lần đầu, chỉ đảo lần thứ hai và hoàn tiền thừa; nghĩa vụ không bị khôi phục hai lần.

**Tình huống 4 — retry cùng lệnh thu**

- PAY-001 trị giá 20 triệu đã được xử lý; kênh gửi lại PAY-001 do timeout.
- Kết quả đạt: lần gửi lại trả trạng thái gốc, không tạo thêm dòng thu và không cần hoàn tác.

**Tình huống 5 — hai khoản thu độc lập**

- PAY-001 là 20 triệu và PAY-002 là 10 triệu, có hai tham chiếu thanh toán riêng.
- Kết quả đạt: cả hai khoản được ghi nhận nếu hợp lệ; tổng tiền thu là 30 triệu.

**Tình huống 6 — khoản thu đã tất toán khoản vay**

- Khoản thu cuối cùng làm dư nợ về 0 và khoản vay chuyển trạng thái tất toán; sau đó khoản thu bị trả lại đủ.
- Kết quả đạt: khôi phục đúng các thành phần nghĩa vụ, mở lại khoản vay theo số dư thực tế và tính lại lãi/DPD theo ngày hiệu lực.

**Tình huống 7 — khoản thu ngoại tệ bị trả lại**

- Khoản vay USD được thanh toán bằng 1.000 USD; khoản trả lại cũng là 1.000 USD nhưng tỷ giá VND thay đổi.
- Kết quả đạt: khôi phục nghĩa vụ 1.000 USD theo hợp đồng; ghi nhận chênh lệch tỷ giá riêng, không tăng gốc USD do biến động tỷ giá.

## 22. Checklist rà soát hoàn tác khoản thu

Khi xử lý một khoản thu cần hoàn tác, xác nhận:

1. Khoản thu gốc có mã lệnh, mã thanh toán và journal nào?
2. Tiền đã được quyết toán và phân bổ vào khoản vay chưa?
3. Nguyên nhân là return, chargeback, thu trùng, hạch toán sai hay refund?
4. Có bằng chứng tài chính cuối cùng hoặc quyết định điều chỉnh có thẩm quyền không?
5. Khoản thu gốc đã được hoàn tác một phần/toàn bộ trước đó chưa?
6. Số tiền thực tế bị trả lại và đồng tiền là bao nhiêu?
7. Ngày nhận thông báo, ngày ghi sổ và ngày giá trị trả lại là ngày nào?
8. Khoản thu gốc đã phân bổ vào gốc, lãi trong hạn, lãi quá hạn và phí bao nhiêu?
9. Phần tiền bị trả tương ứng với dòng phân bổ nào?
10. Khoản thu có phân bổ cho nhiều kỳ hoặc nhiều khoản vay không?
11. Có khoản thu độc lập khác cần giữ nguyên không?
12. Dư nợ gốc và các khoản phải thu sau hoàn tác là bao nhiêu?
13. Lãi và DPD phải tính lại từ ngày hiệu lực nào?
14. Khoản vay đã tất toán/đóng có cần mở lại không?
15. Bút toán đảo có cân Nợ/Có và tham chiếu journal gốc không?
16. Khoản hoàn tiền có bị nhầm thành hoàn tác nghĩa vụ không?
17. Retry cùng lệnh đã được nhận diện và chặn hiệu ứng lần hai chưa?
18. Hai khoản thu hợp lệ độc lập có được giữ riêng không?
19. Người lập, người duyệt và căn cứ hoàn tác đã đầy đủ chưa?
20. Đối soát tiền trả lại, sổ cái, dư nợ và lịch trả nợ đã khớp chưa?

Hoàn tác khoản thu đúng khi ngân hàng **đảo đúng giao dịch gốc, khôi phục đúng từng thành phần nghĩa vụ và đúng ngày hiệu lực, giữ nguyên các khoản thu độc lập hợp lệ, đồng thời tính lại lãi và trạng thái quá hạn có căn cứ**. Một lệnh thu bị gửi lại không tạo thêm khoản thu hoặc lần hoàn tác; hai khoản thu độc lập phải được ghi nhận và xử lý riêng theo chứng từ.
