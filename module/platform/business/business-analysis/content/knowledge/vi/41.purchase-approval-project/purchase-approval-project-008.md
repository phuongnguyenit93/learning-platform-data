# Lập business case và chọn phạm vi thí điểm theo độ nhạy của lợi ích

## Mục tiêu bài học

Trong dự án phê duyệt mua hàng, BA không chỉ chứng minh rằng quy trình mới chạy đúng. BA còn phải giúp người có thẩm quyền quyết định: có đáng đầu tư không, giả định nào có thể làm thay đổi quyết định, và cần thử điều gì trước khi mở rộng?

Sau bài này, bạn có thể:

- Lập business case ngắn, tách vấn đề kinh doanh, lợi ích kỳ vọng, chi phí và bằng chứng.
- Tính lợi ích theo hai kịch bản thời gian thao tác, không nhầm thời gian chờ với giờ công tiết kiệm.
- Chọn phạm vi thí điểm đủ kiểm chứng quy tắc và giả định tài chính quan trọng.
- Đặt điều kiện tiếp tục, tạm dừng và kết thúc thí điểm; chỉ rõ ai xác nhận từng loại kết quả.

**Business case** là lập luận có bằng chứng để ra quyết định đầu tư. Đây không phải lời hứa rằng mọi lợi ích dự kiến chắc chắn sẽ thành hiện thực.

## 1. Đề bài: quyết định đầu tư cho quy trình mua hàng

### 1.1. Vấn đề và kết quả mong muốn

Bộ phận mua hàng hiện chọn cấp duyệt thủ công trước khi người duyệt kiểm tra chứng từ. Nếu thiếu chứng từ, phiếu bị trả về rồi gửi lại từ đầu. Quy trình mục tiêu kiểm tra chứng từ trước khi chọn cấp duyệt.

Mục tiêu kinh doanh:

1. Giảm ít nhất **30% thời gian chờ trung bình**.
2. Không chuyển sai cấp duyệt trong mẫu nghiệm thu.

Thời gian chờ tính từ **lần gửi đầu đến quyết định cuối cùng**, bao gồm thời gian bổ sung chứng từ. Các phiếu trong dữ liệu dưới đây hoàn tất trong cùng ngày.

### 1.2. Những quy tắc không được đánh đổi để lấy tốc độ

| Thứ tự | Điều kiện | Hành vi bắt buộc |
|---|---|---|
| 1 | Thiếu số tiền, số tiền không nguyên hoặc không dương | Dừng và yêu cầu sửa số tiền; chưa gọi bảng quyết định, kể cả khi đồng thời thiếu chứng từ |
| 2 | Số tiền hợp lệ nhưng thiếu chứng từ | Trả bổ sung trước khi chọn cấp duyệt |
| 3 | Đủ chứng từ, số tiền nguyên dương dưới 20.000.000 đồng | Chuyển trưởng bộ phận |
| 4 | Đủ chứng từ, số tiền nguyên dương từ 20.000.000 đồng | Chuyển giám đốc |
| 5 | Người đề nghị trùng người được giao duyệt | Chuyển bộ phận mua hàng xử lý ủy quyền trước khi giao quyền thao tác duyệt |

Bảng quyết định dùng chính sách khớp **Unique** sau khi số tiền đã được xác thực: thiếu chứng từ thì trả bổ sung; đủ chứng từ mới so ngưỡng. Kiểm soát không tự duyệt được thực hiện trước khi giao quyền thao tác.

Một phương án nhanh hơn nhưng cho phép duyệt sai thẩm quyền không phải phương án chấp nhận được. Không dùng điểm lợi ích cao để bù cho lỗi kiểm soát này.

### 1.3. Dữ kiện chi phí và giả định lợi ích

Đơn vị chi phí trong bảng là **triệu đồng**.

| Phương án | Đầu tư ban đầu | Chi phí mỗi năm | Bằng chứng đã có |
|---|---:|---:|---|
| Giữ nguyên | Không phát sinh đầu tư mới | Chưa có số liệu chi phí vận hành hiện tại | Vẫn chọn cấp thủ công |
| Cấu hình giải pháp hiện có | 60 | 12 | Đã chứng minh được quy tắc phân cấp trên dữ liệu thử |
| Phát triển mới | 150 | 24 | Đã chứng minh được quy tắc phân cấp trên dữ liệu thử |

Giả định chung để so sánh:

- 12.000 phiếu mỗi năm.
- Tiết kiệm 4 phút **thao tác chủ động** mỗi phiếu.
- Chi phí quy đổi 120.000 đồng mỗi giờ.
- Kịch bản thận trọng: chỉ tiết kiệm được 2 phút mỗi phiếu.
- Chi phí năm đầu gồm toàn bộ đầu tư ban đầu và một năm chi phí định kỳ.

Dữ kiện chưa cho biết chi phí riêng của thí điểm, đào tạo, chuyển dữ liệu hay thời gian của đội dự án đã nằm trong báo giá hay chưa. Hãy ghi đây là mục cần xác nhận, không tự xem là bằng 0.

### 1.4. Dữ liệu thời gian và cấp duyệt

Cột cấp nhận ghi nơi nhận đầu tiên **sau khi đủ chứng từ**. Các phiếu thiếu chứng từ lần đầu đều đã được bổ sung trước quyết định cuối.

| Giai đoạn | Phiếu | Số tiền (đồng) | Đủ chứng từ lần đầu | Gửi | Quyết định | Cấp nhận đầu tiên |
|---|---|---:|---|---|---|---|
| Trước | P01 | 19.999.999 | Có | 08h00 | 16h00 | Trưởng bộ phận |
| Trước | P02 | 20.000.000 | Có | 07h00 | 19h00 | Trưởng bộ phận |
| Trước | P03 | 20.000.001 | Có | 08h00 | 18h00 | Giám đốc |
| Trước | P04 | 12.000.000 | Không | 07h00 | 21h00 | Trưởng bộ phận |
| Thí điểm | P05 | 19.999.999 | Có | 08h00 | 13h00 | Trưởng bộ phận |
| Thí điểm | P06 | 20.000.000 | Có | 08h00 | 15h00 | Giám đốc |
| Thí điểm | P07 | 20.000.001 | Có | 08h00 | 14h00 | Giám đốc |
| Thí điểm | P08 | 12.000.000 | Không | 08h00 | 14h00 | Trưởng bộ phận |

**Chưa xem phần tự đối chiếu.** Trước hết, hãy tính chi phí năm đầu, lợi ích hai kịch bản, mức giảm thời gian chờ và tỷ lệ sai cấp. Sau đó chọn điều gì cần xác minh trong thí điểm trước khi kiến nghị đầu tư rộng hơn.

## 2. Xây lập luận: từ vấn đề đến quyết định

Một business case tốt nối được các mắt xích sau:

> Chọn cấp thủ công và phát hiện thiếu chứng từ muộn → kiểm tra sớm và định tuyến theo quy tắc → giảm thao tác chọn cấp, giảm vòng trả lại → cải thiện thời gian chờ và tính đúng thẩm quyền → kiểm chứng giá trị trước khi mở rộng.

Không phải mắt xích nào cũng đã được chứng minh.

| Loại phát biểu | Ví dụ trong dự án | Cách xử lý của BA |
|---|---|---|
| Dữ kiện | Cấu hình có chi phí ban đầu 60 triệu đồng | Ghi nguồn là dữ kiện tình huống; khi làm thật cần báo giá được xác nhận |
| Giả định | Mỗi phiếu tiết kiệm 4 phút thao tác | Gắn với người xác nhận, cách đo và ngày xem xét |
| Giả thuyết nguyên nhân | Kiểm tra chứng từ muộn là nguyên nhân chính gây chờ | Kiểm chứng bằng nhật ký và phỏng vấn, không kết luận chỉ từ tổng thời gian |
| Mục tiêu | Giảm thời gian chờ trung bình ít nhất 30% | Dùng làm tiêu chí đánh giá, không coi là số đã đạt |
| Điều kiện bắt buộc | Không sai cấp, không tự duyệt | Dùng làm cổng kiểm soát, không quy thành khoản tiền để đánh đổi |

Cả hai phương án thay đổi đã chứng minh được phân cấp trên dữ liệu thử. Điều đó chưa chứng minh được khả năng vận hành với khối lượng thực, trải nghiệm người dùng hoặc lợi ích 4 phút mỗi phiếu. Business case phải nói rõ giới hạn của bằng chứng.

### Khung một trang để trình người ra quyết định

1. **Quyết định cần xin:** duyệt một thí điểm có giới hạn, hay duyệt đầu tư triển khai?
2. **Vấn đề và phạm vi:** ai chịu ảnh hưởng, bước nào thay đổi, bước nào giữ nguyên?
3. **Các lựa chọn:** giữ nguyên, cấu hình, phát triển mới; đánh giá cùng một khối lượng và kỳ tính.
4. **Lợi ích:** lợi ích đo được, lợi ích quy đổi và lợi ích kiểm soát chưa định giá.
5. **Chi phí và độ nhạy:** kịch bản 4 phút, 2 phút; khoản chưa xác nhận.
6. **Bằng chứng và rủi ro:** điều đã biết, điều phải kiểm chứng.
7. **Kiến nghị có điều kiện:** phạm vi thí điểm, hạn mức cần duyệt, cổng đánh giá và người quyết định.

Không đưa một con số hoàn vốn mà thiếu kỳ tính, giả định và cách hiện thực hóa lợi ích.

## 3. Tính lợi ích mà không nhầm đơn vị

### 3.1. Công thức cơ sở

Gọi:

- (Q): số phiếu một năm.
- (m): số phút thao tác chủ động tiết kiệm trên một phiếu.
- (r): giá trị quy đổi một giờ công.
- (I): chi phí đầu tư ban đầu.
- (O): chi phí định kỳ một năm.

```text
Giờ năng lực được giải phóng/năm = Q × m / 60

Giá trị năng lực quy đổi/năm = Q × m / 60 × r

Chi phí tăng thêm năm đầu = I + O

Chênh lệch giá trị quy đổi năm đầu
    = Giá trị năng lực quy đổi/năm - (I + O)
```

Với 12.000 phiếu và 120.000 đồng/giờ, mỗi **1 phút tiết kiệm trên một phiếu** tương ứng **24 triệu đồng/năm**. Hệ số này giúp kiểm tra nhanh phép tính và phân tích độ nhạy.

“Giá trị năng lực quy đổi” không tự động là “tiền tiết kiệm được”. Nếu không giảm chi làm thêm, chi thuê ngoài hoặc chi phí thực tế khác, tổ chức có thể nhận được năng lực xử lý nhiều việc hơn nhưng chưa có dòng tiền tiết kiệm tương ứng.

### 3.2. Không quy thời gian chờ thành tiền lương

Thời gian chờ của phiếu bao gồm cả thời gian nằm trong hàng đợi hoặc chờ bổ sung chứng từ. Nhân viên không nhất thiết ngồi thao tác trên phiếu trong toàn bộ khoảng đó.

Ví dụ, giảm một phiếu từ 11 giờ chờ xuống 6 giờ chờ không chứng minh rằng đã tiết kiệm 5 giờ công. Để tính giá trị lao động, phải đo thời gian thao tác chủ động trước và sau thay đổi.

Nên theo dõi ba dòng riêng:

| Dòng giá trị | Đơn vị | Bằng chứng cần có |
|---|---|---|
| Tốc độ phục vụ | Giờ chờ/phiếu, tỷ lệ giảm | Mốc gửi đầu và quyết định cuối |
| Năng lực làm việc | Phút thao tác/phiếu | Đo thao tác theo cùng quy ước |
| Tiền tiết kiệm thực tế | Đồng chi thực giảm | Xác nhận của tài chính về khoản chi có thể giảm |

Nếu giá trị của việc mua hàng nhanh hơn chưa định lượng được, ghi nhận như lợi ích chưa định giá. Không tự gán doanh thu hay khoản phạt tránh được khi đề bài không cung cấp bằng chứng.

### 3.3. Độ nhạy phải dẫn đến hành động

Phân tích độ nhạy thay một giả định quan trọng để xem quyết định có đổi hay không. Ở đây giữ nguyên khối lượng và đơn giá giờ công, chỉ thay 4 phút thành 2 phút. Đây là hai kịch bản, không phải hai mức xác suất đã biết.

Một câu “lợi ích có thể thấp hơn” chưa đủ. Cần trả lời:

- Ở kịch bản thấp, phương án còn hợp lý theo kỳ đánh giá đã chọn không?
- Giả định nào đáng đo trước vì nó có thể làm đổi kiến nghị?
- Nếu kết quả thí điểm nằm giữa hai mức, ai quyết định chấp nhận?
- Nếu mục tiêu kiểm soát đạt nhưng giá trị tài chính chưa đạt, cần thêm bằng chứng gì?

Không coi kịch bản 2 phút là ngưỡng được phép bỏ qua lỗi thẩm quyền. Hiệu quả kinh tế và tính đúng quy tắc là hai cổng khác nhau.

## 4. Chọn phạm vi thí điểm theo điều cần học

Phạm vi tốt không chỉ là “làm ít người cho rẻ”. Nó phải đủ nhỏ để kiểm soát, đồng thời chứa những trường hợp có thể bác bỏ giả định đầu tư.

### 4.1. Phạm vi đề xuất để xin phê duyệt

Bảng dưới là **thiết kế thí điểm đề xuất**, không phải dữ kiện đã xảy ra hay ngân sách đã được duyệt.

| Thành phần | Phạm vi đề xuất | Lý do |
|---|---|---|
| Giải pháp | Cấu hình giải pháp hiện có | Chi phí thấp hơn phát triển mới; cùng có bằng chứng ban đầu về phân cấp |
| Người dùng | Một đơn vị mua hàng được chọn, người đề nghị và cả hai cấp duyệt liên quan | Đo được thao tác và luồng duyệt đầy đủ |
| Chính sách | Ngưỡng gốc 20 triệu đồng, không đồng thời thay ngưỡng | Tránh trộn ảnh hưởng của công cụ và thay đổi chính sách |
| Hồ sơ vận hành | Toàn bộ phiếu thuộc phạm vi trong cửa sổ đo đã chốt, gồm cả phiếu thiếu chứng từ | Không chọn riêng phiếu dễ để làm đẹp kết quả |
| Kiểm thử có chủ đích | Các ca biên, đầu vào sai và trùng vai trò | Khối lượng vận hành tự nhiên có thể không chứa đủ ca rủi ro |
| Ngoài phạm vi | Triển khai toàn doanh nghiệp, đổi chính sách chi tiêu, xây mới hệ thống | Giữ khả năng kết luận về thay đổi đang thử |
| Kết thúc | Một lần đánh giá tại ngày đã thống nhất; gia hạn cần quyết định và hạn mức mới | Tránh thí điểm kéo dài vô hạn |

Đề xuất dùng một cửa sổ cơ sở 2 tuần và cửa sổ thí điểm 4 tuần liên tiếp có tính chất công việc tương đương. Mốc này cần được chủ quy trình xác nhận theo sản lượng thực tế; không mặc nhiên đủ để kết luận thống kê. Trước khi chạy, phải chốt số phiếu tối thiểu có thể thu được, hạn mức chi và ngày ra quyết định. Đề bài chưa cung cấp ba giá trị này để coi là cam kết đã duyệt.

### 4.2. Hai tập bằng chứng không được trộn

**Tập vận hành** dùng để đo thời gian, số lượng và sai cấp trong điều kiện thực tế của phạm vi. P01–P08 là mẫu minh họa cho cách so sánh.

**Tập kiểm thử có chủ đích** dùng để chứng minh các quy tắc quan trọng. Các lần gửi thử dưới đây không được cộng vào mẫu đo thời gian:

| Ca kiểm thử | Điều cần chứng minh |
|---|---|
| Đủ chứng từ, 19.999.999 đồng | Đến trưởng bộ phận |
| Đủ chứng từ, 20.000.000 đồng | Đến giám đốc; trưởng bộ phận không duyệt thay |
| Đủ chứng từ, 20.000.001 đồng | Đến giám đốc |
| P09: thiếu chứng từ, đúng 20.000.000 đồng | Trả bổ sung, chưa chọn cấp duyệt |
| P10: đủ chứng từ, số tiền 0 | Dừng ở kiểm tra số tiền |
| P11: đủ chứng từ, 12.000.000 đồng, người đề nghị cũng là trưởng bộ phận | Chờ bộ phận mua hàng xử lý ủy quyền, không tự duyệt |
| P12 lần đầu: thiếu chứng từ và số tiền 0 | Yêu cầu sửa số tiền trước, chưa chạy bảng quyết định |
| P12 lần hai: chỉ sửa tiền thành 20.000.000 đồng | Trả bổ sung chứng từ, chưa chuyển giám đốc |
| P12 lần cuối: tiền hợp lệ và đã đủ chứng từ | Chuyển giám đốc theo chính sách gốc |

Bổ sung ca thiếu số tiền và số tiền không nguyên để xác nhận đầy đủ cổng đầu vào. Đây là ca kiểm thử đề xuất theo quy tắc, không phải phiếu vận hành mới trong mẫu P01–P08.

Không thay chính sách sang 25 triệu trong phép đo chính này. Nếu thử thay ngưỡng, tách thử nghiệm phiên bản chính sách và ngày hiệu lực riêng; không gộp kết quả vào so sánh đang dùng ngưỡng 20 triệu.

## 5. Kế hoạch thu bằng chứng và trách nhiệm

| Câu hỏi | Dữ liệu cần thu | Người chịu trách nhiệm đề xuất | Cách kiểm chứng |
|---|---|---|---|
| Có giảm ít nhất 30% thời gian chờ không? | Mã phiếu, gửi đầu, quyết định cuối, giai đoạn, tình trạng chứng từ | Chủ quy trình và BA | Tính lại từng phiếu, không đặt lại đồng hồ sau khi bổ sung |
| Có chuyển sai cấp không? | Số tiền hợp lệ, phiên bản quy tắc, thời điểm đủ chứng từ, cấp nhận đầu tiên | Bộ phận mua hàng | So kỳ vọng theo quy tắc với nhật ký hàng đợi |
| Có ngăn tự duyệt không? | Người đề nghị, người được giao duyệt, kết quả kiểm soát ủy quyền | Chủ kiểm soát quyền | Thực thi ca P11 và kiểm tra quyền thao tác |
| Có tiết kiệm 4 phút hay chỉ 2 phút? | Thời gian thao tác chủ động theo các bước trước và sau | Người vận hành cùng BA | Quan sát hoặc nhật ký thao tác, dùng cùng quy ước |
| Giá trị giờ công có hiện thực hóa được không? | Khối lượng năm, đơn giá giờ công, kế hoạch sử dụng năng lực | Tài chính và quản lý đơn vị | Xác nhận giả định và khoản chi thực sự có thể giảm |
| Chi phí đã đầy đủ chưa? | Báo giá, hạng mục bao gồm, đào tạo, hỗ trợ, chi phí thí điểm | Người phụ trách giải pháp và tài chính | Chốt danh mục chi tăng thêm, tránh tính hai lần |

Quy ước đo thao tác cần trả lời rõ: bắt đầu và kết thúc lúc nào, có tính thời gian đọc chứng từ không, xử lý gián đoạn ra sao, thao tác làm lại có được tính không. Không dùng một vài lượt thao tác thuận lợi để nhân thẳng cho 12.000 phiếu.

Khi so sánh hai giai đoạn, ghi thêm cơ cấu phiếu dưới/từ ngưỡng, mức thiếu chứng từ, số người duyệt sẵn sàng và sự cố vận hành. Nếu cơ cấu khác nhiều, tách nhóm để giải thích trước khi quy toàn bộ cải thiện cho cấu hình mới.

Để tránh bỏ sót phiếu chậm, định nghĩa cửa sổ theo nhóm phiếu gửi đầu trong kỳ và theo dõi đến quyết định cuối. Phiếu chưa hoàn tất phải được báo riêng; không âm thầm loại khỏi báo cáo. Mẫu đề bài không có vấn đề này vì mọi phiếu đều hoàn tất trong cùng ngày.

## 6. Cổng quyết định và ngưỡng dừng

Không nên dùng một dòng “thí điểm đạt” cho cả kiểm soát, hiệu quả, tài chính và sẵn sàng triển khai.

| Cổng | Điều kiện đề xuất | Khi không đạt |
|---|---|---|
| Trước khi chạy | Phạm vi, hạn mức, thời hạn, người xác nhận và phương án quay về được duyệt; các ca kiểm soát bắt buộc đạt | Chưa bắt đầu vận hành thí điểm |
| An toàn trong thí điểm | Không có lỗi chuyển sai cấp, tự duyệt hoặc cho đầu vào sai vượt qua cổng kiểm tra | Tạm dừng luồng bị ảnh hưởng, dùng cách xử lý đã duyệt, sửa và chạy lại đúng ca lỗi trước khi tiếp tục |
| Hiệu quả quy trình | Thời gian chờ trung bình giảm ít nhất 30%; sai cấp bằng 0 trong mẫu | Chưa kiến nghị mở rộng; phân tích nguyên nhân và bổ sung bằng chứng |
| Giá trị đầu tư | Số phút tiết kiệm thực đo và chi phí xác nhận đủ hỗ trợ lập luận theo kỳ đánh giá được duyệt | Tính lại business case, thu hẹp hoặc dừng; không giữ số 4 phút cũ |
| Hạn mức và thời hạn | Không vượt hạn mức và ngày kết thúc đã duyệt | Dừng phát sinh ngoài phạm vi; xin quyết định mới trước khi gia hạn hoặc chi thêm |
| Quyết định mở rộng | Người có thẩm quyền xem xét cả kết quả, rủi ro còn lại và điều kiện sẵn sàng triển khai | Không coi kết quả kỹ thuật đạt là lệnh triển khai toàn bộ |

Với kỳ đánh giá **một năm** và các khoản chi đã cho, mức 3 phút/phiếu là điểm hòa giữa giá trị năng lực quy đổi và chi phí năm đầu của cấu hình. Đây là điểm kiểm tra kinh tế, không phải mục tiêu nghiệp vụ đã được duyệt. Nếu đo dưới 3 phút, BA phải trình lại lập luận; không tự loại bỏ mọi giá trị kiểm soát, cũng không tự tuyên bố dự án vẫn có lãi.

Nếu chưa có số phút thao tác tin cậy, chưa kết luận lợi ích tiền tệ. Nếu phát hiện lỗi thẩm quyền, không đợi hết cửa sổ đo mới xử lý.

Phương án quay về cần được thống nhất trước: ai quyết định dừng, nguồn hồ sơ chuẩn, cách ghi nhận phiếu đang xử lý và cách tránh một phiếu bị duyệt hai lần. Việc quay về không có nghĩa là chấp nhận lỗ hổng cũ mà không kiểm soát bổ sung.

## 7. Bài thực hành

Hãy chuẩn bị hai sản phẩm dựa trên dữ kiện ở mục 1:

### Sản phẩm A: business case một trang

- Nêu quyết định đang xin và phân biệt với quyết định triển khai toàn bộ.
- So sánh ba phương án theo cùng kỳ một năm.
- Tính giờ năng lực, giá trị quy đổi và chênh lệch năm đầu cho kịch bản 4 phút và 2 phút.
- Tính số phút tối thiểu để mỗi phương án thay đổi cân bằng chi phí năm đầu.
- Chỉ ra ba giả định hoặc khoản chi cần xác nhận.
- Kiến nghị một phương án và điều kiện có thể làm bạn thay đổi kiến nghị.

### Sản phẩm B: kế hoạch thí điểm

- Nêu phạm vi người dùng, hồ sơ, chính sách và phần ngoài phạm vi.
- Tách tập vận hành khỏi tập kiểm thử có chủ đích.
- Chỉ định cách đo thời gian chờ, sai cấp, thao tác chủ động và người xác nhận.
- Đặt ngưỡng dừng, thời hạn, hạn mức cần duyệt và phương án quay về.
- Dùng P01–P08 để kiểm tra mục tiêu; nêu giới hạn của kết luận.
- Viết ba dòng truy vết từ giả định hoặc quy tắc đến phép đo/ca thử và bằng chứng cần lưu.

Không chấp nhận kiến nghị chỉ dựa vào tổng lợi ích quy đổi nếu phương án vẫn chuyển sai cấp hoặc cho người đề nghị tự duyệt.

---

## 8. Tự đối chiếu sau khi hoàn thành

### 8.1. Lợi ích theo hai kịch bản

```text
Kịch bản 4 phút:
12.000 × 4 / 60 = 800 giờ/năm
800 × 120.000 = 96.000.000 đồng/năm

Kịch bản 2 phút:
12.000 × 2 / 60 = 400 giờ/năm
400 × 120.000 = 48.000.000 đồng/năm
```

Đơn vị các cột tiền dưới đây là **triệu đồng**.

| Phương án | Chi phí tăng thêm năm đầu | Giá trị quy đổi nếu 4 phút | Chênh lệch năm đầu nếu 4 phút | Giá trị quy đổi nếu 2 phút | Chênh lệch năm đầu nếu 2 phút |
|---|---:|---:|---:|---:|---:|
| Giữ nguyên | 0 theo các khoản đầu tư mới đã cho | 0 lợi ích tăng thêm từ thay đổi | 0 | 0 lợi ích tăng thêm từ thay đổi | 0 |
| Cấu hình | 60 + 12 = 72 | 96 | 24 | 48 | -24 |
| Phát triển mới | 150 + 24 = 174 | 96 | -78 | 48 | -126 |

Dòng giữ nguyên chỉ là đường cơ sở cho **chi phí và lợi ích tăng thêm đang xét**. Không có nghĩa tổ chức hiện không mất tiền vận hành hay không chịu thiệt hại do chậm trễ.

Các chênh lệch này chưa phải lợi nhuận hoặc dòng tiền ròng đã được xác nhận. Chúng dựa trên giá trị năng lực quy đổi và những khoản chi đã cho, chưa tính khoản thiếu nếu có.

### 8.2. Điểm cân bằng của giả định thời gian

Với khối lượng và đơn giá không đổi:

```text
Giá trị quy đổi mỗi 1 phút tiết kiệm
    = 12.000 / 60 × 120.000
    = 24.000.000 đồng/năm

Cấu hình:
72.000.000 / 24.000.000 = 3 phút/phiếu

Phát triển mới:
174.000.000 / 24.000.000 = 7,25 phút/phiếu
```

Ở 4 phút, cấu hình có chênh lệch năm đầu dương theo phép quy đổi này, còn phát triển mới chưa cân bằng chi phí năm đầu. Ở 2 phút, cả hai đều có chênh lệch năm đầu âm.

Không suy ra rằng phát triển mới “không bao giờ hoàn vốn”. Bài này đang xét một năm và chưa có dữ kiện về vòng đời sử dụng, chiết khấu hoặc lợi ích riêng của phát triển mới.

Cũng không suy ra cấu hình phải bị loại ngay nếu chỉ đạt 2 phút. Tổ chức có thể cân nhắc kỳ đánh giá dài hơn hoặc lợi ích kiểm soát, nhưng phải trình một business case cập nhật và xin quyết định rõ ràng. Không âm thầm đổi kỳ tính để làm đẹp kết quả.

### 8.3. Hiệu quả quy trình trên mẫu

| Giai đoạn | Thời gian từng phiếu | Tổng | Trung bình | Sai cấp |
|---|---|---:|---:|---:|
| Trước | P01: 8 giờ; P02: 12 giờ; P03: 10 giờ; P04: 14 giờ | 44 giờ | 11 giờ | 1/4 = 25% |
| Thí điểm | P05: 5 giờ; P06: 7 giờ; P07: 6 giờ; P08: 6 giờ | 24 giờ | 6 giờ | 0/4 = 0% |

```text
Mức giảm thời gian chờ trung bình
    = (11 - 6) / 11 × 100%
    ≈ 45,45%
```

P02 sai cấp vì đúng 20.000.000 đồng nhưng nơi nhận đầu tiên là trưởng bộ phận. P04 và P08 thiếu chứng từ lần đầu nhưng đều đã bổ sung; thời gian bổ sung vẫn nằm trong thời gian chờ.

Mẫu minh họa đạt mục tiêu giảm ít nhất 30% và không sai cấp trong bốn phiếu thí điểm. Tỷ lệ sai cấp giảm **25 điểm phần trăm** từ 25% xuống 0%. Không nên gọi đây là bảo đảm rằng mọi phiếu tương lai đều đúng.

Mẫu chỉ có bốn phiếu mỗi giai đoạn, chưa chứng minh quan hệ nhân quả hoặc khả năng duy trì khi mở rộng. Đặc biệt, mẫu không có thời gian thao tác chủ động, nên chưa xác nhận giả định 4 phút hoặc 2 phút.

### 8.4. Kiến nghị mẫu có điều kiện

> Đề nghị thí điểm cấu hình giải pháp hiện có trong phạm vi hẹp đã duyệt. Hai phương án thay đổi đều có bằng chứng ban đầu về phân cấp, nhưng cấu hình có chi phí năm đầu 72 triệu đồng, thấp hơn phát triển mới là 174 triệu đồng. Với giả định tiết kiệm 4 phút, cấu hình tạo giá trị năng lực quy đổi 96 triệu đồng/năm; nếu chỉ đạt 2 phút, giá trị còn 48 triệu đồng và chưa cân bằng chi phí năm đầu. Vì vậy, ưu tiên đo thao tác thực tế, xác nhận chi phí đầy đủ và kiểm chứng toàn bộ ca kiểm soát trước khi xin mở rộng. Không phê duyệt triển khai rộng chỉ dựa trên mẫu thời gian chờ này.

Kiến nghị này chưa phải phê duyệt chi 72 triệu đồng cho thí điểm. Đó là chi phí năm đầu của phương án cấu hình theo đề bài. Ngân sách riêng, khoản có thể dùng lại và khoản không thu hồi của thí điểm vẫn cần xác nhận.

### 8.5. Ví dụ truy vết bằng chứng

| Mã | Giả định hoặc quy tắc | Phép đo/ca thử | Bằng chứng cần lưu | Người xác nhận đề xuất |
|---|---|---|---|---|
| H-01 | Tiết kiệm 4 phút thao tác/phiếu | So thời gian thao tác trước và trong thí điểm theo cùng quy ước | Phiếu đo, nhật ký thao tác, cách tính trung bình | Quản lý vận hành và tài chính |
| OBJ-01 | Giảm ít nhất 30% thời gian chờ | Tính thời gian từ gửi đầu đến quyết định cuối | Nhật ký từng phiếu, danh sách chưa hoàn tất, báo cáo tính lại | Chủ quy trình |
| BR-03 | Đủ chứng từ và từ 20 triệu thì giám đốc duyệt | Phiếu đúng 20 triệu vào hàng chờ giám đốc; trưởng bộ phận không duyệt thay | Nhật ký định tuyến và kết quả thử quyền | Chủ kiểm soát quyền |

Một bảng số tổng hợp không thay thế được nhật ký hoặc bằng chứng nguồn có thể kiểm tra lại.

## 9. Những lỗi dễ làm business case sai

- **Lấy giờ chờ giảm nhân đơn giá giờ công:** đang định giá thời gian không chứng minh được là lao động.
- **Chỉ tính kịch bản 4 phút:** bỏ qua giả định có thể làm chênh lệch năm đầu đổi dấu.
- **Đồng nhất giá trị quy đổi với tiền tiết kiệm:** chưa chỉ ra khoản chi nào thực sự giảm.
- **Chỉ so chi phí ban đầu:** quên 12 hoặc 24 triệu đồng chi phí định kỳ năm đầu.
- **Cho rằng cấu hình đã qua dữ liệu thử nên không cần thí điểm:** nhầm tính đúng ban đầu với hiệu quả vận hành.
- **Chỉ thử phiếu đủ chứng từ, số tiền thấp:** không kiểm chứng được nhánh bổ sung, ca đúng ngưỡng và quyền tự duyệt.
- **Loại phiếu bổ sung khỏi mẫu thời gian:** làm sai mục tiêu đo từ lần gửi đầu.
- **Dùng kết quả tốt về tốc độ để bỏ qua một ca sai cấp:** vi phạm điều kiện kiểm soát bắt buộc.
- **Kéo dài thí điểm đến khi số đẹp:** thay đổi cửa sổ đo sau khi xem kết quả.
- **Gọi mẫu đạt là triển khai đã được duyệt:** bỏ qua ngân sách, rủi ro và quyết định của người có thẩm quyền.

## 10. Tiêu chí tự kiểm tra sản phẩm

Cho mỗi tiêu chí 0 điểm nếu thiếu, 1 điểm nếu đã đề cập nhưng thiếu bằng chứng, 2 điểm nếu có thể kiểm tra lại:

| Tiêu chí | Dấu hiệu đạt 2 điểm |
|---|---|
| Nhu cầu, phạm vi và quyết định | Nêu rõ mục tiêu 30%, không sai cấp, phạm vi thí điểm và ai duyệt đầu tư |
| Quy tắc và mô hình nhất quán | Giữ đúng thứ tự xác thực tiền → chứng từ → chọn cấp; có kiểm soát không tự duyệt |
| Truy vết đến bằng chứng | Có phép tính hai kịch bản, kế hoạch đo thao tác và ca thử biên có kết quả mong đợi |
| Lựa chọn và giá trị sau thay đổi | Giải thích vì sao chọn cấu hình, khi nào xem xét lại, ngưỡng dừng và giới hạn mẫu |

Ghi ít nhất một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa. Nếu còn ca cho phép duyệt sai thẩm quyền hoặc tự duyệt, phải sửa và chạy lại đúng ca đã lọt lỗi trước khi chấp nhận sản phẩm, dù tổng điểm cao.

**Điểm cần nhớ:** business case hữu ích nhất khi cho thấy điều gì chưa chắc và cần thử điều gì để ra quyết định tốt hơn. Thí điểm phải giảm bất định, không chỉ tạo một bản trình diễn thành công.
