# Giới hạn suy luận khi dùng pairwise thay toàn bộ tổ hợp

Một chức năng có nhiều tham số thường tạo ra số lượng tổ hợp rất lớn. Ví dụ, nếu một biểu mẫu có sáu tham số và mỗi tham số nhận ba giá trị, kiểm thử toàn bộ cần \(3^6 = 729\) tổ hợp. Kỹ thuật **pairwise testing (kiểm thử bao phủ từng cặp)** giảm số trường hợp bằng cách chọn một tập test sao cho mọi cặp giá trị có thể có giữa hai tham số đều xuất hiện ít nhất một lần.

Pairwise có thể giảm đáng kể chi phí chuẩn bị và thực thi test, đồng thời phát hiện nhiều lỗi do tương tác giữa hai tham số. Tuy nhiên, việc mọi cặp đều đã xuất hiện không chứng minh rằng mọi tổ hợp ba, bốn hoặc nhiều tham số đều đúng. Một lỗi chỉ xuất hiện khi ba điều kiện cùng thỏa mãn có thể không được phát hiện, dù báo cáo pairwise coverage đạt 100%.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, cần hiểu đúng giới hạn này để chọn pairwise như một kỹ thuật giảm tổ hợp có kiểm soát. Người thiết kế phải xác định tham số, miền giá trị, ràng buộc hợp lệ, mức tương tác cần kiểm tra và rủi ro của các tổ hợp nhiều chiều. Pairwise nên được kết hợp với phân lớp tương đương, giá trị biên, bảng quyết định, kiểm thử trạng thái và các test chuyên biệt theo rủi ro để tạo độ bao phủ có ý nghĩa.

## 1. Pairwise testing là gì?

Pairwise testing là một kỹ thuật kiểm thử tổ hợp (combinatorial testing). Với mỗi cặp tham số, tập test được chọn sao cho mọi cặp giá trị khả thi giữa hai tham số đó xuất hiện ít nhất một lần.

Ví dụ, một chức năng tìm kiếm có ba tham số:

- Loại tài khoản: PERSONAL hoặc BUSINESS.
- Kênh truy cập: WEB hoặc MOBILE.
- Ngôn ngữ: VI hoặc EN.

Nếu kiểm thử toàn bộ, số tổ hợp là:

\[
2 \times 2 \times 2 = 8
\]

Một tập pairwise có thể chỉ cần bốn test:

| Test | Loại tài khoản | Kênh truy cập | Ngôn ngữ |
|---|---|---|---|
| TC-01 | PERSONAL | WEB | VI |
| TC-02 | PERSONAL | MOBILE | EN |
| TC-03 | BUSINESS | WEB | EN |
| TC-04 | BUSINESS | MOBILE | VI |

Trong tập này, mỗi cặp giá trị giữa hai tham số đều xuất hiện:

- PERSONAL và BUSINESS đều được kết hợp với WEB và MOBILE.
- PERSONAL và BUSINESS đều được kết hợp với VI và EN.
- WEB và MOBILE đều được kết hợp với VI và EN.

Tập bốn test này bao phủ tất cả cặp giá trị của ba tham số nhị phân. Nó không bao phủ cả tám tổ hợp hoàn chỉnh.

### 1.1. Pairwise bảo đảm điều gì?

Nếu mô hình tham số và miền giá trị đã được xác định đúng, pairwise bảo đảm:

- Mỗi giá trị của một tham số được kết hợp với các giá trị khả thi của tham số khác theo tiêu chí bao phủ cặp.
- Mọi cặp giá trị khả thi giữa hai tham số xuất hiện trong ít nhất một test.
- Tập test thường nhỏ hơn đáng kể so với kiểm thử toàn bộ.
- Có thể đo và báo cáo mức bao phủ cặp theo mô hình đã chọn.

Pairwise không tự bảo đảm:

- Mọi tổ hợp đầy đủ của tất cả tham số đã được chạy.
- Mọi tương tác giữa ba tham số trở lên đã được kiểm tra.
- Các giá trị được chọn đại diện đúng cho mọi lớp nghiệp vụ hoặc mọi vùng biên.
- Mọi thứ tự thao tác, trạng thái trước đó hoặc tình huống đồng thời đã được bao phủ.
- Expected result của test đã đúng.
- Các ràng buộc nghiệp vụ chưa được mô hình hóa đã được phát hiện.

### 1.2. Pairwise không phải là kiểm thử ngẫu nhiên

Một tập pairwise được tạo theo tiêu chí bao phủ xác định. Các test không phải là những tổ hợp được chọn tùy ý. Việc chọn cần dựa trên miền giá trị, ràng buộc và tiêu chí tương tác.

Nếu tạo vài test ngẫu nhiên rồi thấy tất cả cặp có vẻ xuất hiện, chưa đủ để kết luận đạt pairwise coverage. Cần kiểm tra tập test với mô hình tham số và các cặp giá trị khả thi.

## 2. Vì sao pairwise giúp giảm số lượng test?

Với \(n\) tham số, mỗi tham số có \(v\) giá trị, kiểm thử toàn bộ có:

\[
N_{\text{all}} = v^n
\]

Nếu có sáu tham số, mỗi tham số ba giá trị:

\[
N_{\text{all}} = 3^6 = 729
\]

Pairwise chỉ cần bảo đảm các cặp giá trị giữa từng cặp tham số đều xuất hiện. Số test thực tế phụ thuộc số tham số, số giá trị, ràng buộc và thuật toán tạo covering array. Không có một công thức đơn giản cố định cho mọi cấu hình, nhưng số test thường tăng chậm hơn nhiều so với tích toàn bộ miền giá trị.

| Số tham số | Số giá trị mỗi tham số | Kiểm thử toàn bộ |
|---:|---:|---:|
| 3 | 2 | 8 |
| 4 | 2 | 16 |
| 5 | 2 | 32 |
| 6 | 3 | 729 |
| 8 | 3 | 6.561 |
| 10 | 3 | 59.049 |

Bảng chỉ cho thấy tốc độ tăng của kiểm thử toàn bộ. Số test pairwise phải được tính hoặc tạo từ chính mô hình; không nên ước lượng bằng một tỷ lệ cố định.

### 2.1. Tương tác bậc thấp và khả năng phát hiện lỗi

Nhiều lỗi phần mềm xuất hiện khi hai tham số tương tác, chẳng hạn:

- Trình duyệt kết hợp với hệ điều hành.
- Phương thức thanh toán kết hợp với loại tài khoản.
- Vai trò người dùng kết hợp với loại tài nguyên.
- Locale kết hợp với định dạng ngày.
- Feature flag kết hợp với phiên bản API.

Pairwise giúp kiểm tra các cặp này với chi phí hợp lý. Tuy vậy, đây là một giả định về phân bố lỗi thường gặp, không phải định luật rằng mọi lỗi chỉ phụ thuộc tối đa hai tham số.

### 2.2. Chi phí giảm không đồng nghĩa rủi ro biến mất

Khi giảm số test, một phần tổ hợp không được chạy. Điều này làm tăng hiệu quả nhưng cũng tạo ra khoảng trống bao phủ. Người thiết kế cần xác định khoảng trống đó có chấp nhận được không dựa trên:

- Mức độ nghiêm trọng nếu xảy ra lỗi.
- Khả năng xảy ra tương tác nhiều tham số.
- Lịch sử lỗi của chức năng.
- Độ phức tạp của logic kết hợp.
- Khả năng phát hiện lỗi bằng giám sát hoặc kiểm thử ở tầng khác.
- Chi phí khắc phục khi lỗi đến production.

Không nên dùng số lượng test ít hơn làm tiêu chí duy nhất để đánh giá một bộ test tốt.

## 3. Giới hạn quan trọng: lỗi chỉ xuất hiện ở tương tác ba chiều

Một tập pairwise có thể bao phủ mọi cặp nhưng vẫn bỏ sót một tổ hợp ba tham số.

Xét ba tham số Boolean:

- A: tài khoản BUSINESS?
- B: thanh toán bằng BANK_TRANSFER?
- C: tiền tệ khác VND?

Một lỗi giả định chỉ xuất hiện khi cả ba điều kiện cùng đúng: tài khoản doanh nghiệp thanh toán chuyển khoản bằng ngoại tệ khiến hệ thống áp dụng sai quy tắc phí.

Bốn test sau bao phủ tất cả cặp giá trị:

| Test | A | B | C |
|---|---|---|---|
| TC-01 | 0 | 0 | 0 |
| TC-02 | 0 | 1 | 1 |
| TC-03 | 1 | 0 | 1 |
| TC-04 | 1 | 1 | 0 |

Kiểm tra từng cặp:

| Cặp tham số | Các cặp giá trị xuất hiện |
|---|---|
| A, B | 00, 01, 10, 11 |
| A, C | 00, 01, 10, 11 |
| B, C | 00, 01, 10, 11 |

**Tổ hợp ba chiều bị bỏ sót:** A=1, B=1, C=1.

Tập pairwise ở trên không chứa tổ hợp này. Nếu lỗi chỉ xuất hiện khi cả ba điều kiện cùng đúng, bốn test vẫn có thể đạt pairwise coverage 100% nhưng không phát hiện lỗi. Kiểm thử toàn bộ có tám tổ hợp và chắc chắn bao gồm 111.

Ví dụ này chứng minh rằng bao phủ từng cặp không suy ra bao phủ mọi tổ hợp ba chiều.

### 3.1. Lỗi tương tác bậc cao có thể xuất hiện ở đâu?

Các tình huống thực tế có thể cần ba hoặc nhiều tham số cùng tham gia:

- Loại khách hàng + phương thức thanh toán + tiền tệ.
- Vai trò + tenant + trạng thái tài nguyên.
- Phiên bản API + feature flag + loại payload.
- Hệ điều hành + trình duyệt + phương thức xác thực.
- Hạng thành viên + voucher + khu vực giao hàng.
- Trạng thái đơn + callback thanh toán + thời điểm hết hạn.
- Kho + sản phẩm + chiến lược phân bổ tồn kho.

Nếu nghiệp vụ có quy tắc rõ ràng liên quan đến tổ hợp như vậy, không nên kỳ vọng pairwise tự phát hiện đầy đủ. Cần thêm test cho tổ hợp đó hoặc tăng mức bao phủ lên ba chiều hay cao hơn.

## 4. Pairwise coverage không phải là bao phủ mọi giá trị trong mọi ngữ cảnh

Pairwise kiểm tra cặp giá trị giữa các tham số, nhưng không tự xác định miền giá trị có đủ tốt hay không. Nếu người thiết kế bỏ sót một lớp dữ liệu hoặc gộp hai trạng thái có hành vi khác nhau, thuật toán vẫn có thể tạo một bộ pairwise hoàn chỉnh trên mô hình sai.

Ví dụ, tham số accountStatus có thể nhận:

- ACTIVE
- SUSPENDED
- LOCKED
- CLOSED

Nếu mô hình chỉ rút gọn thành ACTIVE và INACTIVE, các khác biệt giữa SUSPENDED, LOCKED và CLOSED không được kiểm tra. Pairwise coverage có thể đạt 100% trên hai giá trị đã khai báo nhưng phạm vi nghiệp vụ vẫn thiếu.

### 4.1. Phân lớp tương đương phải đi trước

Trước khi tạo bộ pairwise, hãy xác định các lớp tương đương:

- Các giá trị trong cùng lớp có hành vi được kỳ vọng giống nhau.
- Các lớp khác nhau khi có thể dẫn đến hành vi khác nhau.
- Các ngoại lệ cần giữ riêng.
- Các lớp không hợp lệ và dữ liệu sai định dạng.

Sau đó chọn giá trị đại diện phù hợp cho từng lớp. Pairwise kết hợp các giá trị đại diện; nó không thay thế việc xác định lớp.

### 4.2. Pairwise không thay thế kiểm thử giá trị biên

Giả sử tham số amount hợp lệ từ 100.000 đến 5.000.000 đồng. Nếu chỉ chọn một giá trị đại diện như 500.000 đồng, bộ pairwise không tự kiểm tra:

- 99.999 đồng.
- 100.000 đồng.
- 100.001 đồng.
- 4.999.999 đồng.
- 5.000.000 đồng.
- 5.000.001 đồng.

Cần dùng BVA để kiểm tra sát dưới, đúng tại và sát trên các ngưỡng. Sau đó có thể đưa các lớp hoặc giá trị biên đã chọn vào mô hình pairwise nếu cần kiểm tra tương tác giữa amount và các tham số khác.

### 4.3. Chọn miền giá trị đại diện có chủ đích

Không nên đưa mọi giá trị thô vào pairwise. Với tham số có hàng nghìn giá trị, hãy phân lớp theo hành vi, rủi ro và biên trước.

Ví dụ tham số dung lượng tệp:

- Tệp rỗng.
- Tệp nhỏ hợp lệ.
- Tệp gần giới hạn.
- Tệp đúng giới hạn.
- Tệp vượt giới hạn.
- Tệp có kích thước cực lớn nếu hệ thống có xử lý riêng.

Sau khi phân loại, pairwise có thể kết hợp các nhóm với loại tệp, quyền người dùng và kênh tải lên. Cần giữ các trường hợp biên quan trọng thành test riêng nếu việc ghép chúng vào pairwise làm bộ test quá lớn hoặc khó chẩn đoán.

## 5. Ràng buộc giữa tham số làm thay đổi không gian pairwise

Không phải mọi tổ hợp đều hợp lệ. Một số giá trị chỉ được phép khi tham số khác có giá trị cụ thể.

Ví dụ:

- paymentMethod = BANK_TRANSFER yêu cầu bankReference.
- deliveryMethod = PICKUP không yêu cầu shippingAddress.
- customerType = BUSINESS yêu cầu taxCode.
- currency = VND có thể không cần exchangeRate.
- accountStatus = CLOSED không cho phép thao tác cập nhật hồ sơ.

Nếu tạo pairwise mà không mô hình hóa ràng buộc, công cụ có thể sinh các test không thể thực hiện hoặc có expected result không rõ.

### 5.1. Phân biệt tổ hợp bất khả thi với tổ hợp chưa được kiểm tra

- **Tổ hợp bất khả thi:** bị loại bởi quy tắc nghiệp vụ hoặc mô hình dữ liệu đã xác nhận.
- **Tổ hợp hợp lệ:** có thể xuất hiện và cần được cân nhắc trong tiêu chí bao phủ.
- **Tổ hợp chưa biết:** yêu cầu chưa quy định hoặc chưa đủ thông tin.
- **Tổ hợp không thuộc phạm vi:** được loại khỏi phạm vi test với lý do cụ thể.

Không nên ghi một tổ hợp là bất khả thi chỉ vì công cụ tạo pairwise không chọn nó. Không nên dùng dấu don't care để che một ràng buộc chưa được làm rõ.

### 5.2. Ví dụ tham số có điều kiện

Giả sử có ba tham số:

- Payment method: CARD, BANK_TRANSFER, CASH.
- Bank reference: PRESENT, ABSENT.
- Customer type: PERSONAL, BUSINESS.

Ràng buộc:

- BANK_TRANSFER yêu cầu bank reference.
- CARD và CASH không yêu cầu bank reference.
- BUSINESS yêu cầu thông tin thuế ở một trường khác, không thuộc bảng này.

Bảng tổ hợp hợp lệ không gian nhỏ:

| Payment method | Bank reference | Customer type | Hợp lệ? |
|---|---|---|---|
| BANK_TRANSFER | PRESENT | PERSONAL | Có |
| BANK_TRANSFER | PRESENT | BUSINESS | Có |
| BANK_TRANSFER | ABSENT | PERSONAL | Không |
| BANK_TRANSFER | ABSENT | BUSINESS | Không |
| CARD | PRESENT | PERSONAL | Theo chính sách trường không áp dụng |
| CARD | ABSENT | BUSINESS | Có |
| CASH | PRESENT | BUSINESS | Theo chính sách trường không áp dụng |
| CASH | ABSENT | PERSONAL | Có |

Các hàng “theo chính sách trường không áp dụng” cần được giải quyết: hệ thống bỏ qua, từ chối trường thừa hay lưu trữ? Không nên để trạng thái này tồn tại trong mô hình cuối cùng mà không có quyết định nghiệp vụ.

### 5.3. Bao phủ cặp có ràng buộc

Khi có ràng buộc, mục tiêu nên là bao phủ mọi cặp giá trị **khả thi** giữa các tham số trong phạm vi. Mẫu số không nên tính các cặp bị cấm rõ ràng, nhưng phải lưu lý do loại bỏ.

Cần xem xét thêm:

- Có cặp giá trị nào không thể xuất hiện vì một tham số phụ thuộc không?
- Một giá trị có thể không có cặp khả thi với tham số khác không?
- Có điều kiện nào khiến miền giá trị thay đổi theo cấu hình?
- Ràng buộc có được kiểm tra ở cả phía client và server không?
- Các test âm tính cho tổ hợp bị cấm có cần chạy riêng không?

Một test pairwise chỉ trên các tổ hợp hợp lệ không tự chứng minh hệ thống từ chối tổ hợp không hợp lệ. Nếu mục tiêu có bao gồm validation, phải tạo test âm tính tương ứng.

## 6. Khi pairwise không đủ cho quy tắc nghiệp vụ nhiều điều kiện

Pairwise phù hợp để giảm tổ hợp trong những chức năng mà tương tác hai tham số là mục tiêu bao phủ chính. Nó có giới hạn khi quy tắc nghiệp vụ phụ thuộc đồng thời vào nhiều điều kiện.

### 6.1. Quy tắc có điều kiện AND nhiều chiều

Ví dụ:

> Chỉ cho phép hoàn tiền tự động khi đơn đã giao, thanh toán bằng thẻ, yêu cầu được gửi trong vòng 7 ngày và số tiền không vượt quá hạn mức.

Quy tắc này phụ thuộc ít nhất bốn điều kiện. Một bộ pairwise có thể chứa mọi cặp giá trị nhưng không có test mà cả bốn điều kiện cùng thỏa mãn. Khi đó nhánh hoàn tiền tự động chưa được chạy.

Cách xử lý:

- Tạo test riêng cho tổ hợp bốn điều kiện cùng đúng.
- Tạo test cho từng điều kiện bị vi phạm để xác minh nhánh từ chối.
- Dùng decision table để mô tả tổ hợp và hành động.
- Dùng BVA cho giới hạn 7 ngày và hạn mức tiền.
- Dùng pairwise cho các tham số phụ trợ ít rủi ro hơn.

### 6.2. Quy tắc ưu tiên hoặc loại trừ

Ví dụ, hệ thống có thể áp dụng một trong nhiều chính sách giảm giá, nhưng một số chính sách có ưu tiên cao hơn. Kết quả phụ thuộc vào tổ hợp voucher, hạng thành viên, loại sản phẩm và thời điểm.

Nếu các điều kiện có quan hệ ưu tiên, pairwise không thể tự suy ra chính sách nào thắng. Cần có bảng quyết định và test cho các tổ hợp xung đột quan trọng.

### 6.3. Ràng buộc xuyên nhiều thực thể

Một thao tác có thể phụ thuộc vào:

- Chủ sở hữu của bản ghi.
- Tenant hiện tại.
- Vai trò người thực hiện.
- Trạng thái đối tượng.
- Quan hệ giữa hai bản ghi.
- Trạng thái của dịch vụ phụ thuộc.

Pairwise trên từng trường có thể bỏ lỡ một tổ hợp sai quyền chỉ xuất hiện khi ba hoặc nhiều điều kiện cùng kết hợp. Với dữ liệu nhạy cảm, phân quyền và ranh giới tenant, cần test tổ hợp rủi ro cụ thể, không chỉ dựa vào pairwise.

## 7. Pairwise không kiểm tra thứ tự, thời gian và chuỗi trạng thái

Pairwise thường mô hình hóa các tham số của một lần thực hiện. Nó không tự mô hình hóa thứ tự hành động hoặc lịch sử của đối tượng.

Ví dụ một đơn hàng có:

- Trạng thái hiện tại.
- Hành động người dùng.
- Kết quả thanh toán.
- Thời điểm callback.
- Số lần callback đã nhận.

Một bộ pairwise cho các giá trị của những tham số này không bảo đảm đã kiểm tra:

- Thanh toán đến trước khi đơn hết hạn.
- Callback đến sau khi đơn hết hạn.
- Hủy đơn xảy ra đồng thời với callback.
- Callback bị gửi lặp sau khi đơn đã xác nhận.
- Một sự kiện cũ đến sau một sự kiện mới.

Đây là các tình huống về thời gian, thứ tự và trạng thái. Cần kết hợp state transition testing, sequence testing, concurrency testing và test bất đồng bộ.

### 7.1. Pairwise trên tham số không bằng transition-pair coverage

Transition-pair coverage yêu cầu kiểm tra các cặp chuyển tiếp liên tiếp hợp lệ trong một mô hình trạng thái. Pairwise chỉ bảo đảm các cặp giá trị của các tham số trong tập test.

Hai tiêu chí có đối tượng đo khác nhau. Không thể dùng báo cáo pairwise để kết luận các chuỗi trạng thái đã được bao phủ.

### 7.2. Thời gian và giá trị biên cần test riêng

Một tham số thời gian có thể được chia thành BEFORE, AT và AFTER một mốc. Pairwise có thể kết hợp ba lớp này với các tham số khác, nhưng vẫn cần bảo đảm test dùng clock, timezone và độ chính xác đúng.

Nếu một lỗi chỉ xảy ra khi callback đến đúng thời điểm hết hạn cùng với trạng thái đơn cụ thể, có thể cần test ba chiều hoặc kịch bản thời gian chuyên biệt.

## 8. Chọn mức bao phủ tương tác cao hơn pairwise

Pairwise là bao phủ bậc 2. Khi rủi ro yêu cầu, có thể tăng strength của combinatorial testing.

| Mức bao phủ | Yêu cầu | Ví dụ |
|---|---|---|
| 1-way | Mỗi giá trị của từng tham số xuất hiện | Mọi browser và mọi OS đều có test |
| 2-way (pairwise) | Mọi cặp giá trị giữa hai tham số xuất hiện | Mọi browser–OS pair |
| 3-way | Mọi bộ ba giá trị giữa ba tham số xuất hiện | Browser–OS–authentication mode |
| 4-way | Mọi bộ bốn giá trị giữa bốn tham số xuất hiện | Browser–OS–role–feature flag |
| t-way | Mọi tổ hợp khả thi của t tham số xuất hiện | Chọn strength theo rủi ro |

Mức \(t\) càng cao thì số test thường càng tăng. Không nhất thiết nâng toàn bộ bộ test lên 4-way hoặc 5-way. Có thể áp dụng strength khác nhau cho các nhóm tham số và bổ sung tổ hợp bắt buộc theo rủi ro.

### 8.1. Khi nào nên dùng 3-way hoặc cao hơn?

Cân nhắc tăng mức bao phủ khi:

- Quy tắc nghiệp vụ có ba hoặc nhiều điều kiện AND.
- Một lỗi đã từng chỉ xuất hiện khi nhiều cấu hình kết hợp.
- Có nhiều feature flag tương tác.
- Quyền truy cập phụ thuộc đồng thời vào vai trò, tenant và trạng thái.
- Nhiều phiên bản API hoặc schema phải tương thích cùng lúc.
- Hậu quả của lỗi rất nghiêm trọng.
- Hệ thống có lịch sử lỗi tích hợp nhiều chiều.

### 8.2. Dùng strength theo nhóm tham số

Ví dụ một sản phẩm có tám tham số:

- Browser, OS, locale, viewport.
- Role, tenant type, feature flag.
- Payment method.

Có thể dùng pairwise cho nhóm tương thích giao diện, nhưng dùng 3-way cho role–tenant type–feature flag nếu quyền truy cập phụ thuộc cả ba. Test thanh toán có thể được thiết kế theo decision table riêng.

Không cần một strength duy nhất cho toàn bộ hệ thống. Điều quan trọng là ghi rõ tiêu chí cho từng nhóm và lý do chọn.

## 9. Kết hợp pairwise với kỹ thuật kiểm thử khác

Pairwise phát huy hiệu quả khi được đặt trong một chiến lược test design rộng hơn.

| Kỹ thuật | Câu hỏi được trả lời | Vai trò khi kết hợp |
|---|---|---|
| Phân lớp tương đương | Những giá trị nào có hành vi tương đương? | Xác định miền đại diện trước khi ghép |
| BVA | Lỗi có xuất hiện ở sát giới hạn không? | Kiểm tra ngưỡng và điểm chuyển |
| Decision table | Tổ hợp điều kiện dẫn đến hành động nào? | Giữ các quy tắc nhiều điều kiện |
| State transition | Trạng thái và sự kiện chuyển đổi ra sao? | Bao phủ trạng thái, chuyển tiếp và chuỗi |
| Risk-based testing | Tổ hợp nào có hậu quả lớn? | Ưu tiên test chuyên biệt |
| Pairwise / t-way | Các tham số tương tác ra sao? | Giảm số tổ hợp theo strength đã chọn |
| Property-based testing | Thuộc tính nào phải luôn đúng? | Mở rộng dữ liệu và kiểm tra bất biến |

### 9.1. Ví dụ chiến lược kết hợp

Với chức năng thanh toán:

1. Phân lớp phương thức thanh toán thành CARD, BANK_TRANSFER và CASH.
2. Xác định các lớp tài khoản PERSONAL và BUSINESS.
3. Dùng BVA cho số tiền tối thiểu và tối đa.
4. Dùng decision table cho quy tắc phương thức thanh toán và trường bắt buộc.
5. Dùng pairwise cho locale, thiết bị, phương thức thanh toán và loại tài khoản trong các tổ hợp hợp lệ.
6. Tạo test riêng cho tổ hợp BUSINESS + BANK_TRANSFER + ngoại tệ nếu quy tắc phụ thuộc cả ba.
7. Dùng state transition để kiểm tra PENDING, SUCCEEDED, FAILED và REFUNDED.
8. Dùng concurrency và idempotency tests cho callback lặp hoặc đến đồng thời.

Cách kết hợp này bảo đảm pairwise không gánh trách nhiệm kiểm tra những quy tắc mà nó không được thiết kế để chứng minh.

## 10. Chọn tham số và miền giá trị trước khi tạo pairwise

Chất lượng của bộ pairwise phụ thuộc trực tiếp vào mô hình đầu vào. Nếu tham số thiếu, miền giá trị không đúng hoặc ràng buộc không được khai báo, kết quả bao phủ sẽ gây hiểu nhầm.

### 10.1. Xác định tham số có ảnh hưởng đến hành vi

Chỉ đưa vào mô hình những tham số có thể ảnh hưởng đến kết quả trong phạm vi test:

- Dữ liệu đầu vào.
- Trạng thái tài khoản hoặc đối tượng.
- Vai trò và quyền.
- Cấu hình ứng dụng.
- Phiên bản hoặc loại client.
- Dependency hoặc chế độ tích hợp.
- Feature flag.
- Locale, timezone hoặc định dạng.
- Loại dữ liệu và phương thức xử lý.

Không nên đưa mọi biến môi trường vào một bảng duy nhất nếu chúng không ảnh hưởng đến mục tiêu. Có thể chia thành các nhóm theo chức năng hoặc ranh giới hệ thống.

### 10.2. Chọn giá trị đại diện

Với mỗi tham số, ghi:

- Tên và ý nghĩa.
- Miền giá trị.
- Giá trị mặc định.
- Các lớp hợp lệ và không hợp lệ.
- Giá trị biên cần test riêng.
- Ràng buộc với tham số khác.
- Nguồn cấu hình hoặc dữ liệu.

Ví dụ:

| Tham số | Miền giá trị đại diện | Lưu ý |
|---|---|---|
| Customer type | PERSONAL, BUSINESS | Có thể thay đổi trường bắt buộc |
| Payment method | CARD, BANK_TRANSFER, CASH | Có quy tắc riêng theo phương thức |
| Currency | VND, USD, EUR | Có thể ảnh hưởng quy tắc tỷ giá |
| Client channel | WEB, MOBILE | Có thể khác giao diện và quyền |
| Locale | vi-VN, en-US | Ảnh hưởng định dạng và thông báo |
| Account status | ACTIVE, LOCKED, CLOSED | Cần giữ khác biệt trạng thái |
| Feature flag | ON, OFF | Có thể bật nhánh xử lý khác |

Nếu một tham số có quá nhiều giá trị, phân lớp trước. Không gộp trạng thái chỉ để giảm số test nếu hành vi khác nhau.

### 10.3. Tách tham số phụ thuộc

Một tham số có thể chỉ có ý nghĩa khi tham số khác có một giá trị nhất định. Ví dụ, bankReference chỉ có ý nghĩa với BANK_TRANSFER. Cần mô hình hóa ràng buộc hoặc tạo mô hình con.

Nếu đưa giá trị bankReference = ABSENT cho mọi phương thức mà không xác định khi nào bắt buộc, test có thể tạo tổ hợp vô nghĩa và làm sai báo cáo coverage.

## 11. Đọc và đánh giá báo cáo pairwise coverage

Báo cáo coverage chỉ có ý nghĩa khi biết mô hình, strength, ràng buộc và tập test thực tế.

### 11.1. Các thông tin cần ghi

- Danh sách tham số.
- Miền giá trị của từng tham số.
- Ràng buộc loại trừ hoặc phụ thuộc.
- Strength được chọn (2-way, 3-way hoặc mức khác).
- Số cặp hoặc tuple khả thi cần bao phủ.
- Số cặp hoặc tuple đã bao phủ.
- Các cặp không thể xuất hiện và lý do.
- Test case tương ứng với từng cặp hoặc tuple.
- Các tổ hợp được bổ sung theo rủi ro ngoài bộ sinh tự động.

Không chỉ ghi “Pairwise coverage = 100%”. Cần lưu mô hình dùng để tính tỷ lệ để có thể tái tạo và review.

### 11.2. Tính coverage có ràng buộc

Với từng cặp tham số, xác định tập các cặp giá trị khả thi. Coverage có thể được tính:

\[
\text{Pair coverage} =
\frac{\text{Số cặp giá trị khả thi đã xuất hiện}}
{\text{Tổng số cặp giá trị khả thi}}
\times 100\%
\]

Cách tính cụ thể có thể khác giữa công cụ. Nếu một công cụ báo 100% trên mô hình không có ràng buộc, còn một công cụ khác loại các cặp bất khả thi, hai tỷ lệ không thể so sánh trực tiếp nếu không biết cách tính.

### 11.3. Phân biệt coverage của bộ sinh và coverage thực thi

Một bộ test được tạo ra có thể đạt pairwise coverage trên lý thuyết, nhưng một số test bị skip hoặc blocked khi chạy. Khi báo cáo chất lượng thực thi, cần tính theo test thực sự đã chạy và xác minh kết quả.

Phân biệt:

- **Generated coverage:** mức bao phủ của tập test được tạo.
- **Executed coverage:** mức bao phủ của các test đã thực thi.
- **Passed coverage:** mức bao phủ của các test đã thực thi và đạt expected result.

Không nên tính test bị blocked hoặc chưa chạy là đã bao phủ hành vi. Nếu test chạy nhưng assertion sai, cặp đó đã được thực thi nhưng kết quả kiểm thử là fail.

## 12. Chọn tổ hợp bổ sung theo rủi ro

Pairwise thường tạo một bộ nền. Sau đó cần bổ sung test cho các tổ hợp có rủi ro cao mà pairwise có thể không chọn.

### 12.1. Tiêu chí ưu tiên

Ưu tiên tổ hợp khi có một hoặc nhiều yếu tố:

- Tổ hợp được nhắc trực tiếp trong quy tắc nghiệp vụ.
- Có hậu quả tài chính, bảo mật hoặc dữ liệu lớn.
- Từng gây lỗi production hoặc defect nghiêm trọng.
- Có nhiều điều kiện phụ thuộc nhau.
- Có logic ưu tiên hoặc loại trừ phức tạp.
- Có sự khác biệt giữa các tenant hoặc vai trò.
- Có xử lý bất đồng bộ, retry hoặc trạng thái cạnh tranh.
- Có thay đổi lớn giữa các phiên bản hoặc feature flag.

### 12.2. Ma trận rủi ro và mức bao phủ

| Rủi ro | Ví dụ | Chiến lược đề xuất |
|---|---|---|
| Thấp | Locale và viewport chỉ ảnh hưởng trình bày | Pairwise |
| Trung bình | Browser, OS và phương thức đăng nhập | Pairwise hoặc 3-way theo lịch sử lỗi |
| Cao | Role + tenant + resource state | Test tổ hợp 3-way hoặc decision table |
| Cao | Payment method + currency + customer type | Test tổ hợp nhiều chiều và bảng quyết định |
| Rất cao | Callback thanh toán + trạng thái đơn + thời điểm hết hạn | Sequence, state, concurrency và tổ hợp chuyên biệt |
| Rất cao | Quyền truy cập dữ liệu nhạy cảm theo vai trò, tenant và ownership | Test chuyên biệt cho mọi quy tắc quyền quan trọng |

Bảng này là hướng dẫn lựa chọn, không phải quy tắc cứng. Cần căn cứ vào mức độ nghiêm trọng và kiến trúc thực tế.

### 12.3. Ghi lý do bổ sung

Mỗi test bổ sung nên ghi rõ vì sao không thể chỉ dựa vào pairwise:

- Bảo vệ một quy tắc AND ba chiều.
- Kiểm tra một tổ hợp bị ảnh hưởng bởi lịch sử lỗi.
- Bao phủ nhánh tài chính hoặc quyền nhạy cảm.
- Kiểm tra trạng thái và thứ tự sự kiện.
- Kiểm tra một tổ hợp được yêu cầu trong tiêu chí chấp nhận.

Điều này giúp người review hiểu bộ test được mở rộng có chủ đích, thay vì tăng số lượng tùy ý.

## 13. Quy trình thiết kế bộ test pairwise có kiểm soát

Có thể áp dụng quy trình sau để tạo bộ test và đánh giá giới hạn của nó.

### Bước 1: Xác định mục tiêu và phạm vi

Nêu chức năng, hành vi hoặc luồng nghiệp vụ cần kiểm tra. Chọn các tham số có ảnh hưởng đến mục tiêu và xác định ranh giới hệ thống.

### Bước 2: Phân lớp từng tham số

Xác định miền giá trị, lớp tương đương, trạng thái, giá trị biên và giá trị không hợp lệ. Tránh đưa dữ liệu thô chưa phân loại vào mô hình.

### Bước 3: Xác định ràng buộc giữa tham số

Ghi các điều kiện phụ thuộc, loại trừ, bắt buộc và tổ hợp bất khả thi. Làm rõ các quy tắc chưa xác định với chủ sở hữu nghiệp vụ.

### Bước 4: Chọn strength

Chọn 2-way làm mức nền nếu tương tác hai tham số là phù hợp. Chọn 3-way hoặc cao hơn cho nhóm có tương tác nhiều chiều hoặc rủi ro lớn. Có thể tách mô hình thành các nhóm có strength khác nhau.

### Bước 5: Tạo bộ tổ hợp

Dùng công cụ tạo covering array hoặc thuật toán pairwise có hỗ trợ ràng buộc. Lưu cấu hình đầu vào, phiên bản công cụ và seed nếu có yếu tố ngẫu nhiên.

### Bước 6: Review các tổ hợp được sinh

Kiểm tra tổ hợp có hợp lệ, có bao phủ mọi cặp khả thi và có chứa các giá trị đại diện đúng không. Loại hoặc sửa các tổ hợp không hợp lệ theo ràng buộc đã xác nhận.

### Bước 7: Bổ sung test theo rủi ro

Thêm tổ hợp ba chiều hoặc nhiều chiều, test giá trị biên, test trạng thái, test lỗi và test đồng thời khi cần.

### Bước 8: Viết expected result và truy vết

Mỗi test cần có tiền điều kiện, tham số, giá trị cụ thể, hành động, kết quả mong đợi, nguồn xác minh và Requirement ID hoặc Rule ID.

### Bước 9: Thực thi và cập nhật coverage

Tính lại coverage từ các test đã chạy. Ghi test bị blocked, fail, skip và các cặp chưa được thực thi. Khi miền giá trị hoặc ràng buộc thay đổi, tạo lại mô hình và đánh giá ảnh hưởng.

## 14. Ví dụ xuyên suốt: tổ hợp tham số trong thanh toán

Giả sử chức năng thanh toán có các tham số:

- Loại khách hàng: PERSONAL, BUSINESS.
- Phương thức thanh toán: CARD, BANK_TRANSFER, CASH.
- Tiền tệ: VND, USD.
- Kênh: WEB, MOBILE.
- Trạng thái tài khoản: ACTIVE, LOCKED.

Nếu kiểm thử toàn bộ, số tổ hợp là:

\[
2 \times 3 \times 2 \times 2 \times 2 = 48
\]

Pairwise có thể giảm số test, nhưng cần xác định ràng buộc trước:

- Tài khoản LOCKED không được bắt đầu thanh toán.
- BANK_TRANSFER yêu cầu thông tin tham chiếu.
- CASH chỉ được hỗ trợ trong một số kênh hoặc khu vực theo chính sách.
- BUSINESS có thể yêu cầu thông tin hóa đơn hoặc thuế.
- USD cần tỷ giá và quy tắc làm tròn được xác định.

### 14.1. Các tham số và miền giá trị

| Parameter ID | Tham số | Giá trị |
|---|---|---|
| P1 | Customer type | PERSONAL, BUSINESS |
| P2 | Payment method | CARD, BANK_TRANSFER, CASH |
| P3 | Currency | VND, USD |
| P4 | Channel | WEB, MOBILE |
| P5 | Account status | ACTIVE, LOCKED |

### 14.2. Ràng buộc cần đưa vào mô hình

| Constraint ID | Điều kiện | Ý nghĩa |
|---|---|---|
| C1 | Account status = LOCKED | Không cho bắt đầu thanh toán |
| C2 | Payment method = BANK_TRANSFER | Bank reference bắt buộc |
| C3 | Payment method = CASH | Chỉ cho phép theo kênh và khu vực được hỗ trợ |
| C4 | Currency = USD | Cần tỷ giá hợp lệ |
| C5 | Customer type = BUSINESS | Cần dữ liệu doanh nghiệp theo quy tắc |

Nếu CASH chỉ hỗ trợ WEB, cặp CASH–MOBILE là bất khả thi theo chính sách. Nếu yêu cầu chưa xác nhận điều này, không được tự loại cặp đó khỏi mô hình.

### 14.3. Pairwise làm nền

Bộ pairwise có thể chọn các tổ hợp để mọi cặp giá trị khả thi giữa P1–P5 đều xuất hiện. Tập test được sinh cần được kiểm tra với ràng buộc C1–C5. Các test có LOCKED có thể kiểm tra nhánh từ chối trước khi tạo payment intent, trong khi test ACTIVE kiểm tra các luồng thanh toán hợp lệ.

Không nên giả định một bộ pairwise cụ thể đã bao phủ toàn bộ các quy tắc trong C1–C5. Cần kiểm tra từng Rule ID và từng cặp giá trị thực tế.

### 14.4. Bổ sung tổ hợp nhiều chiều

Giả sử quy tắc nghiệp vụ quy định BUSINESS + BANK_TRANSFER + USD yêu cầu xác minh thuế và tỷ giá trước khi tạo giao dịch. Đây là tương tác ba chiều quan trọng. Hãy tạo test riêng cho:

| Test | Customer type | Payment method | Currency | Expected result |
|---|---|---|---|---|
| TC-PAY-3W-01 | BUSINESS | BANK_TRANSFER | USD | Chấp nhận khi dữ liệu thuế, bank reference và tỷ giá đều hợp lệ |
| TC-PAY-3W-02 | BUSINESS | BANK_TRANSFER | USD | Từ chối nếu thiếu dữ liệu thuế |
| TC-PAY-3W-03 | BUSINESS | BANK_TRANSFER | USD | Từ chối nếu thiếu bank reference |
| TC-PAY-3W-04 | BUSINESS | BANK_TRANSFER | USD | Từ chối nếu tỷ giá không hợp lệ |

Bốn test này kiểm tra các điều kiện phụ thuộc có liên quan. Cần ghi rõ dữ liệu nào được giữ cố định trong mỗi test.

### 14.5. Bổ sung biên và trạng thái

Ngoài pairwise và test ba chiều:

- Kiểm tra số tiền ngay dưới, đúng tại và trên giới hạn giao dịch.
- Kiểm tra tỷ giá bằng 0, thiếu, hết hạn hoặc sai nguồn.
- Kiểm tra tài khoản chuyển từ ACTIVE sang LOCKED trong khi phiên thanh toán đang mở nếu nghiệp vụ có quy định.
- Kiểm tra callback lặp hoặc đến muộn.
- Kiểm tra request gửi đồng thời với cùng idempotency key.

Các trường hợp này thuộc giá trị biên, trạng thái, thời gian và đồng thời. Pairwise không thay thế chúng.

## 15. Những sai lầm thường gặp khi suy luận từ pairwise

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng pairwise 100% nghĩa là toàn bộ tổ hợp đã được kiểm tra | Bỏ sót tương tác ba chiều trở lên | Ghi rõ strength và giới hạn |
| Không phân lớp miền giá trị trước | Mô hình bao phủ trên các giá trị đại diện sai | Xác định lớp tương đương và biên |
| Bỏ ràng buộc giữa tham số | Sinh test không thể xảy ra hoặc expected result mơ hồ | Khai báo constraint và kiểm tra tính khả thi |
| Dùng pairwise cho quy tắc AND nhiều điều kiện | Có thể không chạy tổ hợp kích hoạt nhánh | Thêm test theo decision table hoặc tăng strength |
| Bỏ qua dữ liệu không hợp lệ | Chỉ kiểm tra các tổ hợp hợp lệ | Tạo negative tests riêng |
| Dùng pairwise để thay state transition | Bỏ sót thứ tự và lịch sử trạng thái | Dùng state và sequence testing |
| Không kiểm tra tổ hợp theo rủi ro | Bỏ sót lỗi nghiêm trọng nhưng ít gặp | Ưu tiên test nhiều chiều cho rủi ro cao |
| Chỉ xem báo cáo generated coverage | Test bị skip vẫn bị tính như đã chạy | Theo dõi generated và executed coverage |
| Thay đổi miền giá trị mà không tạo lại bộ test | Coverage cũ không còn đúng | Version hóa mô hình và sinh lại test |
| Không lưu cấu hình công cụ | Không thể tái tạo bộ test | Lưu model, constraint, strength, tool version và seed |

## 16. Mẫu ghi nhận chiến lược pairwise

Trong test plan, có thể dùng cấu trúc sau:

| Trường | Nội dung |
|---|---|
| Test Model ID | Mã mô hình tham số |
| Feature / Scope | Chức năng được kiểm tra |
| Parameter IDs | Danh sách tham số |
| Value Domains | Miền giá trị và lớp đại diện |
| Constraints | Điều kiện phụ thuộc và tổ hợp bất khả thi |
| Coverage Strength | 2-way, 3-way hoặc t-way |
| Coverage Criterion | Các cặp hoặc tuple khả thi cần xuất hiện |
| Generated Test Set | Danh sách test được sinh |
| Risk Additions | Tổ hợp bổ sung ngoài bộ sinh |
| Boundary Tests | Các giá trị biên kiểm tra riêng |
| State / Sequence Tests | Các kịch bản trạng thái và thứ tự |
| Execution Status | Passed, failed, blocked, skipped |
| Coverage Result | Generated, executed và passed coverage |
| Requirement / Rule Links | Liên kết yêu cầu và quy tắc nghiệp vụ |
| Tool / Model Version | Phiên bản công cụ và mô hình tạo test |

Một báo cáo có thể ghi:

~~~text
Model: PAY-COMB-01
Parameters: 5
Strength: 2-way
Constraints: C1-C5
Generated tests: 14
Executed tests: 13
Blocked tests: 1
Executed pair coverage: 96.4%
Risk additions: 4 tests for BUSINESS + BANK_TRANSFER + USD
Separate checks: amount boundaries, callback idempotency, account state transitions
~~~

Các con số trong ví dụ chỉ minh họa định dạng báo cáo. Coverage thực tế phải được tính từ mô hình và các test đã thực thi; không sao chép tỷ lệ minh họa vào báo cáo dự án.

## 17. Checklist review bộ test pairwise

**Mô hình tham số**
- Các tham số có ảnh hưởng đến hành vi đã được nhận diện đầy đủ chưa?
- Miền giá trị có phản ánh đúng lớp tương đương và trạng thái không?
- Giá trị biên và dữ liệu không hợp lệ có được xem xét riêng không?
- Các tham số phụ thuộc có được mô hình hóa rõ không?

**Strength và ràng buộc**
- 2-way có phù hợp với rủi ro của chức năng không?
- Có quy tắc nghiệp vụ cần 3-way hoặc cao hơn không?
- Các tổ hợp bất khả thi có căn cứ và được ghi lại không?
- Các cặp giá trị khả thi có được bao phủ đúng không?
- Các tổ hợp bị cấm có test âm tính riêng khi cần không?

**Khoảng trống bao phủ**
- Có lỗi hoặc quy tắc chỉ xuất hiện khi ba hay nhiều tham số cùng đúng không?
- Có yêu cầu về thứ tự, thời gian hoặc trạng thái không?
- Có tương tác về quyền, tenant hoặc dữ liệu sở hữu không?
- Có cấu hình, phiên bản hoặc dependency làm thay đổi hành vi không?
- Các tổ hợp rủi ro cao đã được bổ sung ngoài pairwise chưa?

**Thực thi và truy vết**
- Expected result có rõ cho từng tổ hợp không?
- Test blocked, skipped và failed có được tính đúng không?
- Generated coverage và executed coverage có được phân biệt không?
- Mô hình, ràng buộc, strength và phiên bản công cụ có được lưu không?
- Requirement ID, Rule ID và Test Case ID có liên kết được không?

## 18. Kết luận

Pairwise là kỹ thuật giảm số lượng test bằng cách bảo đảm mọi cặp giá trị khả thi giữa hai tham số đều xuất hiện. Nó hữu ích khi nhiều tham số tương tác và chi phí kiểm thử toàn bộ quá lớn. Tuy nhiên, pairwise chỉ chứng minh mức bao phủ bậc hai theo mô hình đã khai báo. Nó không chứng minh các tổ hợp ba chiều trở lên, các đường đi trạng thái, thứ tự sự kiện, giá trị biên hay mọi nhánh nghiệp vụ đã được kiểm tra.

Để dùng pairwise có trách nhiệm, cần phân lớp tham số trước, mô hình hóa ràng buộc, chọn strength theo rủi ro và review các tổ hợp nhiều chiều quan trọng. Hãy kết hợp pairwise với BVA, decision table, state transition, kiểm thử đồng thời và test chuyên biệt cho các quy tắc có hậu quả lớn. Báo cáo phải nêu rõ mô hình, strength, ràng buộc, coverage đã sinh và coverage thực thi. Như vậy, việc giảm số test vẫn có căn cứ và giới hạn suy luận được thể hiện minh bạch.
