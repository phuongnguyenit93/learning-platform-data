# Phân biệt ưu tiên ca kiểm thử với khẳng định phần còn lại an toàn

## 1. Chạy những ca quan trọng nhất không có nghĩa phần chưa kiểm thử đã an toàn

Một nhóm chuẩn bị phát hành thay đổi tính phí giao hàng. Thời gian kiểm thử có hạn nên QA ưu tiên các ca có hậu quả lớn: khách Gold ở đúng ngưỡng miễn phí, khách Standard dưới ngưỡng, voucher làm thay đổi net amount và đơn có nhiều mặt hàng. Tất cả ca được chọn đều PASS. Trong cuộc họp release, một người kết luận: “Các ca quan trọng đã xanh, vậy phần còn lại an toàn.”

Kết luận đó vượt quá bằng chứng. Những ca được chọn cung cấp thông tin về các điều kiện đã chạy. Chúng không tự chứng minh mọi tổ hợp khách hàng, voucher, khu vực giao hàng, trình duyệt, cấu hình hoặc trạng thái đơn đều đúng. Phần chưa chạy vẫn chứa rủi ro chưa được quan sát.

Đây là khác biệt quan trọng giữa hai hoạt động:

- **Ưu tiên ca kiểm thử (test prioritization):** chọn những ca có giá trị phát hiện rủi ro cao nhất trong giới hạn thời gian, nhân lực và môi trường.
- **Khẳng định an toàn cho phần chưa kiểm thử:** đưa ra kết luận rằng các điều kiện chưa chạy không có lỗi hoặc có rủi ro đủ thấp để chấp nhận. Kết luận này cần căn cứ bổ sung, giả định rõ và người có thẩm quyền chấp nhận residual risk.

Ưu tiên là quyết định phân bổ nguồn lực. Khẳng định an toàn là một kết luận về bằng chứng và rủi ro. Không thể suy ra kết luận thứ hai chỉ từ việc hoàn thành quyết định thứ nhất.

**Phần chưa kiểm thử (untested remainder)** là những requirement, điều kiện, phân vùng, trạng thái, tổ hợp, môi trường hoặc hành vi chưa có bằng chứng kiểm thử phù hợp trong phạm vi đang đánh giá. **Rủi ro còn lại (residual risk)** là rủi ro vẫn tồn tại sau khi đã áp dụng các biện pháp kiểm soát và kiểm thử hiện có.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ phân biệt error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Cân bằng phạm vi**, tập trung vào việc ưu tiên ca kiểm thử có căn cứ nhưng truyền đạt trung thực giới hạn của phần chưa kiểm tra.

Sau bài học, bạn có thể:

- Phân biệt lựa chọn ca ưu tiên với bằng chứng bao phủ toàn bộ phạm vi.
- Xác định phần chưa kiểm thử theo requirement, risk, data, state, environment và interaction.
- Ước lượng mức phơi nhiễm rủi ro và hậu quả có thể xảy ra.
- Giải thích giới hạn của sampling và giá trị đại diện.
- Tính và diễn giải coverage mà không biến tỷ lệ thành lời bảo đảm.
- Đánh giá residual risk và mức độ tin cậy của bằng chứng.
- Trình bày rõ điều đã kiểm tra, chưa kiểm tra, giả định và điều kiện release.
- Giao tiếp rủi ro để người có thẩm quyền đưa ra quyết định có hiểu biết.

## 2. Ưu tiên test và coverage trả lời hai câu hỏi khác nhau

Khi thời gian có hạn, đội thường xếp test theo rủi ro, xác suất phát hiện lỗi, mức độ nghiêm trọng, độ mới của thay đổi và chi phí thực thi. Điều đó giúp chọn thứ tự chạy. Coverage lại trả lời câu hỏi: phạm vi nào đã có bằng chứng, phạm vi nào chưa?

### 2.1. So sánh hai khái niệm

| Khía cạnh | Ưu tiên ca kiểm thử | Coverage/phạm vi bằng chứng |
| --- | --- | --- |
| Câu hỏi | Nên chạy ca nào trước? | Những điều kiện nào đã được kiểm tra? |
| Đầu vào | Risk, change impact, severity, khả năng phát hiện, chi phí | Requirement, risk, partition, state, interface, environment |
| Kết quả | Thứ tự hoặc tập test được chọn | Bản đồ đã kiểm tra/chưa kiểm tra và trạng thái |
| Ý nghĩa | Phân bổ thời gian hợp lý | Cho biết phạm vi bằng chứng |
| Giới hạn | Test ưu tiên cao vẫn có thể không phát hiện defect | Coverage cao vẫn có thể có oracle yếu hoặc test không hiệu quả |

Một test suite có thể chạy hết các ca ưu tiên cao nhưng chỉ bao phủ một phần nhỏ của requirement. Ngược lại, coverage theo số lượng có thể cao nhưng các rủi ro nghiêm trọng chưa được kiểm tra.

### 2.2. Ví dụ: cùng một release, hai cách nhìn

Một thay đổi checkout có 20 test condition được xác định. Đội chọn chạy trước 8 condition có rủi ro cao:

| Nhóm điều kiện | Tổng condition | Đã chạy | Chưa chạy |
| --- | ---: | ---: | ---: |
| Tính tiền và ngưỡng miễn phí | 5 | 5 | 0 |
| Voucher và khuyến mãi | 4 | 2 | 2 |
| Phân quyền và tenant | 3 | 1 | 2 |
| Trình duyệt/thiết bị | 4 | 0 | 4 |
| Retry và callback thanh toán | 4 | 0 | 4 |
| **Tổng** | **20** | **8** | **12** |

Tám condition được chọn đều PASS. Coverage theo số condition đã chạy là 8/20 = 40%. Có thể nói “8 condition ưu tiên cao đã PASS”. Không thể nói “checkout đã được kiểm tra đầy đủ” hoặc “12 condition còn lại an toàn”.

Nếu 12 condition chưa chạy có chứa retry thanh toán và phân quyền tenant, rủi ro còn lại có thể vẫn cao dù tất cả test đã chọn đều xanh.

### 2.3. PASS chỉ áp dụng cho điều kiện đã thực thi

Một kết quả PASS có ý nghĩa trong phạm vi:

- Build và cấu hình đã ghi nhận.
- Dữ liệu và trạng thái ban đầu đã thiết lập.
- Steps đã thực thi.
- Oracle/expected result đã xác minh.
- Môi trường và dependency thực tế của run.

PASS không tự mở rộng sang input khác, trạng thái khác, môi trường khác hoặc hành vi không được assertion kiểm tra.

## 3. Xác định chính xác phần chưa kiểm thử

Không thể quản lý residual risk nếu không biết khoảng trống nằm ở đâu. Phần chưa kiểm thử không chỉ là test case chưa chạy; có thể là một requirement chưa có test, một phân vùng thiếu đại diện, một trạng thái không được tạo, một dependency chưa tích hợp hoặc một assertion không đủ mạnh.

### 3.1. Các chiều coverage cần xem xét

| Chiều | Câu hỏi xác định khoảng trống | Ví dụ |
| --- | --- | --- |
| Requirement | Requirement/acceptance criterion nào chưa có bằng chứng? | Quy tắc hoàn tiền chưa được test |
| Risk | Failure mode quan trọng nào chưa được kiểm tra? | Callback lặp có thể ghi nhận hai giao dịch |
| Input partition | Phân vùng nào chưa có đại diện? | Email Unicode chưa được kiểm tra |
| Boundary | Biên nào chưa được chạy? | Đúng ngưỡng phí giao hàng |
| State/transition | Trạng thái hoặc chuyển trạng thái nào còn thiếu? | Hủy đơn sau khi thanh toán |
| Interface/dependency | Ranh giới tích hợp nào chưa được xác minh? | Provider timeout và retry |
| Role/tenant | Tổ hợp quyền và ownership nào chưa được kiểm tra? | Nhân viên truy cập đơn của tenant khác |
| Environment/client | Môi trường hoặc thiết bị nào chưa có bằng chứng? | Browser di động hoặc timezone khác |
| Non-functional | Hiệu năng, bảo mật, độ bền nào chưa được đo? | Tải đồng thời cao |
| Assertion/oracle | Hành vi đã chạy nhưng chưa có căn cứ đủ mạnh? | Chỉ kiểm tra HTTP 200, chưa kiểm tra dữ liệu ghi |

### 3.2. Phân biệt NOT RUN, BLOCKED và NOT COVERED

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **NOT RUN** | Có test được thiết kế nhưng chưa thực thi | Test trên Safari chưa chạy |
| **BLOCKED** | Không thể chạy do thiếu điều kiện hoặc phụ thuộc | Payment sandbox ngừng hoạt động |
| **NOT COVERED** | Chưa có test condition phù hợp cho một yêu cầu/rủi ro | Chưa thiết kế test cho callback đến trễ |
| **INCONCLUSIVE** | Đã thực thi nhưng bằng chứng không đủ để kết luận | Oracle không xác định đúng thời điểm hết hạn |
| **PASS** | Test đã chạy và đạt expected result | Callback duy nhất được xử lý đúng |
| **FAIL** | Actual result không đạt expected trong điều kiện hợp lệ | Callback lặp tạo hai payment record |

Không chuyển NOT RUN hoặc BLOCKED thành PASS chỉ để đóng báo cáo. Một test có thể PASS nhưng requirement vẫn chưa được bao phủ đầy đủ nếu chỉ kiểm tra một nhánh.

### 3.3. Tạo danh sách gap có thể hành động

Mỗi gap nên ghi:

- Requirement/risk ID.
- Điều kiện hoặc scenario chưa kiểm tra.
- Lý do chưa kiểm tra.
- Mức độ rủi ro và đối tượng có thể bị ảnh hưởng.
- Bằng chứng hiện có liên quan.
- Biện pháp kiểm soát thay thế (nếu có).
- Người chịu trách nhiệm và thời điểm xem lại.

Danh sách này giúp release discussion cụ thể hơn câu “còn một vài test chưa chạy”.

## 4. Ưu tiên theo rủi ro mà không che giấu phần chưa chạy

Ưu tiên test là cần thiết khi không thể chạy mọi thứ. Nhưng thứ tự ưu tiên phải phản ánh rủi ro, không chỉ số lượng test hoặc độ dễ chạy.

### 4.1. Các yếu tố xếp hạng

Có thể xem xét:

- **Impact/severity:** hậu quả nếu hành vi sai.
- **Likelihood:** khả năng xảy ra failure trong điều kiện sử dụng.
- **Exposure:** số người dùng, giao dịch, tenant hoặc thời gian có thể bị ảnh hưởng.
- **Change impact:** mức độ và vùng ảnh hưởng của thay đổi.
- **Defect history:** lỗi đã từng xuất hiện ở khu vực đó.
- **Detectability:** khả năng phát hiện bằng monitoring hoặc người dùng.
- **Uncertainty:** mức độ chưa rõ của requirement, implementation hoặc dependency.
- **Test cost:** thời gian, dữ liệu và môi trường cần để thực thi.

Không nên chỉ xếp test theo chi phí thấp. Một test rẻ nhưng rủi ro thấp không nhất thiết quan trọng hơn một test tốn thời gian kiểm tra lỗi thanh toán nghiêm trọng.

### 4.2. Risk score là công cụ hỗ trợ, không phải chân lý

Một đội có thể dùng thang điểm đơn giản:

\[
\text{Risk Priority} = \text{Likelihood} \times \text{Impact}
\]

Ví dụ dùng thang 1–5:

| Failure mode | Likelihood | Impact | Điểm minh họa |
| --- | ---: | ---: | ---: |
| Tính phí sai tại ngưỡng | 3 | 5 | 15 |
| Nhãn trạng thái hiển thị sai | 2 | 2 | 4 |
| Callback lặp tạo payment trùng | 3 | 5 | 15 |
| Sai font ở một browser cũ | 2 | 1 | 2 |

Điểm số giúp so sánh tương đối trong cùng mô hình. Nó không phải xác suất thống kê chính xác nếu thang Likelihood và Impact chỉ là đánh giá định tính. Cần ghi tiêu chí chấm điểm và review khi có thông tin mới.

### 4.3. Ưu tiên theo rủi ro và giá trị thông tin

Ngoài risk score, một test có thể được ưu tiên vì nó:

- Kiểm tra giả định chưa được xác minh.
- Chạm vào ranh giới service dễ lỗi.
- Có thể phát hiện defect nghiêm trọng với chi phí thấp.
- Giúp phân biệt hai giả thuyết nguyên nhân.
- Xác minh điều kiện release gate.

Một test có giá trị thông tin cao có thể giúp giảm uncertainty ngay cả khi xác suất defect chưa được ước lượng chính xác.

## 5. Sampling: chọn mẫu giúp giảm công sức nhưng có giới hạn

Khi miền dữ liệu lớn, nhóm thường chọn một số đại diện thay vì kiểm tra mọi giá trị. Đây là sampling. Sampling hữu ích nhưng chỉ hỗ trợ kết luận trong phạm vi giả định của cách chọn mẫu.

### 5.1. Các cách chọn mẫu thường gặp

| Cách chọn | Cách thực hiện | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| Representative/purposeful sampling | Chọn các giá trị đại diện cho phân vùng và hành vi đã biết | Hiệu quả cho test design dựa trên requirement | Không tự đại diện cho mọi trường hợp ngoài phân vùng |
| Boundary-focused sampling | Chọn ngay dưới, đúng và trên ranh giới | Tốt để tìm lỗi off-by-one, rounding, threshold | Không bao phủ các lỗi không nằm gần biên |
| Random sampling | Chọn ngẫu nhiên trong miền xác định | Có thể khám phá trường hợp khó dự đoán | Cần seed, phân bố và đủ mẫu; mẫu ngẫu nhiên nhỏ có thể bỏ sót vùng hiếm |
| Stratified sampling | Chia thành strata rồi lấy mẫu trong từng nhóm | Giảm nguy cơ bỏ quên nhóm quan trọng | Phụ thuộc chất lượng strata và phân bổ mẫu |
| Risk-based sampling | Lấy mẫu nhiều hơn ở nhóm rủi ro cao | Tập trung nguồn lực vào hậu quả lớn | Không cho phép suy rộng sang nhóm ít được lấy mẫu |
| Pairwise/combinatorial sampling | Chọn tổ hợp để mỗi cặp giá trị xuất hiện theo tiêu chí | Giảm số tổ hợp cấu hình | Có thể bỏ sót lỗi chỉ xuất hiện ở tổ hợp bậc cao hoặc sequence cụ thể |

### 5.2. Mẫu đại diện không đồng nghĩa bao phủ toàn bộ

Giả sử hệ thống có 12 loại thiết bị và 5 browser. Đội kiểm tra một thiết bị Android với Chrome và một iPhone với Safari. Hai mẫu này cung cấp bằng chứng cho hai tổ hợp đã chạy. Chúng không chứng minh 60 tổ hợp thiết bị/browser đều hoạt động.

Nếu có lý do kỹ thuật cho rằng một số tổ hợp dùng chung engine và layout behavior, đội có thể dùng equivalence class để giảm số ca. Nhưng giả định tương đương cần được ghi rõ và có thể cần xác minh bổ sung cho nhóm rủi ro cao.

### 5.3. Sampling không loại bỏ các điều kiện hiếm nhưng nghiêm trọng

Một sự kiện có xác suất thấp nhưng impact rất cao vẫn có thể cần test có chủ đích:

- Retry payment sau timeout.
- Hai request đồng thời cập nhật cùng tài khoản.
- Callback đến sau khi đơn đã hủy.
- Người dùng tenant A truy cập dữ liệu tenant B.
- Dữ liệu ở đúng ngưỡng tiền hoặc thời hạn.

Không nên dựa vào random sampling để hy vọng những trường hợp này xuất hiện. Hãy thiết kế scenario cụ thể.

## 6. Giới hạn của suy luận thống kê từ mẫu

Sampling thống kê có thể hỗ trợ ước lượng tỷ lệ lỗi trong một quần thể, nhưng cần hiểu điều kiện áp dụng. Một số test functional được chọn có chủ đích để kích hoạt rule không phải là mẫu ngẫu nhiên độc lập từ production traffic. Không nên gắn confidence interval thống kê cho chúng nếu giả định không phù hợp.

### 6.1. Cỡ mẫu và xác suất bỏ sót

Giả sử một lỗi ảnh hưởng đến 1% giao dịch trong một quần thể ổn định. Nếu chọn ngẫu nhiên độc lập \(n\) giao dịch, xác suất không gặp giao dịch lỗi là:

\[
P(\text{miss}) = (1-p)^n
\]

với \(p=0{,}01\).

| Số mẫu ngẫu nhiên | Xác suất không gặp lỗi 1% |
| ---: | ---: |
| 10 | Khoảng 90,4% |
| 50 | Khoảng 60,5% |
| 100 | Khoảng 36,6% |
| 300 | Khoảng 4,9% |

Ví dụ này giả định mỗi mẫu độc lập, cùng xác suất lỗi 1%, quần thể và cơ chế lấy mẫu phù hợp. Nếu lỗi chỉ xuất hiện với một tenant, một trạng thái hiếm hoặc một cấu hình cụ thể, giả định xác suất đồng nhất có thể sai và công thức không còn mô tả đúng rủi ro.

### 6.2. Không thấy lỗi không chứng minh tỷ lệ lỗi bằng 0

Nếu kiểm tra 100 mẫu và không thấy lỗi, kết luận đúng là “không quan sát thấy lỗi trong 100 mẫu theo cách lấy mẫu này”. Không thể kết luận “không có lỗi”.

Trong một số bối cảnh thống kê với giả định phù hợp, quy tắc xấp xỉ “3/n” cho giới hạn trên 95% khi không quan sát lỗi có thể được dùng để ước lượng tỷ lệ lỗi nhỏ. Ví dụ n=100 cho giới hạn trên xấp xỉ 3%. Đây không phải bảo đảm rằng phần mềm có tỷ lệ lỗi dưới 3%; nó phụ thuộc thiết kế lấy mẫu, độc lập, đại diện và định nghĩa lỗi.

### 6.3. Sampling kiểm thử phần mềm thường không phải lấy mẫu ngẫu nhiên thuần túy

Test case thường được chọn theo requirement, risk, partition, boundary và lịch sử defect. Cách chọn này tốt cho phát hiện lỗi có chủ đích nhưng không tạo ra mẫu ngẫu nhiên đại diện cho toàn bộ hành vi người dùng.

Vì vậy:

- Dùng coverage theo requirement/risk để mô tả phạm vi test design.
- Dùng thống kê sampling khi có quần thể, cách lấy mẫu và giả định rõ.
- Không dùng số mẫu ngẫu nhiên để thay thế test cho rule hoặc trạng thái nghiêm trọng đã biết.
- Không suy ra độ an toàn của phần chưa chạy từ tỷ lệ PASS của phần đã chọn.

## 7. Exposure: mức độ rủi ro có thể chạm tới người dùng

Risk không chỉ phụ thuộc khả năng xảy ra lỗi và impact lý thuyết. Cần xem có bao nhiêu người dùng, giao dịch hoặc hệ thống có thể tiếp xúc với lỗi và trong khoảng thời gian nào.

**Exposure (mức phơi nhiễm)** mô tả mức độ hệ thống, người dùng hoặc tài sản có thể chịu ảnh hưởng bởi một failure trong điều kiện triển khai dự kiến.

### 7.1. Các yếu tố exposure

- Tỷ lệ người dùng/tenant được bật tính năng.
- Tỷ lệ giao dịch đi qua luồng thay đổi.
- Thời gian tính năng tồn tại trước khi phát hiện/rollback.
- Số lượng tài nguyên hoặc dữ liệu có thể bị tác động.
- Mức độ lan truyền qua service hoặc integration.
- Khả năng phát hiện bằng monitoring.
- Khả năng rollback, disable flag hoặc phục hồi dữ liệu.

### 7.2. Ví dụ feature flag

Một thay đổi tính phí mới được bật cho 5% khách hàng trong canary:

- Nếu lỗi xảy ra, exposure ban đầu giới hạn ở nhóm 5% theo cấu hình rollout.
- Nếu monitoring không phát hiện và flag tự động mở rộng lên 100%, exposure tăng nhanh.
- Nếu lỗi làm thu sai tiền, impact trên mỗi giao dịch có thể cao dù tỷ lệ người dùng thấp.

Canary giảm exposure ban đầu nhưng không chứng minh 95% người dùng chưa bật flag an toàn. Họ chỉ chưa chạy trên implementation mới trong điều kiện tương ứng.

### 7.3. Không nhầm exposure thấp với rủi ro không đáng kể

Một lỗi có thể:

- Ít xảy ra nhưng gây mất dữ liệu nghiêm trọng.
- Chỉ ảnh hưởng một tenant lớn.
- Ảnh hưởng ít người dùng nhưng liên quan quyền riêng tư.
- Gây sai lệch tài chính tích lũy theo thời gian.

Đánh giá exposure cần kết hợp impact, likelihood, phạm vi và thời gian, không chỉ phần trăm người dùng.

## 8. Residual risk là gì?

**Residual risk** là rủi ro còn lại sau khi đã áp dụng các biện pháp giảm thiểu, bao gồm thiết kế, code review, kiểm thử, monitoring, rollout control và quy trình vận hành.

Không thể loại bỏ mọi rủi ro bằng kiểm thử. Mục tiêu là hiểu rủi ro còn lại, xác định mức chấp nhận và bảo đảm người có thẩm quyền biết họ đang chấp nhận điều gì.

### 8.1. Rủi ro trước và sau kiểm soát

~~~text
Inherent risk
  = Rủi ro trước các biện pháp kiểm soát

Controls
  = Design review + code review + tests + monitoring
    + canary + rollback + operational safeguards

Residual risk
  = Rủi ro còn lại sau khi xét hiệu lực của các controls
~~~

Đây là mô hình khái niệm. Không nên lấy một điểm số risk ban đầu trừ một số điểm coverage để tính residual risk như một phép toán chính xác nếu chưa có mô hình định lượng hợp lệ.

### 8.2. Những gì có thể làm giảm residual risk

- Bổ sung test cho gap có hậu quả cao.
- Tăng fidelity ở dependency hoặc môi trường có liên quan.
- Review độc lập requirement và oracle.
- Dùng canary/feature flag để giới hạn exposure.
- Tăng monitoring và alert theo failure mode.
- Chuẩn bị rollback, disable feature hoặc compensation.
- Giới hạn đối tượng sử dụng ban đầu.
- Thu thập thêm bằng chứng sau release.

### 8.3. Controls không thay thế lẫn nhau

Monitoring có thể phát hiện lỗi sau khi xảy ra, nhưng không thay thế test cho giao dịch sai trước release. Rollback có thể giảm thời gian exposure, nhưng không tự hoàn tác mọi side effect như email, thanh toán hoặc dữ liệu đã xuất ra ngoài.

Hãy ghi rõ mỗi control giảm loại rủi ro nào và giới hạn của nó.

## 9. Confidence: mức độ tin cậy của kết luận

**Confidence trong kết luận kiểm thử** là mức độ tin cậy hợp lý mà người ra quyết định có thể đặt vào kết luận dựa trên chất lượng, phạm vi và tính nhất quán của bằng chứng.

Confidence không đơn giản là tỷ lệ test PASS. Nó phụ thuộc:

- Test có gắn với requirement/risk không?
- Test data có đại diện cho điều kiện quan trọng không?
- Oracle có độc lập và chính xác không?
- Môi trường có đủ tương đồng ở các chiều liên quan không?
- Kết quả có lặp lại được không?
- Assertion có kiểm tra đúng hành vi và side effect không?
- Có khoảng trống coverage nào chưa được xử lý không?
- Có defect nghiêm trọng hoặc failure chưa phân loại không?

### 9.1. Ví dụ cùng tỷ lệ PASS nhưng confidence khác nhau

| Trường hợp | Kết quả hiển thị | Chất lượng bằng chứng | Confidence |
| --- | --- | --- | --- |
| A | 100/100 PASS | Chỉ test happy path, dữ liệu dùng chung, oracle gọi lại production code | Thấp |
| B | 80/100 PASS | 80 test rủi ro cao có oracle độc lập; 20 test chưa chạy được ghi rõ | Có thể cao hơn cho phạm vi đã kiểm tra, còn gap phải đánh giá riêng |
| C | 95/100 PASS | 5 FAIL là lỗi phân quyền nghiêm trọng chưa xử lý | Không đủ để release phạm vi liên quan |
| D | 100/100 PASS | Test có coverage risk, môi trường phù hợp, kết quả ổn định, nhưng chưa kiểm tra tải production | Tốt cho phạm vi chức năng đã test; chưa đủ cho kết luận hiệu năng |

Confidence phải gắn với phạm vi cụ thể. Có thể tin tưởng cao vào công thức pricing đã kiểm tra nhưng confidence thấp về behavior khi payment provider timeout.

### 9.2. Không tạo một phần trăm confidence tùy tiện

Không nên nói “chúng tôi chắc chắn 95%” nếu không có mô hình thống kê hoặc phương pháp định lượng được xác nhận. Trong nhiều quyết định release, mô tả định tính có căn cứ sẽ trung thực hơn:

- Cao đối với các requirement/risk đã được kiểm tra độc lập và lặp lại.
- Trung bình khi có bằng chứng nhưng còn một số giả định hoặc khác biệt môi trường.
- Thấp khi còn gap quan trọng, oracle yếu hoặc test không ổn định.

Luôn ghi lý do và phạm vi của mức confidence.

## 10. Coverage có trọng số rủi ro và giới hạn của tỷ lệ tổng

Coverage theo số lượng có thể che lấp khoảng trống ở rủi ro cao. Một cách bổ sung là theo dõi coverage có trọng số.

### 10.1. Risk-weighted coverage

Một cách tính nội bộ:

\[
\text{Risk-weighted coverage} =
\frac{\sum \text{Trọng số risk đã có bằng chứng đạt}}
{\sum \text{Trọng số risk trong phạm vi}}
\times100\%
\]

Trọng số phải được định nghĩa trước, dựa trên mô hình risk của đội. Ví dụ:

| Risk ID | Mô tả | Trọng số | Trạng thái bằng chứng |
| --- | --- | ---: | --- |
| R-01 | Tính phí sai tại ngưỡng | 5 | PASS |
| R-02 | Callback lặp tạo giao dịch trùng | 5 | NOT RUN |
| R-03 | Khách truy cập đơn tenant khác | 5 | PASS |
| R-04 | Nhãn phụ hiển thị sai | 1 | PASS |
| R-05 | Một browser cũ hiển thị lệch | 2 | NOT RUN |

Tổng trọng số = 18; trọng số đã có bằng chứng đạt = 11. Risk-weighted coverage = 11/18 ≈ 61,1%.

Con số này vẫn không phải xác suất release an toàn. Nó là cách tóm tắt phần trọng số risk đã có bằng chứng đạt theo quy ước nội bộ. Một risk Critical chưa kiểm tra có thể cần chặn release dù tỷ lệ tổng khá cao.

### 10.2. Không tính BLOCKED hoặc NOT RUN như đã đạt

Đối với coverage đạt, chỉ tính risk/test condition khi có bằng chứng phù hợp theo tiêu chí đã định nghĩa. BLOCKED, NOT RUN và INCONCLUSIVE cần được hiển thị riêng.

Một số dashboard có thể hiển thị “execution coverage” gồm test đã thực thi bất kể PASS/FAIL. Đây là metric khác với “risk verified coverage”. Phải đặt tên riêng để tránh hiểu nhầm.

### 10.3. Báo cả coverage và gap

Ví dụ:

- 80% requirement có ít nhất một test đã thực thi.
- 65% trọng số risk có bằng chứng PASS.
- 2 risk High chưa chạy do dependency sandbox.
- 1 risk Critical FAIL và đang chặn release.

Bốn thông tin này có giá trị hơn một con số “coverage 80%”.

## 11. Ví dụ xuyên suốt: quyết định release cho thay đổi checkout

Giả sử release thay đổi cách tính phí giao hàng và sử dụng voucher.

### 11.1. Phạm vi và risk

| Risk ID | Failure mode | Likelihood | Impact | Ưu tiên |
| --- | --- | ---: | ---: | --- |
| R-01 | Gold bị tính phí sai tại đúng ngưỡng | 3 | 5 | High |
| R-02 | Standard được miễn phí sai | 3 | 4 | High |
| R-03 | Voucher được trừ hai lần khi retry | 3 | 5 | High |
| R-04 | Callback payment lặp tạo giao dịch trùng | 2 | 5 | High |
| R-05 | Một nhãn phụ sai trên browser cũ | 2 | 1 | Low |
| R-06 | Một locale hiển thị sai dấu phân cách | 2 | 2 | Medium |

### 11.2. Test được ưu tiên

Trong thời gian hiện có, đội chạy:

- R-01: PASS với giá trị ngay dưới, đúng và trên ngưỡng.
- R-02: PASS với khách Standard.
- R-03: NOT RUN vì chưa có sandbox scenario retry ổn định.
- R-04: NOT RUN vì callback duplicate chưa được mô phỏng.
- R-05: NOT RUN.
- R-06: PASS với locale mặc định.

Có thể nói:

> Các test tính phí tại ngưỡng, nhánh Standard và locale mặc định đã PASS trên build và môi trường được ghi nhận.

Không thể nói:

> Checkout an toàn vì mọi test quan trọng đều PASS.

R-03 và R-04 vẫn là rủi ro High chưa có bằng chứng.

### 11.3. Đánh giá residual risk

Trước release, nhóm cần xem:

- Có thể bổ sung sandbox scenario hoặc test integration khác để kiểm tra idempotency không?
- Có thể giới hạn rollout để giảm exposure không?
- Có metric/alert phát hiện voucher usage tăng bất thường hoặc payment duplicate không?
- Có cơ chế reconciliation và compensation không?
- Có thể tắt feature flag nhanh không?
- Ai có quyền chấp nhận residual risk nếu test vẫn chưa hoàn thành?

Nếu không có cách kiểm soát đủ mạnh cho payment duplicate, việc trì hoãn release có thể hợp lý. Nếu có biện pháp giảm exposure và owner có thẩm quyền chấp nhận rủi ro, quyết định cần ghi rõ điều kiện và thời hạn.

### 11.4. Kết luận release có điều kiện

Ví dụ:

> **Phạm vi đã xác minh:** R-01, R-02 và một phần R-06 đã PASS trên build 4.8.0-rc2, staging config snapshot S-104, pricing policy V3.
>
> **Khoảng trống:** R-03 và R-04 (retry voucher và callback payment lặp) chưa được kiểm tra do sandbox chưa cung cấp scenario ổn định. R-05 trên browser cũ cũng chưa chạy.
>
> **Residual risk:** R-03/R-04 có thể gây sai lệch tài chính hoặc tạo giao dịch trùng; đây là rủi ro High. Monitoring hiện có theo dõi transaction duplicate nhưng chưa thay thế test idempotency.
>
> **Đề xuất:** Chỉ xem xét rollout giới hạn nếu người có thẩm quyền chấp nhận rõ R-03/R-04, feature flag có thể tắt ngay, reconciliation được xác nhận và alert có owner trực. Nếu không đáp ứng các điều kiện này, giữ release ở trạng thái chưa sẵn sàng.

Đây là ví dụ về cách truyền đạt rủi ro, không phải khuyến nghị phát hành cho một hệ thống thực tế.

## 12. Truyền đạt phạm vi và rủi ro trong release

Release communication phải giúp người ra quyết định phân biệt:

1. Điều gì đã được kiểm tra và kết quả ra sao?
2. Điều gì chưa kiểm tra hoặc chưa thể kết luận?
3. Rủi ro còn lại là gì và ai có thể bị ảnh hưởng?
4. Biện pháp kiểm soát nào đang tồn tại?
5. Ai chấp nhận residual risk và trong điều kiện nào?
6. Điều kiện nào sẽ khiến rollout phải dừng hoặc rollback?

### 12.1. Mẫu release test summary

~~~text
Release / build:
Test window:
Environment / configuration:
Scope:

Đã kiểm tra:
  - Requirement/risk IDs:
  - Test cases và kết quả:
  - Evidence/report links:

Chưa kiểm tra / chưa kết luận:
  - Requirement/risk IDs:
  - NOT RUN / BLOCKED / INCONCLUSIVE:
  - Lý do:

Coverage:
  - Requirement execution coverage:
  - Risk-weighted verified coverage:
  - High/Critical gaps:

Defects:
  - Open defects:
  - Severity / impact:

Residual risks:
  - Failure mode:
  - Likelihood / impact / exposure:
  - Existing controls:
  - Known limitations:

Release conditions:
  - Rollout scope / feature flag:
  - Monitoring / alert owner:
  - Rollback / disable conditions:
  - Follow-up test and due date:

Decision:
  - Approver / risk owner:
  - Accepted / rejected / deferred:
  - Rationale and timestamp:
~~~

### 12.2. Dùng từ ngữ chính xác

Nên nói:

- “Các test condition A, B và C đã PASS.”
- “Phần browser matrix X chưa chạy.”
- “Rủi ro callback duplicate chưa được kiểm chứng do sandbox limitation.”
- “Monitoring có thể phát hiện một số giao dịch trùng sau khi xảy ra; chưa có bằng chứng rằng mọi trường hợp đều được ngăn chặn.”
- “Release decision đang phụ thuộc vào việc chấp nhận residual risk R-04.”

Tránh nói:

- “Đã test đủ” khi còn gap.
- “Phần còn lại chắc an toàn” khi chưa có bằng chứng.
- “Không có lỗi” chỉ vì không quan sát thấy failure.
- “Coverage 90%, vậy release an toàn 90%.”
- “Rủi ro thấp” mà không nêu căn cứ và owner.

### 12.3. Ai chấp nhận residual risk?

QA/tester có trách nhiệm cung cấp bằng chứng, nêu gap và giải thích giới hạn. Vai trò có thẩm quyền chấp nhận rủi ro tùy governance của tổ chức, thường có thể gồm Product Owner, Engineering/Service Owner, Release Manager hoặc Risk Owner. Không mặc định người chạy test có quyền tự chấp nhận rủi ro kinh doanh, bảo mật hoặc tuân thủ.

Việc chấp nhận cần:

- Ghi rõ risk ID và failure mode.
- Nêu impact/exposure.
- Ghi controls và giới hạn.
- Có owner/approver.
- Có thời hạn hoặc điều kiện xem lại.
- Có kế hoạch giảm rủi ro sau release.

## 13. Biện pháp giảm exposure khi chưa thể kiểm thử đầy đủ

Nếu phần chưa kiểm thử còn rủi ro, có thể cân nhắc nhiều biện pháp. Chúng giảm exposure hoặc tăng khả năng phát hiện, nhưng không biến gap thành PASS.

### 13.1. Giới hạn rollout

- Canary cho một tỷ lệ nhỏ người dùng.
- Bật feature flag theo tenant hoặc nhóm nội bộ.
- Giới hạn khu vực, loại giao dịch hoặc giá trị giao dịch.
- Tăng dần phạm vi sau khi quan sát đủ tín hiệu.

### 13.2. Tăng khả năng phát hiện

- Alert theo duplicate transaction, refund anomaly hoặc error rate.
- Theo dõi metric theo feature flag/tenant.
- Correlation ID và trace xuyên service.
- Synthetic checks cho luồng quan trọng.
- On-call owner và escalation path.

### 13.3. Chuẩn bị phục hồi

- Feature flag có thể tắt nhanh.
- Rollback artifact/config đã được thử.
- Reconciliation cho dữ liệu/giao dịch lệch.
- Compensation workflow cho side effect không thể rollback.
- Backup/restore hoặc data repair plan phù hợp.

### 13.4. Đặt giới hạn cho biện pháp thay thế

Canary không kiểm tra mọi tình huống. Monitoring không ngăn mọi lỗi xảy ra. Rollback không luôn hoàn tác thanh toán, email hoặc dữ liệu đã gửi ra ngoài. Các biện pháp này phải được xem là controls bổ sung với giới hạn cụ thể.

## 14. Khi nào cần dừng release dù các test ưu tiên đều PASS?

Một số tín hiệu có thể khiến release chưa sẵn sàng:

- Có defect Critical/High chưa được giải quyết trong phạm vi ảnh hưởng.
- Risk High chưa có test hoặc control thay thế đáng tin.
- Test quan trọng BLOCKED hoặc INCONCLUSIVE.
- Oracle hoặc dữ liệu test không đáng tin.
- Test suite có flaky behavior ở các gate quan trọng.
- Environment khác mục tiêu ở chiều có thể che failure.
- Monitoring/rollback không đủ để kiểm soát exposure.
- Chưa có người có thẩm quyền chấp nhận residual risk.
- Yêu cầu pháp lý, bảo mật hoặc contract bắt buộc chưa được đáp ứng.

Ngược lại, không phải mọi test NOT RUN đều tự động chặn release. Quyết định phụ thuộc rủi ro, phạm vi ảnh hưởng, controls, yêu cầu bắt buộc và governance. Điều cần tránh là biến “chưa chạy” thành “đã an toàn”.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Test ưu tiên cao PASS nên coi phần còn lại an toàn | Suy rộng kết luận vượt bằng chứng | Ghi rõ phạm vi PASS và gap |
| Chỉ báo tỷ lệ coverage tổng | Che risk High/Critical chưa chạy | Báo risk-weighted coverage và gap theo severity |
| Dùng random sample nhỏ để đại diện mọi hành vi | Bỏ sót điều kiện hiếm hoặc phân bố lệch | Dùng partition, boundary và scenario có chủ đích |
| Coi không thấy lỗi là không có lỗi | Tạo cảm giác chắc chắn sai | Nêu giới hạn mẫu và cửa sổ quan sát |
| Dùng risk score như xác suất chính xác | Tạo độ chính xác giả | Công bố thang điểm và giả định |
| Không phân biệt NOT RUN với BLOCKED | Không rõ lý do thiếu bằng chứng | Ghi trạng thái, nguyên nhân và owner |
| Coi monitoring thay thế test | Chỉ phát hiện sau khi failure xảy ra | Kết hợp prevention, test, detection và recovery |
| Không có người chấp nhận residual risk | Quyết định release không rõ trách nhiệm | Ghi approver và rationale |
| Báo cáo “không có lỗi” khi không có defect được ghi nhận | Đồng nhất absence of evidence với evidence of absence | Dùng câu “chưa quan sát thấy lỗi trong phạm vi...” |
| Dùng canary như bằng chứng cho 100% rollout | Suy rộng từ exposure nhỏ | Tăng rollout theo gate và quan sát bổ sung |
| Không ghi cửa sổ quan sát | So sánh cohort thiếu công bằng | Định nghĩa thời gian và điều kiện đo |

## 16. Quy trình cân bằng phạm vi và báo cáo residual risk

1. **Xác định test basis:** requirement, acceptance criteria, change impact và risk register.
2. **Liệt kê phạm vi:** condition, partition, state, role, dependency, environment và non-functional requirement.
3. **Đánh giá risk:** likelihood, impact, exposure, uncertainty và detectability.
4. **Ưu tiên test:** chọn test có giá trị thông tin và giảm rủi ro cao nhất trong nguồn lực hiện có.
5. **Thực thi và ghi bằng chứng:** build, config, data, oracle, result và evidence.
6. **Lập coverage gap:** phân biệt PASS, FAIL, NOT RUN, BLOCKED, INCONCLUSIVE và NOT COVERED.
7. **Đánh giá sampling:** ghi cách chọn mẫu, giả định, giới hạn và vùng không đại diện.
8. **Đánh giá residual risk:** xem xét controls, exposure, severity và khả năng phục hồi.
9. **Truyền đạt release:** nêu rõ đã test, chưa test, rủi ro và điều kiện.
10. **Quyết định có thẩm quyền:** accept/reject/defer risk có rationale và owner.
11. **Theo dõi sau release:** monitoring, canary, incident, feedback và follow-up test.
12. **Cập nhật test strategy:** bổ sung test hoặc control dựa trên kết quả thực tế.

### 16.1. Checklist trước release

- [ ] Tập test ưu tiên được chọn theo risk/change impact.
- [ ] Mỗi PASS có build, environment, data và oracle rõ.
- [ ] Phạm vi đã kiểm tra được liệt kê.
- [ ] Gap được ghi theo requirement/risk/partition/state/environment.
- [ ] NOT RUN, BLOCKED và INCONCLUSIVE không bị coi là PASS.
- [ ] Sampling method và giới hạn suy luận được ghi.
- [ ] High/Critical residual risks được nêu riêng.
- [ ] Exposure và controls sau release được đánh giá.
- [ ] Monitoring, rollback và owner đã được xác định.
- [ ] Người có thẩm quyền chấp nhận residual risk khi cần.
- [ ] Release communication không khẳng định an toàn vượt quá bằng chứng.

## 17. Bài tập thực hành

### Bài 1 — Phân biệt ưu tiên và coverage

Một nhóm có 30 test condition. Họ chọn 10 condition rủi ro cao và tất cả đều PASS.

**Câu hỏi:** Có thể kết luận gì? Không thể kết luận gì?

**Gợi ý:** Có thể nói 10 condition được chọn đã PASS trong điều kiện chạy ghi nhận. Không thể nói 20 condition còn lại an toàn hoặc toàn bộ requirement đã được bao phủ. Cần lập gap và đánh giá residual risk.

### Bài 2 — Tính coverage và nêu giới hạn

Một feature có 12 risk condition, 9 đã có test thực thi, trong đó 8 PASS và 1 FAIL. Ba condition chưa chạy.

**Câu hỏi:** Tính execution coverage và verified-pass coverage theo số condition. Vì sao hai chỉ số khác nhau?

**Gợi ý:** Execution coverage = 9/12 = 75%. Verified-pass coverage = 8/12 ≈ 66,7%. Một condition đã chạy nhưng FAIL không thể tính là đã xác minh đạt. Ba condition chưa chạy vẫn là gap.

### Bài 3 — Giới hạn của random sampling

Một nhóm chọn ngẫu nhiên 20 giao dịch từ tập dữ liệu lớn và không thấy lỗi. Lỗi thực tế chỉ xảy ra với giao dịch của một tenant chiếm 0,5% tổng traffic.

**Câu hỏi:** Vì sao mẫu có thể bỏ sót lỗi? Nên bổ sung phương pháp nào?

**Gợi ý:** Mẫu ngẫu nhiên nhỏ có xác suất cao không chọn được tenant hiếm. Dùng stratified/risk-based sampling và test scenario có chủ đích cho tenant đó; ghi rõ mẫu không đại diện cho nhóm hiếm.

### Bài 4 — Đánh giá residual risk

Callback payment duplicate chưa được test do sandbox không hỗ trợ. Hệ thống có idempotency key, monitoring duplicate transaction và quy trình reconciliation.

**Câu hỏi:** Những controls này giảm rủi ro nào? Điều gì vẫn chưa được chứng minh?

**Gợi ý:** Idempotency có thể ngăn side effect trùng; monitoring phát hiện anomaly; reconciliation hỗ trợ xử lý sau đó. Nhưng chưa có bằng chứng rằng implementation xử lý mọi duplicate/timing đúng. Cần test thay thế hoặc chấp nhận residual risk có điều kiện.

### Bài 5 — Viết release communication

Một release có 90% test condition PASS, 5% FAIL và 5% NOT RUN. Một failure liên quan quyền truy cập chéo tenant.

**Câu hỏi:** Hãy viết một đoạn release summary trung thực, nêu điều đã kiểm tra, gap, residual risk và điều kiện quyết định.

**Gợi ý:** Không chỉ nói 90% PASS. Nêu failure về tenant boundary, severity/impact, test IDs, phần NOT RUN, controls và người quyết định. Nếu failure chưa được xử lý, không coi tỷ lệ PASS tổng là căn cứ đủ để release.

### Bài 6 — Thiết kế kế hoạch cân bằng phạm vi

Chọn một thay đổi trong sản phẩm bạn biết. Lập bảng gồm:

- Risk/failure mode.
- Test condition ưu tiên.
- Sampling hoặc đại diện được chọn.
- Coverage đã đạt và gap.
- Residual risk và exposure.
- Controls/monitoring/rollback.
- Release message và người chấp nhận rủi ro.

**Gợi ý:** Chọn ít nhất một risk High chưa được test và giải thích tại sao test PASS khác không thể chứng minh risk đó an toàn.

## 18. Ghi nhớ

**Ưu tiên ca kiểm thử là cách chọn nơi đầu tư công sức trước; nó không phải bằng chứng rằng phần chưa kiểm thử an toàn.** Sampling giúp giảm số trường hợp phải chạy nhưng luôn có giới hạn theo cách chọn mẫu, phân bố dữ liệu và giả định về tính tương đương. Một tỷ lệ coverage hoặc PASS cao không xóa được gap ở rủi ro nghiêm trọng.

Hãy lập bản đồ phần đã kiểm tra và phần còn thiếu, đánh giá exposure và residual risk, nêu chất lượng cùng giới hạn của bằng chứng, rồi truyền đạt rõ các điều kiện release. Nếu quyết định chấp nhận rủi ro, cần có owner, rationale, controls và thời hạn xem lại. **Kết luận đáng tin không phải là khẳng định mọi thứ đều an toàn, mà là nói chính xác điều gì đã được xác minh, điều gì còn chưa biết và ai chịu trách nhiệm với rủi ro còn lại.**
