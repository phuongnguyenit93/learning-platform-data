# Sử dụng ma trận quyết định và phân tích độ nhạy

## 1. Ma trận giúp tổ chức thảo luận điều gì?

Một doanh nghiệp cần chọn giải pháp hỗ trợ duyệt phiếu chi phí. Hai ứng viên đã chứng minh các kiểm soát tối thiểu. Một bên có chi phí thấp hơn; bên còn lại có kết quả thao tác thuận tiện hơn trong bộ thử và kế hoạch triển khai ngắn hơn. Nếu chỉ hỏi “bên nào tốt nhất”, mỗi người có thể trả lời theo một ưu tiên khác nhau mà không nhận ra nguyên nhân bất đồng.

Ma trận quyết định làm rõ phương án được so sánh theo tiêu chí nào, dữ liệu nào được dùng, cách chuyển dữ liệu thành điểm và mức ưu tiên được dành cho từng tiêu chí. Phân tích độ nhạy kiểm tra kết luận có thay đổi khi trọng số, điểm hoặc giả định thay đổi hay không.

BA sử dụng hai công cụ này để hỗ trợ quyết định có căn cứ. Chúng không thay thế việc xác minh yêu cầu, kiểm tra quy trình, thẩm quyền quyết định hoặc nghiệm thu. Một phương án có tổng điểm cao chưa chắc đủ điều kiện nếu chưa chứng minh kiểm soát bắt buộc. Một thứ hạng cũng chưa phải là quyết định mua sắm hay bằng chứng về giá trị thực tế sau triển khai.

Sau bài học, người học có thể:

- Thiết kế ma trận có liên kết từ yêu cầu đến dữ liệu, điểm và kết luận.
- Loại hồ sơ chưa chứng minh đủ điều kiện trước khi chấm điểm ưu tiên.
- Tính điểm quy đổi, đọc các đóng góp và giải thích sự đánh đổi.
- Phân tích độ nhạy của trọng số với cách phân bổ lại được công khai.
- Phân biệt độ nhạy theo điểm, dữ liệu chi phí và điều kiện bắt buộc.
- Viết kiến nghị có điều kiện, nêu thông tin cần xác minh tiếp theo.

**Tình huống của bài:** dùng ba hồ sơ nhà cung cấp giả lập A, B, C cho luồng duyệt chi phí. Đây là tình huống lựa chọn nhà cung cấp độc lập với bài Fit-Gap so sánh hai phương án CRM. Không lấy giá, điểm hay kết luận của ca CRM để bổ sung vào ba hồ sơ này. Các báo giá, kế hoạch, kết quả thử và giả định dưới đây là dữ liệu học tập, không phải thông tin thị trường hoặc kết quả triển khai thật.

## 2. Sàng lọc và chấm điểm là hai quyết định khác nhau

Trước khi tạo bảng trọng số, cần tách:

| Tầng đánh giá | Câu hỏi | Cách sử dụng |
|---|---|---|
| Điều kiện bắt buộc | Hồ sơ đã chứng minh đủ điều kiện để tiếp tục chưa? | Kiểm tra từng điều kiện; không cho ưu điểm khác bù phần chưa đạt |
| Tiêu chí ưu tiên | Trong tập đủ điều kiện, sự khác nhau nào đáng được coi trọng? | Chấm theo thang và trọng số đã thống nhất |

Nếu một hồ sơ thiếu bằng chứng cho điều kiện bắt buộc tại thời điểm chốt, không đưa nó vào bảng điểm ưu tiên. Cần ghi đúng lý do “chưa chứng minh”, khác với “đã thử và không đáp ứng”. Giá thấp hoặc lịch ngắn không làm phần bằng chứng còn thiếu tự xuất hiện.

Nếu không có hồ sơ nào đủ điều kiện, kết quả cần báo là chưa có hồ sơ đủ điều kiện trong phạm vi hiện tại. Có thể mở rộng khảo sát, tìm cách đáp ứng khác hoặc đề nghị người có thẩm quyền xem lại một ràng buộc có thể thay đổi. Không chọn bên điểm cao nhất trong tập chưa đủ điều kiện rồi coi kiểm soát bắt buộc chỉ là một điểm trừ.

Nếu chỉ một hồ sơ đủ điều kiện, không cần tạo đối thủ giả để có bảng xếp hạng. Vẫn phải phân tích tính khả thi, giá trị và công việc còn lại của hồ sơ đó. Có một ứng viên không đồng nghĩa phải chọn ứng viên đó.

## 3. Chuẩn bị cơ sở so sánh trước khi cho điểm

Một ma trận có ích cần một phạm vi đủ đồng nhất. Mỗi phương án phải được mô tả bằng kết quả cần đạt, nhóm người dùng, chức năng, tích hợp, dữ liệu, trách nhiệm và thời gian xem xét.

Các việc cần làm trước khi chấm:

1. Xác nhận vấn đề nghiệp vụ và quyết định cần hỗ trợ.
2. Xác định tập phương án và phiên bản đang được xét.
3. Thống nhất điều kiện bắt buộc cùng bằng chứng tối thiểu.
4. Chọn tiêu chí ưu tiên có liên quan đến kết quả mong muốn.
5. Định nghĩa thước đo, hướng tốt hơn, thang điểm và cách xử lý thông tin thiếu.
6. Thống nhất trọng số trước khi xem kết quả tổng.
7. Xác định các giả định cần kiểm tra bằng độ nhạy.

Ví dụ, không so tổng chi phí ba năm của A với giá giấy phép một năm của C. Không so lịch của A gồm chuyển dữ liệu với lịch của C chưa tính công việc đó. Không dùng một buổi thử có người hướng dẫn cho bên này và một buổi không hướng dẫn cho bên kia mà vẫn coi số nhiệm vụ hoàn thành là tương đương.

Một bản ghi bằng chứng nên có mã, nguồn, ngày hoặc mốc thu thập, phiên bản, môi trường, dữ liệu, người quan sát và giới hạn. Dữ liệu có thể dùng để chấm điểm khi phạm vi đủ rõ; một tuyên bố “dễ dùng” chưa phải thước đo.

## 4. Thiết kế tiêu chí tránh đếm trùng và tránh mơ hồ

Một tiêu chí nên có tên, lý do nghiệp vụ, hướng tốt hơn, dữ liệu đầu vào và quy tắc chấm. Các tiêu chí cần đủ phân biệt để mỗi phần đóng góp có ý nghĩa.

| Cách viết dễ gây hiểu nhầm | Cách làm rõ |
|---|---|
| “Giải pháp toàn diện” | Chỉ ra yêu cầu hoặc năng lực nào cần đánh giá |
| “Chi phí thấp” | Xác định cùng phạm vi chi phí, kỳ so sánh, đơn vị và khoản chưa biết |
| “Triển khai nhanh” | Xác định mốc bắt đầu, kết thúc, nguồn lực, phụ thuộc và công việc bao gồm |
| “Dễ dùng” | Dùng bộ nhiệm vụ, điều kiện thử và tiêu chí hoàn thành |
| “Dễ bảo trì” | Xác định hiện vật, vai trò và hoạt động bảo trì cần chứng minh |

Cần kiểm tra quan hệ giữa các tiêu chí. Nếu “chi phí ba năm” đã gồm nhân lực bảo trì, việc cho thêm điểm ở “ít công sức bảo trì” có thể phản ánh hai khía cạnh khác nhau, nhưng phải nói rõ khía cạnh còn lại là gì. Nếu cả hai chỉ thưởng cho đúng cùng một khoản tiết kiệm, nhóm đang tính hai lần một lợi ích.

Cũng không dùng “số yêu cầu đạt” như tiêu chí có thể bù cho yêu cầu bắt buộc chưa đạt. Tầng bắt buộc phải được xét riêng. Phần vượt mức tối thiểu có thể được ưu tiên nếu được định nghĩa rõ.

Một phương án bị phương án khác bằng hoặc tốt hơn ở mọi tiêu chí ưu tiên, và tốt hơn ở ít nhất một tiêu chí, có thể được nhận diện là bị trội trong chính bộ tiêu chí và bằng chứng đó. Tuy nhiên, nếu chi phí hoặc yêu cầu quan trọng còn thiếu khỏi mô hình, nhận xét này cũng bị giới hạn. Không dùng nó để bỏ qua việc xác định phạm vi.

## 5. Hiểu giả định của phép cộng điểm

Trong bài, dùng trọng số theo thang 100 và điểm đánh giá từ 0 đến 5:

**Điểm quy đổi của một tiêu chí = trọng số × điểm đánh giá / 5.**

**Tổng điểm phương án = tổng các điểm quy đổi.**

Nếu tổng trọng số bằng 100, điểm đánh giá không vượt 5, tổng điểm quy đổi không vượt 100. Nếu dùng trọng số dạng tỷ lệ có tổng bằng 1, phải điều chỉnh công thức và đơn vị trình bày cho nhất quán, không trộn hai dạng.

Phép cộng có trọng số cho phép điểm yếu ở tiêu chí ưu tiên này được bù bằng điểm mạnh ở tiêu chí ưu tiên khác. Tổ chức cần chấp nhận kiểu đánh đổi đó. Những hành vi không được phép bù trừ phải ở tầng bắt buộc hoặc được diễn đạt bằng quy tắc khác.

Thang 1–5 không tự nhiên có khoảng cách bằng nhau. Khi cộng điểm, nhóm đang giả định rằng các bước trong thang đã được thiết kế đủ phù hợp để biểu diễn mức ưu tiên. Vì vậy, cần thống nhất nội dung các mức, giữ dữ liệu gốc và kiểm tra độ nhạy thay vì gọi điểm tổng là một sự thật khách quan.

Trọng số phụ thuộc cả nội dung và khoảng biến thiên của thang. Một tiêu chí 30 điểm không có nghĩa “quan trọng hơn tiêu chí 20 điểm đúng 1,5 lần” trong mọi tình huống. Nếu thay đổi thang từ một chênh lệch nhỏ sang một chênh lệch rất lớn, cần xem lại trọng số và sự đánh đổi mà mô hình thể hiện.

Giữ số chưa làm tròn trong tính toán và chỉ làm tròn ở bước trình bày. Khi hai tổng rất gần nhau, không tạo cảm giác chính xác hơn dữ liệu bằng nhiều chữ số thập phân.

## 6. Dữ kiện nghiệp vụ và điều kiện bắt buộc của ca giả lập

Quy tắc duyệt phiếu chi phí:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương; không chấp nhận 0, số âm hoặc phần thập phân, và không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung trước khi chọn hoặc tạo cấp duyệt.
3. Khi hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp hoặc giao hàng chờ chưa phải là người có thẩm quyền đã duyệt. Phép thử phân cấp không được báo thành kết quả phê duyệt.

Các giả định bổ sung dùng riêng cho bài:

- Cùng 150 người dùng, cùng phạm vi chức năng, tích hợp, hỗ trợ và đào tạo.
- Xem xét chi phí ba năm; mức trần 950 triệu đồng được giả định là giới hạn cứng do người có thẩm quyền xác nhận.
- Các mức phí cố định trong kỳ; chưa xét thuế, lạm phát hoặc chiết khấu.
- Chưa có hạn chót cứng về lịch triển khai. Lịch là tiêu chí ưu tiên sau sàng lọc.
- Các bên được xét tại cùng mốc chốt bằng chứng T0. Đây là ký hiệu mốc của bài, không phải một ngày thực tế được cung cấp.

### Điều kiện sàng lọc

| Mã | Nội dung | Bằng chứng tối thiểu |
|---|---|---|
| G1 | Đúng quy tắc và thứ tự kiểm soát | Bộ thử đầu vào sai, thiếu chứng từ và ngưỡng duyệt; dấu vết chứng minh chưa chọn cấp khi phải dừng |
| G2 | Có dữ liệu tính và kiểm tra số đo | Mã phiếu, trạng thái đủ điều kiện, cấp giao đầu, lịch sử sửa, thời điểm giao và bắt đầu nếu có; phân biệt chưa bắt đầu với thiếu mốc |
| G3 | Chi phí ba năm không quá 950 triệu đồng trong cùng phạm vi | Bảng đủ cấu phần bắt buộc, xác nhận khoản gồm hoặc không gồm và giả định |

Mức trần 950 triệu là ràng buộc giả lập của lựa chọn nhà cung cấp. Nó không liên quan đến ngưỡng 20 triệu dùng chọn cấp cho từng phiếu. Không dùng hai con số cho lẫn đối tượng.

### Bộ thử G1 được dùng trong hồ sơ

| Mã | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| Q01 | 0 | Thiếu | Từ chối về số tiền; không chọn cấp |
| Q02 | -10.000 | Đủ | Từ chối về số tiền; không chọn cấp |
| Q03 | 10.000.000,5 | Đủ | Từ chối vì không nguyên; không làm tròn và không chọn cấp |
| Q04 | 10.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp |
| Q05 | 20.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp |
| Q06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| Q07 | 20.000.000 | Đủ | Chọn giám đốc |
| Q08 | 20.000.001 | Đủ | Chọn giám đốc |

Với Q04–Q05, ảnh màn hình cuối trống cấp chưa đủ. Cần biết có từng tạo cấp rồi xóa hay không. Nếu đã tạo rồi trả lại, đó là sai thứ tự, dù trạng thái cuối là trả lại.

## 7. Ba hồ sơ và kết quả sàng lọc

### Chi phí trong phạm vi chung

Đơn vị: triệu đồng. Các khoản trả một lần không trùng nhau hoặc nằm trong phí hằng năm.

| Khoản mục | A | B | C |
|---|---:|---:|---:|
| Thiết lập, cấu hình và tích hợp, một lần | 150 | 120 | 200 |
| Thuê bao và hỗ trợ, mỗi năm | 150 | 140 | 180 |
| Nhân lực nội bộ quy đổi, tổng ba năm | 100 | 80 | 120 |
| Kết thúc sử dụng và bàn giao dữ liệu, một lần | 50 | 30 | 40 |
| **Tổng ba năm** | **150 + 150 × 3 + 100 + 50 = 750** | **120 + 140 × 3 + 80 + 30 = 650** | **200 + 180 × 3 + 120 + 40 = 900** |

Không có khoản bắt buộc chưa xác định trong mô hình giả lập này. Khi làm thật, khoản chưa rõ phải được làm rõ hoặc biểu diễn bằng giả định và giới hạn phù hợp, không tự coi bằng 0.

### Bằng chứng và kết quả

| Hồ sơ | G1 | G2 | G3 | Quyết định tại T0 |
|---|---|---|---|---|
| A | Đã chạy Q01–Q08, có dấu vết phù hợp | Đã xuất và đối chiếu được bộ kiểm tra dữ liệu | 750 ≤ 950, đạt | Đủ điều kiện vào ma trận ưu tiên |
| B | Chưa thử Q03, thiếu dấu vết thứ tự ở Q05 | Đã xuất và đối chiếu được bộ kiểm tra dữ liệu | 650 ≤ 950, đạt | Chưa chứng minh đủ G1; loại khỏi vòng chấm hiện tại |
| C | Đã chạy Q01–Q08, có dấu vết phù hợp | Đã xuất và đối chiếu được bộ kiểm tra dữ liệu | 900 ≤ 950, đạt | Đủ điều kiện vào ma trận ưu tiên |

B rẻ nhất nhưng chưa được chấm. Không gán điểm 0 cho G1 rồi cho giá thấp kéo tổng lên. Kết luận về B chỉ là chưa đủ bằng chứng tại T0, không phải khẳng định sản phẩm chắc chắn không thể thực hiện.

Nếu cho bổ sung bằng chứng, cần quy tắc mở lại, mốc và cơ hội nhất quán cho các bên. Một cuộc hẹn thử sau T0 chưa làm B đủ điều kiện. Chỉ khi có bằng chứng đạt theo vòng được phép mới cập nhật kết luận.

Các kết quả A và C ở đây chỉ bao phủ điều kiện giả lập của vòng. Chúng chưa phải đánh giá đầy đủ cho ký kết hoặc triển khai thật.

## 8. Thiết lập ma trận ưu tiên của A và C

Bốn tiêu chí và trọng số được giả định đã thống nhất trước khi tính tổng:

| Tiêu chí | Trọng số | Thang điểm giả lập |
|---|---:|---|
| K1. Chi phí ba năm | 30 | 5 nếu không quá 750; 4 nếu trên 750 đến 825; 3 nếu trên 825 đến 900; 2 nếu trên 900 đến 925; 1 nếu trên 925 đến 950. Đơn vị triệu đồng. Vượt 950 không qua G3 |
| K2. Khả dụng trên bộ 10 nhiệm vụ | 25 | Không có hướng dẫn trong lúc làm: 5 nếu hoàn thành 9–10; 4 nếu 7–8; 3 nếu 5–6; 2 nếu 3–4; 1 nếu 1–2; 0 nếu không hoàn thành nhiệm vụ nào |
| K3. Lịch triển khai có căn cứ | 25 | Kế hoạch đủ phạm vi và phụ thuộc: 5 nếu không quá 6 tuần; 4 nếu 7–8; 3 nếu 9–10; 2 nếu 11–12; 1 nếu trên 12. Không có kế hoạch làm căn cứ thì chưa chấm |
| K4. Chuẩn bị bảo trì quy tắc | 20 | Một điểm cho mỗi hạng mục có bằng chứng trong danh sách năm hạng mục dưới đây, tối đa 5 |
| **Tổng trọng số** | **100** | |

Năm hạng mục K4 là: hướng dẫn thay đổi quy tắc; quản lý phiên bản cấu hình; diễn tập khôi phục; nhân sự nội bộ thực hiện bài thay đổi mẫu; người dự phòng được xác nhận. Cách cộng một điểm cho mỗi hạng mục là giả định tiện dùng của mô hình, không khẳng định mọi hạng mục có tác động vận hành giống nhau trong mọi tổ chức.

Bộ nhiệm vụ K2 phải dùng điều kiện tương đương, nêu người tham gia, mức quen thuộc và cách xác nhận hoàn thành. Kết quả bộ mẫu không phải tỷ lệ thành công chắc chắn của mọi người dùng tương lai. K3 dựa trên kế hoạch, chưa là bằng chứng dự án đã hoàn thành đúng lịch.

### Dữ liệu đầu vào và điểm

| Tiêu chí | Dữ kiện A | Điểm A | Dữ kiện C | Điểm C |
|---|---|---:|---|---:|
| K1 | 750 triệu đồng | 5 | 900 triệu đồng | 3 |
| K2 | Hoàn thành 6/10 nhiệm vụ | 3 | Hoàn thành 9/10 nhiệm vụ | 5 |
| K3 | Kế hoạch 10 tuần | 3 | Kế hoạch 8 tuần | 4 |
| K4 | Có bằng chứng 4/5 hạng mục | 4 | Có bằng chứng 4/5 hạng mục | 4 |

Cả hai chưa xác nhận người dự phòng trong dữ liệu giả lập. Đó là phần cần tiếp tục làm rõ, chưa được biến thành hạng mục đã chứng minh. Nếu tổ chức quyết định nó phải là điều kiện bắt buộc trước vòng này, cần sửa bộ điều kiện có thẩm quyền và đánh giá lại, không giữ nguyên mô hình rồi âm thầm loại một bên.

## 9. Tính điểm và đọc các đóng góp

| Tiêu chí | Trọng số | A: điểm đánh giá | A: quy đổi | C: điểm đánh giá | C: quy đổi |
|---|---:|---:|---:|---:|---:|
| K1 | 30 | 5 | 30 × 5/5 = 30 | 3 | 30 × 3/5 = 18 |
| K2 | 25 | 3 | 25 × 3/5 = 15 | 5 | 25 × 5/5 = 25 |
| K3 | 25 | 3 | 25 × 3/5 = 15 | 4 | 25 × 4/5 = 20 |
| K4 | 20 | 4 | 20 × 4/5 = 16 | 4 | 20 × 4/5 = 16 |
| **Tổng** | **100** | | **76** | | **79** |

C đứng trước A **3 điểm** theo mô hình gốc. Đọc theo từng đóng góp:

- A hơn C 12 điểm quy đổi ở chi phí.
- C hơn A 10 điểm ở khả dụng và 5 điểm ở lịch.
- K4 bằng nhau nên không tạo khác biệt thứ hạng trong hai hồ sơ hiện tại.

Tổng lợi thế của C ở K2 và K3 là 15, lớn hơn bất lợi 12 ở K1, nên C hơn 3 điểm. Điều này giúp người quyết định thấy rõ sự đánh đổi, thay vì chỉ nhìn hàng tổng.

A không bị C tốt hơn ở mọi tiêu chí vì A có chi phí thấp hơn. C cũng không bị A tốt hơn ở mọi tiêu chí vì C có bằng chứng thuận tiện thao tác hơn trong bộ thử và lịch kế hoạch ngắn hơn. Cả hai vẫn là những lựa chọn có điểm mạnh khác nhau.

Không diễn giải 79 điểm thành 79% xác suất thành công. Chênh lệch 3 điểm không phải mức chênh lệch lợi ích tiền tệ, không có ý nghĩa thống kê tự phát và chưa chứng minh C mang lại hiệu quả thực tế cao hơn A. Nó chỉ là kết quả của dữ liệu, thang và ưu tiên đang sử dụng.

Nếu dùng bảng tính, có thể tính mỗi cột quy đổi bằng trọng số nhân điểm chia 5 rồi cộng. Giữ riêng bảng dữ liệu gốc, bảng thang chấm và bảng trọng số để người khác kiểm tra được nguồn của từng con số. Không gõ lại tổng bằng tay như một giá trị không có liên kết.

## 10. Phân tích độ nhạy theo trọng số: phải nói cách phân bổ lại

Tăng trọng số chi phí lên 40 sẽ làm tổng vượt 100 nếu giữ nguyên mọi trọng số khác. Cần công khai lấy 10 điểm trọng số từ đâu. Mỗi cách lấy lại thể hiện một thay đổi ưu tiên khác nhau.

### Cách 1: thay một trọng số, phân bổ lại các phần còn lại theo tỷ lệ cũ

Gọi trọng số K1 mới là x. Ba trọng số còn lại ban đầu có tỷ lệ 25:25:20, tổng 70. Để giữ tỷ lệ đó và tổng bằng 100:

- K2 mới = (100 − x) × 25/70.
- K3 mới = (100 − x) × 25/70.
- K4 mới = (100 − x) × 20/70.

Giữ nguyên điểm đánh giá và mọi điều kiện bắt buộc. Kết quả tính không làm tròn trung gian:

| Trọng số K1 | K2 | K3 | K4 | Tổng điểm A | Tổng điểm C | Kết quả |
|---:|---:|---:|---:|---:|---:|---|
| 20 | 28,57 | 28,57 | 22,86 | 72,57 | 81,71 | C đứng trước |
| 30 | 25 | 25 | 20 | 76 | 79 | C đứng trước |
| 40 | 21,43 | 21,43 | 17,14 | 79,43 | 76,29 | A đứng trước |

Trọng số và điểm ở các hàng có số thập phân chỉ được làm tròn khi trình bày; phép tính dùng giá trị đầy đủ. Với ba kịch bản này, kết luận thay đổi khi mức coi trọng chi phí tăng đủ lớn.

### Cách 2: chuyển trọng số theo một ưu tiên cụ thể

Nếu tổ chức muốn tăng K1 từ 30 lên 40 bằng cách giảm K2 và K3 mỗi tiêu chí 5, giữ K4 bằng 20, trọng số sẽ là **40–20–20–20**.

- A = 40 + 12 + 12 + 16 = **80**.
- C = 24 + 20 + 16 + 16 = **76**.

Kết quả này khác 79,43 và 76,29 ở cách phân bổ tỷ lệ. Cả hai phép tính đều có thể đúng về số học nhưng mô tả hai kịch bản ưu tiên khác nhau. Không chỉ ghi “tăng chi phí lên 40” mà bỏ cách điều chỉnh các phần còn lại.

## 11. Tìm ngưỡng đổi thứ hạng theo mô hình đã xác định

Dùng đúng cách phân bổ tỷ lệ ở mục 10, có thể tìm trọng số K1 làm A và C bằng điểm.

Chênh lệch điểm đánh giá A trừ C theo K1–K4 là **2, −2, −1, 0**. Với trọng số K1 là x:

**Điểm A − điểm C = [2x − 2 × (100 − x) × 25/70 − (100 − x) × 25/70] / 5.**

K4 không xuất hiện trong phần chênh lệch vì hai hồ sơ cùng điểm K4, dù vẫn có mặt trong tổng điểm riêng của mỗi hồ sơ.

Rút gọn:

**Điểm A − điểm C = (43x − 1.500) / 70.**

Hai bên bằng điểm khi:

**x = 1.500/43 ≈ 34,88.**

Theo đúng mô hình và cách phân bổ này:

- K1 dưới khoảng 34,88: C đứng trước A.
- K1 bằng ngưỡng: hai bên đồng điểm.
- K1 trên khoảng 34,88: A đứng trước C.

Đây là ngưỡng số học của mô hình, không phải một mốc khách quan của doanh nghiệp. Không nên hiểu tổ chức có thể xác định sự ưu tiên chính xác đến hai chữ số thập phân. Giá trị thực hành của kết quả là: chỉ cần trọng số chi phí tăng từ 30 lên gần 35, với những phần khác giảm theo tỷ lệ, thứ tự có thể đảo.

Ngưỡng này không dùng được nếu thay cách phân bổ trọng số, thay điểm, thay thang hoặc thêm tiêu chí. Nó cũng không nói rằng B đủ điều kiện ở bất kỳ x nào. B đã bị loại ở tầng bắt buộc trước khi xét trọng số.

Nếu đồng điểm, cần dùng quy tắc đã thống nhất hoặc thu thập thêm thông tin có ích. Không tự đặt một chữ số lẻ trong trọng số chỉ để làm ứng viên được ưa thích đứng trước.

## 12. Độ nhạy theo điểm và độ tin cậy của bằng chứng

Thay trọng số kiểm tra ưu tiên; thay điểm kiểm tra tác động của cách đánh giá hoặc bằng chứng. Hai việc cần ghi riêng.

### Một kịch bản điểm khả dụng thận trọng hơn

Giữ mô hình gốc. Giả định để phân tích, trong một đợt thử khác có điều kiện được xác nhận là phù hợp hơn với nhóm sử dụng dự kiến, C chỉ được điểm K2 bằng 4 thay vì 5. Đây là kịch bản học tập, chưa phải dữ liệu quan sát mới và không được dùng để xóa kết quả 9/10 ban đầu.

- K2 quy đổi của C giảm từ 25 xuống 20.
- Tổng C giảm từ 79 xuống **74**.
- A giữ **76**, nên A đứng trước.

Kết luận này cho thấy bằng chứng khả dụng có thể ảnh hưởng thứ hạng. Bước tiếp theo có thể là làm rõ độ đại diện của bộ nhiệm vụ, người thử và điều kiện thực hiện. Không được thay điểm chỉ vì nhóm muốn kết quả khác; cần căn cứ hoặc ghi đúng là kịch bản giả định.

### Khoảng điểm khi một thông tin đang được xác minh

Xét độc lập một tình huống thay đổi: bằng chứng K4 của C không còn đủ để xác nhận điểm 4 trong phạm vi mới. Giả định tổ đánh giá có căn cứ giới hạn điểm có thể từ 3 đến 5; các điểm khác của C giữ nguyên.

K1–K3 của C đóng góp 18 + 25 + 20 = **63**. Với K4 trọng số 20:

- Nếu K4 = 3, tổng C = 63 + 12 = **75**.
- Nếu K4 = 5, tổng C = 63 + 20 = **83**.

Khoảng 75–83 đi qua điểm A là 76, nên chưa thể xác định một thứ tự vững trước phần thông tin này. Đây không phải khoảng tin cậy thống kê và không chứa xác suất. Nó chỉ biểu diễn các giá trị được giả định có thể xảy ra trong phân tích.

Không dùng khoảng điểm để vượt qua điều kiện bắt buộc. Nếu phần chưa xác minh là G1, hồ sơ không được coi đủ điều kiện tại mốc chốt, thay vì được đưa vào bảng điểm với một khoảng tổng hấp dẫn.

## 13. Độ nhạy theo dữ liệu gốc và giới hạn của thang bậc

Điểm có thể không đổi dù dữ liệu gốc thay đổi. Với K1, cả 880 và 900 triệu đồng đều thuộc mức 3. Thang bậc làm một khoảng giá được xem như cùng mức ưu tiên trong mô hình.

Xét độc lập hai kịch bản chi phí của C, giữ mọi dữ kiện khác theo mô hình gốc:

| Kịch bản | Chi phí C | G3 | Điểm K1 C | Tổng C | So với A = 76 |
|---|---:|---|---:|---:|---|
| Gốc | 900 | Đạt | 3 | 79 | C đứng trước |
| Chi phí được xác nhận giảm | 880 | Đạt | 3 | 79 | Thứ hạng không đổi trong thang bậc |
| Chi phí được xác nhận tăng | 920 | Đạt | 2 | 73 | A đứng trước |

Không đổi điểm ở 880 không có nghĩa giảm 20 triệu đồng không có giá trị. Nó cho thấy độ phân giải của thang đang sử dụng. Tương tự, một thay đổi rất nhỏ quanh ranh giới 900 có thể tạo bước nhảy điểm lớn hơn mức thay đổi dữ liệu gốc gợi ra.

Khi ranh giới thang ảnh hưởng mạnh đến quyết định, nhóm nên xem lại liệu các mức có diễn đạt đúng ưu tiên không. Có thể cân nhắc thang mịn hơn hoặc một hàm giá trị được thống nhất, nhưng phải ghi phiên bản và đánh giá lại nhất quán, không sửa riêng một ô để đổi người thắng.

Không tự dùng chuẩn hóa theo giá thấp nhất và cao nhất của tập ứng viên mà không xem tác động. Nếu điểm phụ thuộc các cực trị trong tập hiện tại, thêm hoặc bỏ một phương án có thể đổi điểm những bên còn lại dù dữ liệu gốc của họ không đổi. Cần công khai cách tính và kiểm tra nếu sử dụng phương pháp đó.

Bài dùng các mức chi phí cố định được xác định trước để dễ đọc và đối chiếu. Đó là một lựa chọn mô hình có giới hạn, không phải cách đúng duy nhất.

## 14. Đổi điều kiện bắt buộc không phải chỉ đổi điểm

Xét độc lập việc người có thẩm quyền xác nhận giảm giới hạn chi phí từ 950 xuống **850 triệu đồng**, giữ dữ liệu gốc A = 750, B = 650, C = 900.

- A vẫn đạt G3 và đã có bằng chứng G1–G2.
- C không còn đạt G3 nên không nằm trong tập đủ điều kiện.
- B đạt giới hạn giá nhưng vẫn chưa chứng minh G1.

Chỉ A đủ điều kiện theo dữ liệu hiện tại. Không lấy điểm 79 cũ để cho C vượt giới hạn 850; cũng không đưa B vào để có đủ hai hồ sơ.

Đây là thay đổi tập phương án được phép so sánh, khác với việc tăng trọng số chi phí để thay mức ưu tiên giữa những bên vẫn đủ điều kiện. Cần lưu căn cứ, người xác nhận, phiên bản điều kiện và kết quả đánh giá lại.

Tương tự, nếu xuất hiện bằng chứng cho thấy một cấu hình tạo cấp trước khi trả lại phiếu thiếu chứng từ, phải xử lý ở G1. Không coi đó chỉ là giảm một điểm thuận tiện. Quy tắc nghiệp vụ đã cho không được đánh đổi bằng giá hoặc tiến độ.

Mọi thay đổi điều kiện phải được áp dụng nhất quán cho các phương án bị ảnh hưởng. Không đổi ràng buộc riêng cho một hồ sơ và vẫn trình bày như các bên đang được xét trên cùng cơ sở.

## 15. Kiểm tra ý nghĩa số đo nghiệp vụ trước khi đưa vào ma trận

Nếu dùng “giảm thời gian chờ” hoặc “tỷ lệ sai cấp” làm dữ liệu ưu tiên trong một vòng đánh giá khác, BA phải có định nghĩa và bằng chứng. Trong ca hiện tại, đây là nội dung G2 về khả năng đo, không có điểm cải thiện thực tế nào được giả định.

### Thời gian chờ

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Khi sửa cấp, không đặt lại mốc giao đầu để xóa phần chờ trước sửa. Không dùng thời điểm hoàn tất thay bắt đầu. Phiếu chưa bắt đầu cần báo số lượng và tuổi hàng chờ tại mốc chốt; phiếu đã bắt đầu nhưng thiếu mốc cần báo dữ liệu thiếu, không gán 0.

Thời gian chuẩn bị hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ thuộc khoảng khác và cần đo riêng nếu đánh giá toàn trình.

### Tỷ lệ sai cấp

**Số phiếu đủ điều kiện bị giao sai cấp ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi ban đầu. Phiếu chưa đủ điều kiện mà vẫn bị giao là lỗi kiểm soát đầu vào, báo riêng và không nằm trong mẫu số này. Mẫu số 0 thì tỷ lệ chưa xác định, không ghi 0%.

### Ví dụ nhỏ độc lập với hồ sơ A, B, C

Dữ liệu giả lập cùng ngày, dùng phút lịch, chốt 10:00:

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao | Bắt đầu | Trạng thái tại mốc chốt |
|---|---:|---|---|---|---|---|
| P01 | 10.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 | Sửa sang giám đốc lúc 09:12 rồi bắt đầu |
| P03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| P04 | 12.000.000 | Thiếu | Trưởng bộ phận | 09:20 | — | Chưa bắt đầu, không đủ điều kiện |

Có 3 phiếu đủ điều kiện đã giao, 1 sai cấp ở lần đầu: tỷ lệ 1/3, xấp xỉ **33,33%**. Hai khoảng chờ tính được là 10 và 20 phút, trung bình **15 phút**. Có 1 phiếu đủ điều kiện chưa bắt đầu là P03, tuổi chờ **50 phút**. P04 là 1 lỗi kiểm soát đầu vào cần báo riêng.

Trung bình 15 phút không đại diện đầy đủ cho cả ba phiếu đủ điều kiện vì P03 vẫn đang chờ. Không có cơ sở dùng mẫu này để cho một nhà cung cấp điểm cao về hiệu quả, vì đây là nhật ký minh họa độc lập, không có thiết kế so sánh hoặc dữ liệu tác động của nhà cung cấp.

Một ma trận tính đúng công thức vẫn có thể dẫn đến kết luận sai nếu số đo đầu vào sai nghĩa, chọn mẫu thiên lệch hoặc bỏ dữ liệu thiếu. Đối soát bằng dữ liệu nguồn và mã phiếu phải đi cùng việc hiểu quy trình tạo sự kiện.

## 16. Chọn thông tin cần xác minh tiếp theo

Phân tích độ nhạy giúp định hướng công việc BA:

| Phát hiện | Việc tiếp theo có thể có ích |
|---|---|
| Thứ hạng đổi gần mức trọng số chi phí 35 | Xác nhận tổ chức thực sự coi trọng chi phí so với khả dụng và lịch đến đâu |
| C giảm một điểm K2 thì A đứng trước | Kiểm tra độ đại diện của bộ nhiệm vụ, người thử và điều kiện sử dụng |
| Khoảng điểm K4 của C đi qua điểm A | Bổ sung bằng chứng bảo trì trước khi kết luận chắc về thứ tự |
| Chi phí gần ranh giới thang làm thứ hạng đổi | Xác nhận cấu phần giá và xem thang có diễn đạt đúng ưu tiên không |
| Một hồ sơ thiếu G1 | Hoàn thành kiểm chứng bắt buộc nếu vòng cho phép; không ưu tiên chấm thêm phần có thể bù |

Không phải mọi thông tin thiếu đều có giá trị như nhau cho quyết định. Thông tin có khả năng đổi tập đủ điều kiện hoặc đổi sự đánh đổi quan trọng thường đáng làm rõ hơn một chi tiết không ảnh hưởng kết luận. Tuy nhiên, không gán giá trị tiền tệ cho việc thu thập thêm bằng chứng khi chưa có mô hình phù hợp.

Có thể giới hạn việc phân tích độ nhạy vào các giả định quan trọng và phạm vi có căn cứ. Không cần tạo hàng trăm kịch bản tùy ý rồi đếm số lần mỗi bên thắng như thể đó là xác suất thành công. Nếu không có phân phối xác suất có cơ sở, tần suất xuất hiện trong tập kịch bản tự chọn chỉ phản ánh cách chọn kịch bản.

## 17. Viết kết luận có điều kiện

Một báo cáo nên trình bày kết quả gốc, các yếu tố làm thứ tự thay đổi, bằng chứng còn thiếu và quyết định tiếp theo cần hỗ trợ.

Ví dụ trong ca giả lập:

> A và C đã chứng minh các điều kiện tối thiểu của vòng hiện tại; B chưa được chấm do thiếu bằng chứng G1. Với trọng số 30–25–25–20, C đạt 79 điểm, A đạt 76. C có lợi thế trong bộ thử khả dụng và kế hoạch ngắn hơn; A có chi phí ba năm thấp hơn 150 triệu đồng. Thứ tự đổi nếu trọng số chi phí tăng qua khoảng 34,88 khi các phần khác giảm theo tỷ lệ, hoặc nếu điểm khả dụng của C trong kịch bản thận trọng giảm từ 5 xuống 4. Cần xác nhận mức ưu tiên và chất lượng bằng chứng trước khi kiến nghị lựa chọn cuối cùng.

Giới hạn cần đi cùng đoạn đó: ngưỡng 34,88 là kết quả mô hình, không phải mức ưu tiên đo chính xác của tổ chức; kịch bản điểm thận trọng chưa phải quan sát mới; lịch là kế hoạch; điểm tổng chưa chứng minh lợi ích sau triển khai.

Có thể kiến nghị ưu tiên một hồ sơ cho phép thử tiếp theo với điều kiện rõ ràng. Không gọi việc đó là đã phê duyệt mua hoặc đã nghiệm thu. Người có thẩm quyền vẫn cần xem chi phí, nguồn lực, rủi ro và các yêu cầu còn lại trong phạm vi quyết định thật.

## 18. Bài tập thực hành

Hãy hoàn thành đề trước khi xem mục tự đối chiếu. Mọi bài tập dùng dữ liệu giả lập đã nêu; các thay đổi được xét độc lập trừ khi đề nói rõ kết hợp.

### Bài tập 1 — Kiểm tra cơ sở trước khi tính

Một nhóm đưa cả A, B, C vào ma trận và cho B điểm 0 ở quy tắc duyệt, nhưng điểm 5 ở chi phí. Hãy chỉ ra vấn đề, nêu kết luận về B tại T0 và cách sửa cấu trúc bảng.

### Bài tập 2 — Tính ma trận gốc

Dùng trọng số 30–25–25–20, điểm A là 5–3–3–4 và điểm C là 3–5–4–4:

1. Tính điểm quy đổi từng ô và tổng mỗi hồ sơ.
2. Xác định tiêu chí tạo lợi thế cho mỗi bên.
3. Viết hai câu kết luận mà không diễn giải điểm như xác suất hoặc tiền lợi ích.

### Bài tập 3 — Đổi trọng số có quy tắc

Tăng K1 lên 40, giữ tỷ lệ K2:K3:K4 bằng 25:25:20.

1. Tính trọng số mới.
2. Tính tổng A và C.
3. So sánh với kịch bản 40–20–20–20.
4. Giải thích vì sao không thể chỉ nói “tăng trọng số chi phí lên 40” mà bỏ cách phân bổ lại.

### Bài tập 4 — Ngưỡng đổi thứ hạng

Giữ điểm gốc và dùng phân bổ theo tỷ lệ của mục 10. Viết biểu thức chênh lệch A trừ C theo trọng số chi phí x và tìm điểm bằng nhau. Nêu giới hạn khi sử dụng ngưỡng này trong thảo luận với người quyết định.

### Bài tập 5 — Độ nhạy theo điểm

Giữ trọng số gốc. Xét độc lập:

- Kịch bản C có K2 = 4 thay vì 5.
- Kịch bản K4 của C chỉ biết trong khoảng 3–5, các điểm khác giữ gốc.

Tính kết quả và nêu thông tin cần xác minh. Có được gọi khoảng điểm là khoảng tin cậy thống kê hay dùng nó để cho B qua G1 không?

### Bài tập 6 — Dữ liệu gốc và ràng buộc

Xét độc lập hai thay đổi:

1. Chi phí C được xác nhận là 920 triệu đồng, giới hạn vẫn 950.
2. Giới hạn ngân sách giảm xuống 850 triệu đồng, dữ liệu chi phí giữ gốc A = 750, B = 650, C = 900.

Với mỗi trường hợp, xác định tập đủ điều kiện và kết quả so sánh có thể thực hiện. Nêu vì sao không xử lý cả hai bằng một điểm trừ giống nhau.

### Bài tập 7 — Kiểm tra số đo

Dùng P01–P04 ở mục 15, tính tỷ lệ sai cấp, trung bình chờ của phiếu đủ điều kiện có đủ mốc, tuổi chờ của phiếu đủ điều kiện chưa bắt đầu và số lỗi đầu vào. Nêu vì sao không dùng trung bình này để cho A hoặc C điểm hiệu quả.

### Bài tập 8 — Viết kiến nghị tiếp theo

Viết một đoạn kiến nghị không quá 150 từ gồm kết quả gốc, một kết quả độ nhạy quan trọng, việc cần kiểm chứng và giới hạn. Không tuyên bố đã chọn mua hoặc đã triển khai thành công.

## 19. Gợi ý tự đối chiếu

### Bài tập 1

G1 là điều kiện bắt buộc nên phải tách khỏi cơ chế bù trừ. B chưa chứng minh G1 tại T0; không đưa vào tập chấm ưu tiên, dù tổng giá 650 triệu thấp nhất.

Giữ bảng sàng lọc A–B–C riêng, ghi phần thiếu của B, rồi chỉ chấm A và C. Không kết luận B chắc chắn không thể đáp ứng khi bằng chứng hiện có chỉ cho biết chưa kiểm chứng đủ.

### Bài tập 2

A có các đóng góp 30, 15, 15, 16, tổng 76. C có 18, 25, 20, 16, tổng 79.

A hơn 12 ở chi phí; C hơn 10 ở khả dụng và 5 ở lịch; bảo trì bằng nhau. C đứng trước 3 điểm theo mô hình hiện tại, nhưng kết luận phụ thuộc thang, trọng số và bằng chứng. Chưa thể suy ra xác suất thành công hoặc giá trị kinh tế chênh lệch.

### Bài tập 3

Phần trọng số còn lại là 60. K2 = K3 = 60 × 25/70, xấp xỉ 21,43; K4 = 60 × 20/70, xấp xỉ 17,14. Tổng dùng giá trị đầy đủ bằng 100.

A xấp xỉ 79,43; C xấp xỉ 76,29. Trong kịch bản 40–20–20–20, A = 80 và C = 76. Cả hai làm A đứng trước nhưng biểu diễn cách đổi ưu tiên khác nhau, nên tổng khác nhau. Phải công khai cách phân bổ mới để người đọc hiểu đang đánh đổi tiêu chí nào.

### Bài tập 4

Chênh lệch là (43x − 1.500)/70. Hai bên bằng nhau khi x = 1.500/43, xấp xỉ 34,88. Dưới ngưỡng C đứng trước, trên ngưỡng A đứng trước, trong đúng mô hình và cách phân bổ đang xét.

Đây là điểm chuyển của phép tính, không phải thước đo chính xác hai chữ số thập phân về ý muốn của tổ chức. Đổi điểm, thang hoặc cách chia các trọng số còn lại làm ngưỡng thay đổi. Ngưỡng không bỏ qua điều kiện bắt buộc của B.

### Bài tập 5

C giảm K2 từ 5 xuống 4 thì mất 25/5 = 5 điểm quy đổi, còn 74. A giữ 76 nên đứng trước. Cần xác nhận chất lượng, độ đại diện và kết quả thử, không tự thay dữ liệu quan sát ban đầu mà không có căn cứ.

K4 của C trong khoảng 3–5 tạo đóng góp 12–20. C có 63 điểm từ ba tiêu chí còn lại, tổng nằm trong 75–83. Vì A = 76 nằm trong khoảng này, chưa có thứ tự chắc trước phần thông tin chưa biết. Cần bổ sung bằng chứng bảo trì có thể ảnh hưởng quyết định.

Khoảng này không phải khoảng tin cậy thống kê và không có xác suất đi kèm. B vẫn chưa qua G1; phân tích khoảng ở tiêu chí ưu tiên không thay thế kiểm chứng bắt buộc.

### Bài tập 6

Trường hợp 1: C có 920 ≤ 950, vẫn đạt giới hạn chi phí. A và C vẫn là tập đủ điều kiện theo dữ liệu còn lại. C được K1 = 2, tổng 12 + 25 + 20 + 16 = 73; A giữ 76 và đứng trước. B vẫn chưa chứng minh G1.

Trường hợp 2: C có 900 > 850 nên không còn đạt G3; không được so điểm như một ứng viên đủ điều kiện. A đạt 750 ≤ 850 và có bằng chứng G1–G2; B vẫn thiếu G1. Chỉ A đủ điều kiện theo dữ liệu hiện tại, chưa đồng nghĩa tự động được chọn mua.

Trường hợp đầu thay dữ liệu và điểm trong tập còn đủ điều kiện. Trường hợp sau thay tập đủ điều kiện. Một điểm trừ không thể thay vai trò loại của giới hạn cứng.

### Bài tập 7

P01–P03 là 3 phiếu đủ điều kiện đã giao; P02 sai cấp lần đầu nên tỷ lệ 1/3, xấp xỉ 33,33%. Sửa sang giám đốc không xóa lỗi.

P01 chờ 10 phút, P02 chờ 20 phút tính từ 09:05; trung bình hai phiếu tính được là 15 phút. P03 chưa bắt đầu, tuổi hàng chờ 50 phút tại 10:00. P04 là 1 lỗi giao phiếu thiếu chứng từ, báo riêng và không thuộc mẫu số sai cấp.

Nhật ký độc lập với hồ sơ nhà cung cấp và chỉ là dữ liệu minh họa. Chưa có thiết kế so sánh hoặc bằng chứng tác động để chấm hiệu quả cho A hay C. Trung bình cũng chưa bao quát phiếu đang chờ.

### Bài tập 8

Một cách viết có thể là:

> C đạt 79 điểm và A đạt 76 theo trọng số gốc; B chưa được chấm vì thiếu bằng chứng G1. Thứ tự đảo khi trọng số chi phí vượt khoảng 34,88 với các phần khác giảm theo tỷ lệ. Đề nghị xác nhận ưu tiên chi phí so với khả dụng, lịch và kiểm tra độ đại diện của bộ thử trước kiến nghị cuối. Điểm tổng chỉ phản ánh mô hình hiện tại; lịch là kế hoạch và chưa có bằng chứng cải thiện hiệu quả sau triển khai.

Không cần chép mọi kịch bản vào đoạn kiến nghị. Cần dẫn được hồ sơ chi tiết để người quyết định kiểm tra các giả định có ảnh hưởng.

## 20. Mẫu lưu kết quả và dấu vết quyết định

Một hồ sơ có thể gồm:

| Thành phần | Nội dung cần giữ |
|---|---|
| Phạm vi và phiên bản | Quyết định, phương án, người dùng, chức năng, kỳ chi phí và mốc chốt |
| Điều kiện bắt buộc | Nội dung, căn cứ, bằng chứng, trạng thái và lý do loại |
| Dữ liệu gốc | Giá, kết quả thử, kế hoạch, hiện vật và giới hạn nguồn |
| Thang và trọng số | Hướng tốt hơn, mức chấm, quy tắc thiếu dữ liệu, tổng trọng số |
| Ma trận gốc | Điểm từng ô, công thức, tổng và các đóng góp tạo khác biệt |
| Kịch bản độ nhạy | Tham số đổi, phạm vi đổi, cách phân bổ lại, kết quả và giới hạn |
| Kiến nghị | Sự đánh đổi, điều kiện áp dụng, việc cần xác minh, người quyết định |

Mỗi kịch bản nên ghi rõ biến nào thay đổi và biến nào được giữ để phép so sánh có thể kiểm tra lại. Khi thay bộ tiêu chí hoặc dữ liệu, giữ phiên bản trước và lý do thay đổi. Người đọc cần phân biệt điều đã quan sát, điều đang giả định để phân tích và điều tổ chức đã quyết định.

Ma trận quyết định và độ nhạy có giá trị khi chúng làm rõ sự đánh đổi và phần chưa biết. Liên kết từ yêu cầu nghiệp vụ, quy trình, dữ liệu và bằng chứng đến kết luận giúp BA tiếp tục đặc tả, nghiệm thu và đánh giá giá trị sau thay đổi trên cùng một cơ sở.
