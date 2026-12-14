# Ưu tiên tình huống theo tác động, xác suất và phần thay đổi

## Mục tiêu học tập

Thời gian, nhân lực và môi trường kiểm thử luôn có giới hạn. Một sản phẩm có thể chứa hàng trăm chức năng và hàng nghìn tình huống, nhưng không phải tình huống nào cũng có mức nguy hiểm như nhau. Nếu chia thời gian kiểm thử đồng đều, nhóm có thể dành nhiều công sức cho lỗi giao diện ít ảnh hưởng trong khi bỏ qua nguy cơ mất dữ liệu, giao dịch trùng hoặc truy cập trái phép.

Ưu tiên kiểm thử theo rủi ro giúp nhóm quyết định tình huống nào cần được kiểm tra trước, kiểm tra sâu đến đâu và bằng chứng nào phải có trước khi phát hành. Việc xếp ưu tiên cần xét ít nhất ba chiều:

- **Tác động (impact):** hậu quả nếu tình huống lỗi xảy ra.
- **Xác suất (likelihood):** khả năng tình huống lỗi xảy ra trong điều kiện vận hành dự kiến.
- **Mức phơi nhiễm do thay đổi (change exposure):** phạm vi, độ mới, mức liên kết và bán kính ảnh hưởng của phần vừa thay đổi.

Sau bài học, người học có thể:

- Mô tả rủi ro bằng tình huống lỗi, nguyên nhân hoặc điều kiện kích hoạt và hậu quả.
- Chấm mức tác động, xác suất và mức phơi nhiễm thay đổi theo thang đo nhất quán.
- Dùng ma trận tác động–xác suất để xác định mức rủi ro ban đầu.
- Điều chỉnh ưu tiên khi thay đổi chạm vào thành phần dùng chung, dữ liệu, bảo mật hoặc tích hợp.
- Chuyển mức rủi ro thành thứ tự, độ sâu và loại kiểm thử phù hợp.
- Giải thích đánh đổi giữa độ bao phủ, thời gian, chi phí và rủi ro còn lại.
- Ghi nhận giả định, bằng chứng và quyết định chấp nhận rủi ro một cách minh bạch.

## 1. Vì sao cần cân bằng phạm vi kiểm thử?

Phạm vi kiểm thử (test scope) là tập chức năng, yêu cầu, thành phần, cấu hình và tình huống được xem xét trong một hoạt động kiểm thử. Cân bằng phạm vi là phân bổ công sức dựa trên rủi ro và mục tiêu chất lượng, thay vì chỉ đếm số test case hoặc chia đều thời gian cho từng chức năng.

Ví dụ, một thay đổi nhỏ về màu sắc nút bấm và một thay đổi về quy tắc hoàn tiền có thể cùng chiếm một dòng trong danh sách thay đổi. Tuy nhiên, hậu quả nếu hoàn tiền sai có thể lớn hơn nhiều. Nếu hệ thống hoàn tiền còn dùng chung với sổ cái kế toán, thay đổi đó có thể ảnh hưởng nhiều dịch vụ và cần kiểm thử sâu hơn.

Ưu tiên theo rủi ro trả lời ba câu hỏi:

1. Nếu lỗi xảy ra, điều gì sẽ bị ảnh hưởng và nghiêm trọng đến đâu?
2. Lỗi có khả năng xảy ra đến mức nào trong điều kiện thực tế?
3. Phần thay đổi có thể làm lộ lỗi hoặc lan truyền lỗi đến phạm vi nào?

Không có thang điểm nào dự đoán chính xác mọi lỗi. Mục tiêu của mô hình là giúp nhóm thảo luận nhất quán, làm rõ giả định và tập trung bằng chứng vào nơi cần thiết.

## 2. Bắt đầu từ tình huống rủi ro cụ thể

Không nên chấm điểm một nhãn chung như “màn hình thanh toán” hoặc “dịch vụ người dùng”. Hãy mô tả tình huống có thể thất bại:

**Tài sản hoặc hành vi + điều kiện kích hoạt + failure có thể xảy ra + hậu quả.**

Ví dụ:

> Khi cổng thanh toán phản hồi timeout sau khi đã ghi nhận giao dịch, người dùng gửi lại yêu cầu thanh toán; nếu hệ thống không xử lý idempotency đúng, tài khoản có thể bị trừ tiền hai lần.

Mô tả này giúp xác định:

- Tài sản: tiền và trạng thái đơn hàng.
- Điều kiện: timeout không phản ánh chắc chắn giao dịch đã thành công hay thất bại.
- Failure: retry tạo giao dịch thứ hai.
- Hậu quả: khách hàng bị trừ tiền trùng, đối soát và hoàn tiền phát sinh.

Một tình huống khác:

> Sau khi sửa bộ lọc đơn hàng theo tenant, truy vấn thiếu điều kiện tenant có thể trả về đơn hàng của khách hàng thuộc tenant khác.

Hậu quả liên quan đến riêng tư và phân tách dữ liệu, dù thay đổi ban đầu có thể chỉ nằm ở một truy vấn.

Mỗi tình huống nên có mã định danh, mô tả, thành phần liên quan, hậu quả, bằng chứng hiện có, test liên kết và người chịu trách nhiệm đánh giá.

## 3. Ba chiều đánh giá ưu tiên

### 3.1. Tác động (impact)

Tác động mô tả hậu quả nếu failure xảy ra. Đánh giá dựa trên ảnh hưởng tới người dùng, dữ liệu, hoạt động kinh doanh, bảo mật, an toàn, pháp lý và khả năng khôi phục.

| Điểm | Mức | Hướng dẫn đánh giá |
| ---: | --- | --- |
| 1 | Rất thấp | Lỗi trình bày hoặc bất tiện nhỏ; không làm sai dữ liệu hay cản trở quy trình chính; có cách xử lý đơn giản. |
| 2 | Thấp | Một nhóm nhỏ gặp bất tiện; chức năng phụ bị ảnh hưởng; có workaround rõ ràng và không gây hậu quả lâu dài. |
| 3 | Trung bình | Một luồng nghiệp vụ quan trọng bị suy giảm; một nhóm người dùng hoặc một phần dữ liệu bị ảnh hưởng; cần can thiệp hỗ trợ hoặc xử lý thủ công. |
| 4 | Cao | Chức năng cốt lõi ngừng hoạt động hoặc xử lý sai trên phạm vi đáng kể; có thể gây tổn thất tài chính, dữ liệu hoặc vận hành lớn. |
| 5 | Nghiêm trọng | Có nguy cơ mất hoặc lộ dữ liệu nhạy cảm, truy cập chéo tenant, vi phạm pháp lý, ảnh hưởng an toàn, giao dịch tài chính nghiêm trọng hoặc hậu quả khó đảo ngược. |

Nếu một tình huống có nhiều loại hậu quả, dùng hậu quả nghiêm trọng nhất có căn cứ làm điểm impact và ghi rõ lý do. Không lấy trung bình một hậu quả nghiêm trọng với nhiều hậu quả nhỏ để hạ điểm.

Impact không phải là số lượng người báo lỗi. Một lỗi chỉ xuất hiện với một người dùng vẫn có thể có tác động mức 5 nếu làm lộ dữ liệu nhạy cảm hoặc gây hậu quả không thể khôi phục.

### 3.2. Xác suất (likelihood)

Likelihood ước lượng khả năng failure xảy ra trong điều kiện sử dụng và vận hành dự kiến. Cần dùng lịch sử, độ phức tạp, tín hiệu kỹ thuật và điều kiện kích hoạt, thay vì chỉ dựa vào cảm giác.

| Điểm | Mức | Hướng dẫn đánh giá |
| ---: | --- | --- |
| 1 | Hiếm | Chưa có tín hiệu đáng kể; điều kiện kích hoạt khó xuất hiện; kiểm soát hiện tại mạnh và đã có bằng chứng ổn định. |
| 2 | Thấp | Có thể xảy ra ở một số điều kiện biên; ít lịch sử lỗi; phụ thuộc và luồng xử lý tương đối đơn giản. |
| 3 | Trung bình | Có điều kiện kích hoạt thực tế; logic có độ phức tạp hoặc phụ thuộc đáng kể; bằng chứng kiểm thử còn hạn chế. |
| 4 | Cao | Có lịch sử lỗi tương tự, nhiều nhánh hoặc phụ thuộc dễ lỗi, dữ liệu biến động, test không ổn định hoặc tín hiệu vận hành đáng lo ngại. |
| 5 | Rất cao | Defect đã được tái hiện, lỗi lặp lại, điều kiện kích hoạt thường xuyên hoặc kiểm soát quan trọng đang thiếu/hỏng. |

Các nguồn bằng chứng có thể gồm:

- Defect và incident trước đây.
- Tần suất sử dụng và phân bố dữ liệu thực tế.
- Độ phức tạp của logic, số nhánh và trạng thái.
- Chất lượng của dependency, API, queue và hệ thống bên ngoài.
- Lịch sử test flaky, timeout, retry hoặc lỗi môi trường.
- Mức trưởng thành của kiểm soát, logging, alert và recovery.

Không có incident không đồng nghĩa likelihood bằng 1. Có thể chưa từng gặp lỗi vì chưa có test, chưa quan sát đúng tín hiệu hoặc điều kiện kích hoạt chưa xuất hiện.

### 3.3. Mức phơi nhiễm do thay đổi (change exposure)

Change exposure mô tả thay đổi có thể chạm tới bao nhiêu thành phần và ranh giới, mới đến đâu, liên kết với hệ thống khác thế nào và có thể lan rộng đến đâu. Nó giúp nhận diện rủi ro hồi quy do thay đổi.

| Điểm | Mức | Hướng dẫn đánh giá |
| ---: | --- | --- |
| 1 | Cục bộ | Thay đổi nhỏ, cô lập, ít phụ thuộc; không thay đổi hợp đồng, dữ liệu hoặc hành vi dùng chung. |
| 2 | Giới hạn | Một module hoặc một luồng; ranh giới phụ thuộc rõ; tương thích ngược và có test hồi quy tốt. |
| 3 | Liên kết vừa | Nhiều thành phần hoặc một hợp đồng API/event bị ảnh hưởng; có cấu hình hoặc dữ liệu cần kiểm tra thêm. |
| 4 | Rộng | Thành phần dùng chung, xác thực, thanh toán, pipeline dữ liệu, schema hoặc migration quan trọng bị thay đổi; nhiều consumer có thể bị ảnh hưởng. |
| 5 | Rất rộng/khó đảo ngược | Thay đổi kiến trúc hoặc nền tảng, dependency mới, migration lớn, thay đổi giao thức dùng chung, ảnh hưởng đa tenant hoặc thiếu đường rollback đáng tin cậy. |

Khi đánh giá change exposure, hãy xem:

- Phạm vi file, service, module và consumer bị ảnh hưởng.
- Độ mới của công nghệ, dependency hoặc cách triển khai.
- Thay đổi schema, dữ liệu, API, event hoặc hợp đồng tích hợp.
- Feature flag, cấu hình, secret, quyền và biến môi trường.
- Khả năng tương thích giữa phiên bản cũ và mới.
- Phạm vi triển khai, blast radius và đường rollback/recovery.
- Mức đầy đủ của test hồi quy và quan sát sau triển khai.

Change exposure khác likelihood. Một thay đổi lớn có thể chưa có bằng chứng cho thấy lỗi dễ xảy ra, nhưng phạm vi ảnh hưởng rộng khiến nhóm cần thêm kiểm tra tích hợp và hồi quy. Ngược lại, một đoạn mã nhỏ có thể có likelihood cao nếu đã có defect tái hiện.

Không đánh giá change exposure chỉ bằng số dòng code. Một thay đổi một dòng trong chính sách phân quyền hoặc truy vấn tenant có thể có exposure rất cao.

## 4. Ma trận tác động–xác suất

Trước tiên, kết hợp impact và likelihood để có mức rủi ro cơ sở. Một cách xếp hạng dễ áp dụng là:

\[
R_{\text{cơ sở}} = I \times L
\]

Trong đó \(I\) là điểm impact và \(L\) là điểm likelihood, mỗi điểm từ 1 đến 5. Đây là chỉ số xếp hạng theo thang thứ bậc, không phải xác suất thống kê hay giá trị tổn thất tiền tệ chính xác.

| Impact / Likelihood | 1 - Hiếm | 2 - Thấp | 3 - TB | 4 - Cao | 5 - Rất cao |
| --- | --- | --- | --- | --- | --- |
| 5 - Nghiêm trọng | 5 / TB | 10 / Cao | 15 / Cao | 20 / Rất cao | 25 / Rất cao |
| 4 - Cao | 4 / Thấp | 8 / TB | 12 / Cao | 16 / Cao | 20 / Rất cao |
| 3 - Trung bình | 3 / Thấp | 6 / TB | 9 / TB | 12 / Cao | 15 / Cao |
| 2 - Thấp | 2 / Thấp | 4 / Thấp | 6 / TB | 8 / TB | 10 / Cao |
| 1 - Rất thấp | 1 / Thấp | 2 / Thấp | 3 / Thấp | 4 / Thấp | 5 / TB |

Quy ước ban đầu:

- 1–4: Thấp.
- 5–9: Trung bình.
- 10–16: Cao.
- 17–25: Rất cao.

Các ngưỡng là quy ước để bắt đầu thảo luận. Tổ chức có thể hiệu chỉnh theo sản phẩm và khẩu vị rủi ro, nhưng phải dùng nhất quán trong cùng một phạm vi báo cáo.

### 4.1. Quy tắc chặn cho hậu quả nghiêm trọng

Không nên để phép nhân làm giảm ưu tiên của một hậu quả không thể chấp nhận. Nếu impact bằng 5 vì có nguy cơ lộ dữ liệu nhạy cảm, vi phạm an toàn hoặc gây tổn thất nghiêm trọng, mức ưu tiên tối thiểu phải là **Cao**, kể cả likelihood được đánh giá thấp. Nếu điều kiện pháp lý, an toàn hoặc chính sách tổ chức yêu cầu kiểm tra bắt buộc, phải thực hiện kiểm tra đó bất kể điểm số.

Một rủi ro có điểm likelihood thấp nhưng impact nghiêm trọng vẫn cần biện pháp phòng ngừa, test âm tính, kiểm tra quyền và bằng chứng kiểm soát.

## 5. Đưa change exposure vào quyết định

Ma trận impact–likelihood cho biết rủi ro cơ sở. Sau đó dùng change exposure để quyết định độ sâu và phạm vi hồi quy:

| Change exposure | Cách xử lý ưu tiên |
| --- | --- |
| 1–2: Cục bộ/giới hạn | Giữ mức rủi ro cơ sở; kiểm tra luồng thay đổi và hồi quy trực tiếp. |
| 3: Liên kết vừa | Giữ mức cơ sở nhưng bổ sung kiểm thử hợp đồng, tích hợp hoặc dữ liệu tại ranh giới bị ảnh hưởng. |
| 4: Rộng | Mặc định xem xét nâng một bậc ưu tiên khi test hồi quy, rollback hoặc bằng chứng tương thích chưa đủ; mở rộng phạm vi sang consumer và luồng liên quan. |
| 5: Rất rộng/khó đảo ngược | Mặc định nâng một bậc; yêu cầu kế hoạch migration, tương thích, recovery và kiểm thử trước triển khai. Nếu thiếu rollback hoặc có dữ liệu/tenant nhạy cảm, áp dụng cổng kiểm soát phát hành. |

Việc nâng bậc là quy tắc vận hành để tránh đánh giá thấp thay đổi có blast radius lớn, không phải định luật toán học. Nếu nhóm có bằng chứng đáng tin cậy rằng thay đổi được cô lập, có kiểm soát và rollback đầy đủ, có thể giữ mức cơ sở nhưng phải ghi lý do và người chấp thuận.

### 5.1. Ví dụ về cùng impact/likelihood nhưng exposure khác nhau

Hai thay đổi cùng có \(I=3\), \(L=3\), tức rủi ro cơ sở là 9 (Trung bình):

- Sửa một thông báo lỗi trong module độc lập, không thay đổi hợp đồng: \(E=1\). Có thể kiểm thử trực tiếp và hồi quy giao diện liên quan.
- Thay đổi cách tính thuế trong thư viện dùng chung cho nhiều service: \(E=5\). Cần kiểm thử hợp đồng, tích hợp, dữ liệu biên và hồi quy các consumer; ưu tiên có thể được nâng lên Cao nếu bằng chứng tương thích chưa đủ.

Điểm cơ sở giống nhau nhưng chiến lược kiểm thử khác nhau vì mức phơi nhiễm khác nhau.

## 6. Chuyển điểm rủi ro thành thứ tự kiểm thử

Có thể dùng bốn mức ưu tiên vận hành:

| Mức | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| P0 - Rất cao | Có thể gây hậu quả nghiêm trọng hoặc chặn phát hành | Kiểm thử trước khi phát hành; yêu cầu bằng chứng đạt và xử lý defect; không chấp nhận bỏ qua nếu là cổng bắt buộc. |
| P1 - Cao | Rủi ro lớn với luồng quan trọng hoặc thay đổi rộng | Kiểm thử sớm, có cả positive, negative và boundary; hoàn tất trước rollout rộng. |
| P2 - Trung bình | Có ảnh hưởng nhưng có thể kiểm soát hoặc workaround | Chọn trường hợp đại diện, biên và hồi quy liên quan; ghi rõ phần còn lại. |
| P3 - Thấp | Hậu quả nhỏ, phạm vi hẹp, có thể phát hiện/khôi phục dễ | Kiểm tra cơ bản, lấy mẫu hoặc theo dõi sau triển khai nếu phù hợp. |

Ánh xạ giữa mức rủi ro và P0–P3 là quy ước dự án. Rủi ro mức Rất cao thường thành P0; mức Cao thành P1; Trung bình thành P2; Thấp thành P3. Các quy tắc chặn như an toàn, pháp lý, bảo mật hoặc dữ liệu có thể nâng ưu tiên bất kể điểm.

Thứ tự kiểm thử không chỉ là chạy P0 trước rồi bỏ qua phần còn lại. Nhóm cần xác định điều kiện vào/ra, người quyết định, thời điểm và bằng chứng cần thiết cho mỗi mức.

## 7. Ví dụ thực tế: ưu tiên kiểm thử cho một bản phát hành thương mại điện tử

Giả sử bản phát hành thay đổi bốn khu vực: thanh toán, phân quyền đơn hàng, tính phí giao hàng và nội dung trợ giúp.

| Tình huống rủi ro | Impact (I) | Likelihood (L) | Cơ sở I×L | Exposure (E) | Ưu tiên đề xuất |
| --- | ---: | ---: | ---: | ---: | --- |
| Retry sau timeout tạo giao dịch thanh toán trùng | 5 | 3 | 15 - Cao | 5 | P0 - Rất cao |
| Người dùng tenant A đọc được đơn hàng tenant B sau sửa truy vấn | 5 | 2 | 10 - Cao | 4 | P0 - Rất cao |
| Tính phí giao hàng sai ở đúng ngưỡng miễn phí | 3 | 3 | 9 - Trung bình | 2 | P2 - Trung bình |
| Nội dung trợ giúp hiển thị sai một nhãn | 1 | 2 | 2 - Thấp | 1 | P3 - Thấp |

Hai tình huống đầu được ưu tiên P0 vì hậu quả nghiêm trọng và thay đổi có phạm vi ảnh hưởng rộng. Tình huống phí giao hàng có thể gây sai số tiền nhưng phạm vi thay đổi hẹp hơn; vẫn cần kiểm tra biên. Nhãn trợ giúp có thể kiểm tra nhanh bằng smoke test hoặc review nội dung.

### 7.1. Thiết kế kiểm thử theo từng rủi ro

**Thanh toán trùng (P0):**

- Gửi lại cùng idempotency key sau timeout.
- Gửi hai request đồng thời với cùng key.
- Giả lập timeout sau khi provider đã ghi nhận giao dịch.
- Gửi webhook thành công trùng lặp hoặc sai thứ tự.
- Kiểm tra chỉ có một giao dịch tài chính và trạng thái đơn hàng nhất quán.
- Kiểm tra retry với key khác, key hết hạn và request không hợp lệ.
- Đối soát trạng thái giữa hệ thống nội bộ và provider.

**Truy cập chéo tenant (P0):**

- Người dùng tenant A đọc đơn hàng của A.
- Người dùng tenant A thử đọc trực tiếp ID đơn hàng của B.
- Thử thay tenant identifier trong request hoặc token.
- Kiểm tra danh sách, tìm kiếm, export, download và endpoint phụ.
- Kiểm tra quyền ở cả API và tầng truy cập dữ liệu.
- Xác minh log không làm lộ dữ liệu của tenant khác.

**Phí giao hàng sai ngưỡng (P2):**

- Tổng tiền ngay dưới ngưỡng.
- Tổng tiền đúng bằng ngưỡng.
- Tổng tiền ngay trên ngưỡng.
- Có coupon, phí phụ hoặc hoàn một phần.
- Kiểm tra quy tắc làm tròn và đơn vị tiền.

**Nhãn trợ giúp sai (P3):**

- Kiểm tra nội dung ở màn hình liên quan.
- Kiểm tra locale được hỗ trợ.
- Xác minh không làm vỡ bố cục hoặc liên kết trợ giúp.

### 7.2. Phân bổ thời gian minh họa

Với 16 giờ kiểm thử còn lại, nhóm có thể phân bổ:

| Nhóm tình huống | Thời gian dự kiến | Lý do |
| --- | ---: | --- |
| Thanh toán trùng | 6 giờ | Rủi ro P0, cần kiểm thử retry, concurrency, webhook và đối soát. |
| Cô lập tenant | 5 giờ | Rủi ro P0, cần kiểm tra nhiều endpoint và ranh giới dữ liệu. |
| Phí giao hàng | 3 giờ | Kiểm tra biên, tổ hợp dữ liệu và hồi quy tính tiền. |
| Nội dung trợ giúp | 1 giờ | Phạm vi hẹp, kiểm tra trực tiếp. |
| Dự phòng tái kiểm tra/điều tra | 1 giờ | Xử lý kết quả bất ngờ và xác minh bản sửa. |

Đây là ví dụ để minh họa cách phân bổ, không phải tỷ lệ chuẩn cho mọi dự án. Nếu một test P0 phát hiện defect nghiêm trọng, nhóm có thể cần chuyển thời gian từ các hạng mục thấp hơn sang điều tra, xác minh bản sửa và kiểm thử hồi quy.

## 8. Chọn độ sâu và loại kiểm thử theo rủi ro

Điểm ưu tiên cho biết tình huống nào cần chú ý; nó chưa tự quyết định test phải viết như thế nào. Cần xem failure mode và ranh giới kỹ thuật.

| Đặc điểm rủi ro | Kiểm thử nên cân nhắc |
| --- | --- |
| Sai quy tắc nghiệp vụ | Positive, negative, equivalence partition, boundary-value và decision table. |
| Trạng thái hoặc retry | State transition, timeout, retry, idempotency, concurrency và recovery. |
| API hoặc event dùng chung | Contract, schema compatibility, consumer integration và lỗi message. |
| Dữ liệu nhạy cảm hoặc phân quyền | Authentication, authorization, tenant isolation, negative access và audit. |
| Migration hoặc thay đổi schema | Migration forward, dữ liệu cũ/mới, partial failure, backup/restore và rollback. |
| Hiệu năng hoặc tải tăng | Load, stress, spike, soak và kiểm tra giới hạn dependency. |
| Giao diện hoặc cấu hình đa nền tảng | Platform/browser matrix, locale, viewport và feature flag. |

Với P0/P1, thường cần nhiều lớp bằng chứng:

- Kiểm tra logic ở unit/component level.
- Kiểm tra tích hợp tại ranh giới service hoặc dependency.
- Kiểm tra end-to-end cho luồng nghiệp vụ quan trọng.
- Kiểm tra negative, boundary và failure recovery.
- Kiểm tra quan sát: log, metric, alert và khả năng đối soát.

Không nhất thiết mọi rủi ro đều cần end-to-end test. Một test ở lớp thấp có thể kiểm tra nhiều điều kiện nhanh và ổn định hơn. Hãy chọn lớp test có khả năng phát hiện failure với chi phí và độ tin cậy phù hợp.

## 9. Quy trình ưu tiên có thể áp dụng

### Bước 1: Lập danh sách thay đổi và phạm vi ảnh hưởng

Đọc yêu cầu, pull request, thiết kế, migration, cấu hình và dependency liên quan. Ghi lại thành phần trực tiếp thay đổi và consumer có thể bị ảnh hưởng. Không giới hạn phân tích ở file được sửa.

### Bước 2: Viết tình huống failure

Với mỗi thay đổi, nêu điều kiện kích hoạt, failure có thể xảy ra và hậu quả. Một thay đổi có thể có nhiều tình huống rủi ro; hãy tách chúng nếu hậu quả hoặc chiến lược kiểm thử khác nhau.

### Bước 3: Chấm impact

Đánh giá hậu quả cao nhất có căn cứ. Xem xét dữ liệu, tài chính, hoạt động, bảo mật, an toàn, pháp lý và người dùng bị ảnh hưởng.

### Bước 4: Chấm likelihood

Dùng lịch sử lỗi, độ phức tạp, tần suất sử dụng, dependency, điều kiện biên và bằng chứng kiểm soát. Ghi rõ khi điểm dựa trên giả định.

### Bước 5: Chấm change exposure

Xem phạm vi thành phần, mức liên kết, độ mới, migration, hợp đồng, cấu hình, blast radius và rollback. Tìm các consumer gián tiếp.

### Bước 6: Xếp mức cơ sở và áp dụng quy tắc chặn

Dùng ma trận impact–likelihood. Nâng ưu tiên nếu change exposure rộng hoặc có quy tắc bắt buộc. Ghi rõ lý do thay đổi mức.

### Bước 7: Chọn test và bằng chứng

Mỗi rủi ro ưu tiên cao phải liên kết với test case, môi trường, dữ liệu, expected result, người thực thi và evidence. Nếu chưa thể kiểm thử, ghi trạng thái BLOCKED và rủi ro còn lại.

### Bước 8: Cập nhật khi có tín hiệu mới

Khi phát hiện defect, thay đổi thiết kế, thay đổi dependency hoặc có incident mới, đánh giá lại likelihood, exposure và thứ tự kiểm thử. Ưu tiên không phải nhãn cố định cho cả vòng đời sản phẩm.

## 10. Trade-off khi cân bằng phạm vi

### 10.1. Chiều rộng và chiều sâu

Kiểm tra nhiều chức năng ở mức smoke tạo độ rộng, nhưng có thể bỏ sót lỗi biên và lỗi trạng thái. Kiểm tra sâu một số luồng P0/P1 tạo độ tin cậy cao hơn ở vùng trọng yếu, nhưng để lại phần khác chưa được xác minh.

Giải pháp là xác định bộ tối thiểu bắt buộc cho các luồng trọng yếu, sau đó phân bổ phần thời gian còn lại theo rủi ro. Không tuyên bố toàn hệ thống đã được xác minh nếu chỉ kiểm tra sâu một vài luồng.

### 10.2. Test sớm và test gần phát hành

Test sớm giúp phát hiện lỗi khi chi phí sửa thấp. Test gần phát hành xác minh build tích hợp và cấu hình thực tế. Với rủi ro cao, cần cả hai: kiểm tra sớm ở lớp phù hợp và xác nhận lại trên build phát hành.

### 10.3. Tự động hóa và kiểm thử thăm dò

Tự động hóa phù hợp với kiểm tra lặp lại, kết quả có thể xác định và hồi quy thường xuyên. Kiểm thử thăm dò hữu ích khi logic mới, ranh giới chưa rõ hoặc cần quan sát hành vi bất ngờ. Một bộ regression tự động ổn định không loại bỏ nhu cầu khám phá các tình huống mới.

### 10.4. Chi phí kiểm thử và rủi ro còn lại

Thêm test có thể tăng độ tin cậy nhưng cũng kéo dài pipeline, tạo chi phí bảo trì và phụ thuộc môi trường. Với rủi ro thấp, một test đại diện có thể đủ. Với rủi ro nghiêm trọng, chi phí kiểm thử sâu thường hợp lý hơn hậu quả failure.

Nếu thời gian không đủ để kiểm tra hết, phải ghi rõ phần chưa kiểm tra, tác động có thể có, biện pháp giảm thiểu và người chấp thuận rủi ro còn lại. Không âm thầm loại bỏ P0/P1 khỏi phạm vi.

### 10.5. Điểm số và phán đoán chuyên môn

Mô hình điểm giúp chuẩn hóa trao đổi nhưng không thay thế hiểu biết nghiệp vụ. Hai rủi ro cùng điểm có thể cần chiến lược khác nhau vì một rủi ro liên quan đến tiền, rủi ro kia liên quan đến tính sẵn sàng. Hãy đọc mô tả tình huống và bằng chứng, không chỉ sắp xếp bảng theo số.

## 11. Rủi ro còn lại và quyết định phát hành

Sau kiểm thử, rủi ro không tự động biến mất. Cần phân biệt:

- **Rủi ro ban đầu (inherent risk):** mức rủi ro trước khi xét biện pháp kiểm soát.
- **Biện pháp giảm thiểu:** test, review, kiểm soát truy cập, giới hạn rollout, backup, alert hoặc quy trình vận hành.
- **Rủi ro còn lại (residual risk):** phần rủi ro vẫn tồn tại sau các biện pháp.

Một test PASS làm tăng bằng chứng nhưng không chứng minh mọi điều kiện đều an toàn. Nếu test chỉ kiểm tra một retry tuần tự, nó chưa đủ chứng minh xử lý request đồng thời. Hãy ghi rõ điều kiện đã kiểm tra và giới hạn.

Trước phát hành, báo cáo nên nêu:

- Các tình huống P0/P1 và kết quả.
- Defect còn mở, mức độ nghiêm trọng và workaround.
- Test bị BLOCKED, SKIPPED hoặc chưa chạy.
- Thay đổi exposure cao và bằng chứng hồi quy.
- Rủi ro còn lại cùng biện pháp giảm thiểu.
- Người có thẩm quyền chấp thuận phần rủi ro được chấp nhận.

Tester cung cấp bằng chứng và khuyến nghị. Quyết định chấp nhận rủi ro kinh doanh thuộc người có thẩm quyền theo quy trình của tổ chức.

## 12. Ma trận mẫu để ghi nhận và rà soát

Có thể dùng bảng sau trong buổi planning hoặc triage:

| ID | Tình huống failure | I | L | I×L | E | Ưu tiên | Bằng chứng/test cần có |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| R-01 | Giao dịch bị ghi nhận hai lần sau retry | 5 | 3 | 15 | 5 | P0 | Idempotency, concurrency, webhook trùng, đối soát |
| R-02 | Truy vấn trả dữ liệu chéo tenant | 5 | 2 | 10 | 4 | P0 | Negative authorization, tenant isolation, API/data layer |
| R-03 | Tính phí sai tại ngưỡng | 3 | 3 | 9 | 2 | P2 | Boundary và tổ hợp coupon/phí |
| R-04 | Nhãn trợ giúp sai | 1 | 2 | 2 | 1 | P3 | UI smoke và locale |

Mỗi nhóm nên bổ sung owner, build, trạng thái test, defect liên quan, ngày đánh giá và lý do thay đổi điểm. Không nên chỉ lưu con số mà bỏ mô tả failure.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Xếp ưu tiên chỉ theo likelihood | Lỗi hiếm nhưng có hậu quả nghiêm trọng bị xếp thấp | Luôn đánh giá impact và áp dụng quy tắc chặn |
| Chỉ nhìn impact, bỏ likelihood | Mọi tình huống đều thành khẩn cấp, khó phân bổ nguồn lực | Dùng likelihood có bằng chứng để phân biệt mức ưu tiên |
| Bỏ qua change exposure | Thay đổi dùng chung có thể gây hồi quy rộng | Lập bản đồ dependency, consumer, migration và rollback |
| Dùng số dòng code làm đại diện exposure | Một thay đổi nhỏ về quyền hoặc tenant có thể rất nguy hiểm | Đánh giá ranh giới và blast radius, không chỉ kích thước diff |
| Nhầm exposure với likelihood | Điểm bị đếm trùng và khó giải thích | Ghi riêng khả năng failure và phạm vi thay đổi |
| Tin tuyệt đối vào tích I×L | Điểm thứ bậc bị hiểu như xác suất chính xác | Dùng như công cụ xếp hạng; giữ quy tắc chặn và phán đoán |
| Chấm điểm mà không mô tả failure | Không biết test điều gì hoặc cần bằng chứng nào | Viết tình huống có trigger, failure và hậu quả |
| Cho điểm thấp vì chưa từng có incident | Thiếu dữ liệu có thể bị hiểu nhầm là an toàn | Ghi mức bất định và xem xét độ bao phủ quan sát |
| Không cập nhật điểm sau defect hoặc thay đổi | Thứ tự kiểm thử nhanh chóng lỗi thời | Đánh giá lại khi có tín hiệu mới |
| Dùng P3 để bỏ qua kiểm tra bắt buộc | Có thể vi phạm bảo mật, an toàn hoặc pháp lý | Áp dụng gate độc lập với điểm số |
| Chỉ test happy path cho P0 | Không kiểm tra failure mode chính | Bổ sung negative, boundary, retry, concurrency và recovery |
| Báo “đã test” nhưng không có evidence | Không thể xác minh phạm vi và kết quả | Liên kết test run, build, dữ liệu và kết quả |
| Không ghi rủi ro còn lại | Người quyết định phát hành không biết phần chưa xác minh | Nêu khoảng trống, tác động, mitigation và owner |

## 14. Checklist trước khi chốt phạm vi kiểm thử

1. Các thay đổi trực tiếp và gián tiếp đã được liệt kê chưa?
2. Mỗi rủi ro có tình huống failure và hậu quả cụ thể chưa?
3. Impact đã xét dữ liệu, tài chính, bảo mật, an toàn và pháp lý chưa?
4. Likelihood có dựa trên lịch sử, độ phức tạp và điều kiện thực tế không?
5. Change exposure có xét dependency, consumer, schema, cấu hình và rollback không?
6. Các rủi ro impact nghiêm trọng có được áp dụng quy tắc chặn không?
7. P0/P1 đã có test, owner, môi trường, dữ liệu và expected result chưa?
8. Có negative, boundary, concurrency hoặc recovery test khi phù hợp không?
9. Test bị BLOCKED/NOT RUN và phần chưa bao phủ đã được ghi rõ chưa?
10. Thời gian dự phòng cho điều tra và xác minh bản sửa đã được tính chưa?
11. Rủi ro còn lại có mitigation và người chấp thuận không?
12. Có kế hoạch theo dõi sau triển khai cho vùng exposure cao không?

## 15. Bài tập áp dụng

Một nhóm chuẩn bị phát hành phiên bản mới của dịch vụ quản lý đơn hàng. Có bốn thay đổi:

| Tình huống | Mô tả |
| --- | --- |
| A | Sửa cơ chế retry thanh toán sau timeout; lịch sử từng có giao dịch trùng và thay đổi chạm vào service dùng chung. |
| B | Thêm kiểm tra quyền khi tải hóa đơn; lỗi có thể làm lộ hóa đơn tenant khác nhưng chưa có incident trước đó. |
| C | Thay đổi cách làm tròn phí giao hàng ở ngưỡng miễn phí; thay đổi chỉ nằm trong một module. |
| D | Sửa nội dung tooltip ở màn hình trợ giúp; không thay đổi logic nghiệp vụ. |

Hãy thực hiện:

1. Viết một tình huống failure cụ thể cho mỗi thay đổi.
2. Chấm impact, likelihood và change exposure từ 1 đến 5; nêu một lý do cho mỗi điểm.
3. Tính rủi ro cơ sở \(I \times L\), tra ma trận và đề xuất P0–P3.
4. Chọn ít nhất hai test quan trọng cho mỗi tình huống.
5. Nêu phần nào có thể lấy mẫu hoặc trì hoãn và rủi ro còn lại cần báo cáo.

<details>
<summary>Gợi ý lời giải</summary>

Một cách đánh giá hợp lý:

| Tình huống | I | L | I×L | E | Ưu tiên | Lý do |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| A - Retry thanh toán | 5 | 4 | 20 | 5 | P0 | Có lịch sử giao dịch trùng, ảnh hưởng tiền và service dùng chung. |
| B - Quyền tải hóa đơn | 5 | 2 | 10 | 4 | P0 | Chưa có incident nhưng hậu quả lộ dữ liệu nghiêm trọng; exposure tại ranh giới quyền và tenant. |
| C - Làm tròn phí | 3 | 3 | 9 | 2 | P2 | Có thể sai số tiền trong một luồng; thay đổi cục bộ. |
| D - Tooltip | 1 | 2 | 2 | 1 | P3 | Hậu quả nhỏ, logic không thay đổi. |

Test gợi ý:

- **A:** retry cùng idempotency key sau timeout; request đồng thời; webhook trùng; đối soát số giao dịch và trạng thái đơn.
- **B:** tenant A tải hóa đơn của A; tenant A thử tải hóa đơn của B bằng cách đổi ID; kiểm tra quyền ở API và data layer; kiểm tra URL download đã hết hạn.
- **C:** tổng tiền ngay dưới, đúng và ngay trên ngưỡng; kết hợp coupon, phí phụ và quy tắc làm tròn.
- **D:** kiểm tra nội dung, locale và bố cục ở màn hình liên quan.

B và A đều phải được xử lý như P0 do hậu quả nghiêm trọng. Không được hạ B xuống thấp chỉ vì chưa có incident. D có thể kiểm tra nhanh sau khi các luồng P0 được bảo vệ. Nếu thời gian thiếu, ghi rõ test chưa chạy và người chấp thuận residual risk; không trình bày tooltip đã kiểm tra thay cho bằng chứng về thanh toán hoặc phân quyền.

Điểm số có thể khác nếu dữ liệu vận hành hoặc kiến trúc khác. Điều quan trọng là giải thích được giả định, bằng chứng và lý do xếp hạng.

</details>

## Kết luận

Ưu tiên kiểm thử hiệu quả bắt đầu từ tình huống failure cụ thể. Impact cho biết hậu quả, likelihood cho biết khả năng xảy ra, còn change exposure cho biết thay đổi có thể mở rộng phạm vi lỗi đến đâu. Ma trận impact–likelihood tạo mức rủi ro cơ sở; exposure, quy tắc bắt buộc và bằng chứng thực tế giúp điều chỉnh thứ tự và độ sâu kiểm thử.

Khi nguồn lực hạn chế, hãy bảo vệ trước các luồng có hậu quả nghiêm trọng, kiểm tra sâu nơi thay đổi rộng hoặc có tín hiệu lỗi, rồi phân bổ phần còn lại cho tình huống trung bình và thấp. Ghi lại test đã chạy, khoảng trống, giả định và rủi ro còn lại để người ra quyết định hiểu chính xác mức độ tin cậy của bản phát hành. Điểm số là công cụ hỗ trợ phán đoán; bằng chứng kiểm thử và trách nhiệm chấp nhận rủi ro mới quyết định phạm vi nào đủ an toàn để tiếp tục.
