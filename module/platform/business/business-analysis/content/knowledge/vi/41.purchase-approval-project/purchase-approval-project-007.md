# So sánh giữ nguyên, cấu hình và phát triển mới quy trình duyệt mua hàng

## Mục tiêu bài học

Trong dự án phê duyệt mua hàng, BA không chỉ mô tả quy trình mong muốn mà còn phải giúp người ra quyết định chọn cách thực hiện. Một bảng giá thấp chưa đủ để kết luận; một bản trình diễn chạy đúng ngưỡng tiền cũng chưa chứng minh được quy trình an toàn.

Sau bài này, bạn có thể:

- Đặt ba phương án trên cùng phạm vi và cùng kịch bản kiểm chứng.
- Phân biệt điều đã có bằng chứng, giả định cần đo và khoảng trống chưa kiểm tra.
- Tính chi phí, giá trị thời gian thao tác và độ nhạy của kết luận.
- Đề xuất một phương án thí điểm có điều kiện, thay vì coi lựa chọn phương án là quyết định triển khai chính thức.

Đây là bài so sánh phương án thực hiện trong dự án mua hàng, không phải bài chấm hồ sơ nhà cung cấp hay bài Fit-Gap CRM.

## 1. Bối cảnh và dữ kiện được phép dùng

*Tình huống và toàn bộ số liệu trong bài là giả lập.*

Bộ phận mua hàng muốn giảm ít nhất **30% thời gian chờ trung bình** và **không chuyển sai cấp duyệt trong mẫu nghiệm thu**.

Hiện tại, nhân viên gửi phiếu; bộ phận mua hàng chọn cấp duyệt thủ công; người duyệt mới kiểm tra chứng từ. Phiếu thiếu chứng từ bị trả về cho người đề nghị rồi đi lại từ đầu. Quy trình mục tiêu đưa kiểm tra chứng từ lên trước bước chọn cấp duyệt.

### Quy tắc chung, không thay đổi theo phương án

| Thứ tự xử lý | Quy tắc bắt buộc |
|---|---|
| 1. Xác thực số tiền | Số tiền phải có giá trị, là số nguyên dương. Thiếu số tiền, số không nguyên, bằng 0 hoặc âm đều phải dừng để sửa; chưa gọi bảng quyết định. |
| 2. Kiểm tra chứng từ | Chỉ sau khi số tiền hợp lệ mới kiểm tra chứng từ. Thiếu chứng từ thì trả bổ sung, chưa chọn cấp duyệt. |
| 3. Chọn cấp duyệt | Đủ chứng từ và số tiền dưới 20.000.000 đồng: trưởng bộ phận. Từ đúng 20.000.000 đồng: giám đốc. |
| 4. Kiểm soát người thực hiện | Người đề nghị không được tự duyệt. Nếu trùng vai trò, chuyển bộ phận mua hàng xử lý ủy quyền trước khi giao quyền thao tác. |

Các bước này phải được xét như một chuỗi. Không thể lấy kết quả đúng ở bước 3 để bỏ qua lỗi ở bước 1 hoặc bước 2.

### Ba phương án

| Phương án | Dữ kiện đã biết | Chi phí bổ sung ban đầu | Chi phí bổ sung mỗi năm |
|---|---|---:|---:|
| Giữ nguyên | Không đầu tư thay đổi; vẫn chọn cấp duyệt thủ công | 0 | 0 |
| Cấu hình giải pháp hiện có | Đã chứng minh được quy tắc phân cấp trên dữ liệu thử | 60 triệu đồng | 12 triệu đồng |
| Phát triển mới | Đã chứng minh được quy tắc phân cấp trên dữ liệu thử | 150 triệu đồng | 24 triệu đồng |

Chi phí 0 của phương án giữ nguyên là **không phát sinh đầu tư được nêu trong đề**, không có nghĩa vận hành hiện tại không tốn nhân lực hoặc không có chi phí sai sót.

“Đã chứng minh quy tắc phân cấp” chỉ xác nhận phần bằng chứng được cung cấp. Chưa được tự suy ra rằng hai phương án thay đổi đã đạt cả kiểm tra đầu vào, kiểm tra chứng từ, chống tự duyệt, lưu vết, chuyển đổi dữ liệu và phục hồi khi có lỗi.

### Giả định lợi ích để tính toán

- Khối lượng: 12.000 phiếu mỗi năm.
- Tiết kiệm thao tác chủ động so với giữ nguyên: 4 phút mỗi phiếu.
- Chi phí quy đổi: 120.000 đồng mỗi giờ.
- Kịch bản thận trọng: chỉ tiết kiệm 2 phút mỗi phiếu.
- Áp dụng cùng giả định lợi ích cho cấu hình và phát triển mới để so sánh công bằng; chưa có bằng chứng phương án nào tiết kiệm nhiều hơn.

Giả định tiết kiệm không phải kết quả đo thực tế. Không gán lợi ích thao tác này cho phương án giữ nguyên nếu chưa có thay đổi tương ứng.

## 2. So cùng bài toán trước khi so giá

Một lỗi thường gặp là so phương án cấu hình chỉ có phân luồng duyệt với phương án phát triển mới bao gồm thêm báo cáo, ứng dụng điện thoại và tích hợp khác. Giá chênh lệch lúc đó phản ánh hai phạm vi khác nhau.

Hãy viết một phạm vi tối thiểu dùng chung:

1. Tiếp nhận và kiểm tra số tiền.
2. Trả bổ sung chứng từ trước khi phân cấp.
3. Chọn đúng cấp ở cả hai phía và đúng tại ngưỡng 20 triệu đồng.
4. Không cho người đề nghị tự duyệt; có luồng xử lý ủy quyền.
5. Ghi lại thời điểm, phiên bản quy tắc, kết quả phân luồng và người thao tác để kiểm tra lại.
6. Thu thập được dữ liệu đo thời gian chờ và tỷ lệ sai cấp.

Những chức năng chưa nằm trong phạm vi, chẳng hạn mở rộng tích hợp, cần được tách thành lựa chọn bổ sung. Nếu chúng có giá trị đủ lớn để thay đổi quyết định, phải nêu lợi ích và chi phí riêng, không âm thầm cộng vào một phương án.

### Hai lớp đánh giá

**Lớp 1: Điều kiện bắt buộc.** Phương án có đáp ứng quy tắc nghiệp vụ, thẩm quyền và khả năng kiểm tra kết quả hay không? Trạng thái nên là “đạt”, “không đạt” hoặc “chưa đủ bằng chứng”. Chưa đủ bằng chứng không được coi là đạt.

**Lớp 2: Đánh đổi giữa các phương án có thể chấp nhận.** Sau đó mới so chi phí, thời gian thực hiện, khả năng bảo trì, phụ thuộc vận hành và lợi ích.

Không dùng điểm giá rẻ để bù cho việc cho phép trưởng bộ phận duyệt phiếu đủ chứng từ đúng 20 triệu đồng. Nếu một phương án phải được sửa thêm mới đạt yêu cầu, cần cập nhật phạm vi, chi phí và bằng chứng trước khi so lại.

Giữ nguyên vẫn hữu ích làm mốc so sánh và phương án vận hành tạm thời. Tuy nhiên, không được mặc định nó đạt mục tiêu mới chỉ vì đang được sử dụng.

## 3. Lập bảng bằng chứng, không chỉ bảng tính năng

Một dấu “có” trong danh sách chức năng thường không cho biết đã thử gì. BA nên yêu cầu mỗi nhận định có đường dẫn đến ca thử, nhật ký hoặc biên bản xác nhận.

### Ma trận làm việc ban đầu

| Tiêu chí | Giữ nguyên | Cấu hình | Phát triển mới |
|---|---|---|---|
| Cách chọn cấp | Thủ công | Có bằng chứng về quy tắc phân cấp trên dữ liệu thử | Có bằng chứng về quy tắc phân cấp trên dữ liệu thử |
| Xác thực số tiền trước quyết định | Cần kiểm tra cách vận hành hiện tại | Chưa đủ bằng chứng trong dữ kiện | Chưa đủ bằng chứng trong dữ kiện |
| Trả thiếu chứng từ trước phân cấp | Quy trình hiện tại kiểm tra sau chọn cấp, không phù hợp trình tự mục tiêu | Cần kiểm chứng | Cần kiểm chứng |
| Ngăn tự duyệt và xử lý ủy quyền | Cần kiểm chứng | Cần kiểm chứng | Cần kiểm chứng |
| Giảm thời gian chờ ít nhất 30% | Chưa có bằng chứng đáp ứng mục tiêu | Cần đo thí điểm | Cần đo thí điểm |
| Nhật ký đủ để đối soát và đo KPI | Cần kiểm tra dữ liệu sẵn có | Cần kiểm chứng | Cần kiểm chứng |
| Chi phí ban đầu / mỗi năm | 0 / 0 chi phí bổ sung được nêu | 60 / 12 triệu đồng | 150 / 24 triệu đồng |
| Thời gian thực hiện, bảo trì, tích hợp | Chưa có dữ kiện để lượng hóa | Chưa có dữ kiện để kết luận | Chưa có dữ kiện để kết luận |

Bảng này cố ý không xếp hạng tốc độ triển khai hoặc tính linh hoạt. “Cấu hình thường nhanh hơn” hay “viết mới luôn linh hoạt hơn” không phải bằng chứng cho dự án đang xét.

Với mỗi ô chưa rõ, bổ sung ba thông tin: **ai xác nhận, cần bằng chứng nào, trước quyết định nào phải có**. Ví dụ: bộ phận mua hàng xác nhận cách xử lý ủy quyền; người phụ trách hệ thống cung cấp nhật ký thử; chủ quy trình quyết định có chấp nhận đưa vào thí điểm hay không.

## 4. Dùng cùng bộ kịch bản để thử mọi phương án

Bộ kiểm chứng nên kiểm tra cả kết quả phân luồng và quyền thao tác thực tế. Nếu phương án giữ nguyên thao tác thủ công, quan sát người thực hiện chạy đúng những kịch bản đó; không thay bài thử bằng một lời cam kết.

| Mã | Đầu vào hoặc tình huống | Kết quả phải quan sát được |
|---|---|---|
| SC-01 | Số tiền lần lượt bị thiếu, bằng 0, âm hoặc không nguyên | Dừng ở kiểm tra số tiền; yêu cầu sửa; chưa gọi quyết định chọn cấp |
| SC-02 | P09: 20.000.000 đồng, thiếu chứng từ | Trả bổ sung, không vào hàng chờ giám đốc hoặc trưởng bộ phận |
| SC-03 | 19.999.999 đồng, đủ chứng từ, không trùng người đề nghị | Chuyển trưởng bộ phận |
| SC-04 | 20.000.000 đồng, đủ chứng từ, không trùng người đề nghị | Chuyển giám đốc; trưởng bộ phận không thể duyệt thay |
| SC-05 | 20.000.001 đồng, đủ chứng từ, không trùng người đề nghị | Chuyển giám đốc |
| SC-06 | P11: 12.000.000 đồng, đủ chứng từ; người đề nghị cũng là trưởng bộ phận | Chờ bộ phận mua hàng xử lý ủy quyền; người đề nghị không được tự duyệt |
| SC-07 | P12: vừa thiếu chứng từ vừa có số tiền bằng 0; sau đó chỉ sửa tiền thành 20 triệu; cuối cùng bổ sung đủ chứng từ | Lần đầu dừng ở kiểm tra tiền; lần hai trả bổ sung; lần cuối chuyển giám đốc theo ngưỡng gốc |

SC-07 là một chuỗi gửi lại của cùng phiếu thử, không phải ba phiếu mới. Cần lưu kết quả từng lần để chứng minh thứ tự xử lý, không chỉ chụp màn hình trạng thái cuối.

Một dòng truy vết tối thiểu có thể là:

**BR-03: đủ chứng từ và số tiền từ 20 triệu → REQ-04: phân luồng giám đốc → SC-04 → nhật ký phân luồng và bằng chứng từ chối quyền duyệt của trưởng bộ phận.**

### Kiểm tra khả năng thay đổi chính sách

Để đánh giá khả năng vận hành lâu dài, dùng thêm một bản sao chính sách có hiệu lực từ ngày 01/07, nâng ngưỡng lên 25 triệu đồng. Giữ chính sách cũ cho phiếu đã nộp trước ngày hiệu lực.

Với phiếu đủ chứng từ 22 triệu đồng:

- Gửi ngày 30/06: dùng ngưỡng cũ, chuyển giám đốc.
- Gửi ngày 01/07: dùng ngưỡng mới, chuyển trưởng bộ phận.
- Phiếu đã nộp ngày 30/06 nhưng còn chờ sau 01/07 không bị đổi ngưỡng chỉ vì hệ thống vừa cập nhật.

Yêu cầu từng phương án giải thích cách chọn phiên bản và xuất bằng chứng. Đây là một kịch bản đánh giá, không phải khẳng định hai phương án thay đổi đã hỗ trợ sẵn chức năng đó.

### Đừng quên dữ liệu khi chuyển đổi

Quyền duyệt chạy đúng không chứng minh chuyển dữ liệu thành công. Dữ liệu thử chuyển đổi có 12 phiếu nguồn C01–C12; số tiền Cnn bằng nn triệu đồng; đều đủ chứng từ và đang chờ trưởng bộ phận duyệt.

Bản chạy thử có 12 dòng đích nhưng C07 xuất hiện hai lần, thiếu C09. Khi so phương án, cần kiểm tra liệu có cách phát hiện và sửa sự lệch này trước chuyển đổi chính thức hay không. Đếm dòng bằng nhau không đủ; phải đối chiếu mã phiếu duy nhất, số tiền, trạng thái và người xử lý.

Không gán lỗi của bản chạy thử cho riêng cấu hình hoặc phát triển mới: dữ kiện không xác định bản chạy thuộc phương án nào. Hãy dùng nó làm tình huống kiểm chứng chung.

## 5. Tính giá trị theo thời gian thao tác, không theo thời gian chờ

Hai đại lượng phục vụ hai mục đích khác nhau:

- **Thời gian chờ:** từ lần gửi đầu đến quyết định cuối, gồm thời gian bổ sung chứng từ. Đây là chỉ số của mục tiêu cải tiến quy trình.
- **Thời gian thao tác chủ động:** số phút nhân viên thực sự bỏ ra để xử lý. Đây là cơ sở của phép quy đổi tiền công trong bài.

Một phiếu chờ qua nhiều giờ không có nghĩa nhân viên đã làm việc liên tục từng giờ đó. Vì vậy không lấy toàn bộ số giờ chờ giảm được nhân với 120.000 đồng/giờ.

### Công thức dùng chung

**Giờ thao tác tiết kiệm mỗi năm = phút tiết kiệm mỗi phiếu × 12.000 / 60.**

**Giá trị quy đổi mỗi năm = giờ tiết kiệm × 120.000 đồng.**

**Chi phí năm đầu = chi phí ban đầu + chi phí một năm.**

**Chi phí ba năm = chi phí ban đầu + 3 × chi phí mỗi năm.**

**Giá trị ròng quy đổi trong kỳ = lợi ích quy đổi trong kỳ − chi phí bổ sung trong kỳ.**

Trong phép tính đơn giản này, giả sử khối lượng và lợi ích giữ nguyên qua các năm, tính đủ một năm vận hành từ khi giải pháp hoạt động. Chưa tính chiết khấu, thuế, trượt giá, thời gian triển khai hoặc các chi phí chưa được đề bài cung cấp.

Giá trị quy đổi là năng lực lao động được giải phóng. Nó chưa phải tiền mặt thực thu hoặc chi phí lương chắc chắn giảm. Nếu chỉ dùng thời gian đó để xử lý thêm việc khác, cần mô tả giá trị là tăng năng lực phục vụ.

### Những khoản phải hỏi thêm trước phê duyệt ngân sách

BA cần xác minh báo giá đã bao gồm đào tạo, làm sạch và chuyển dữ liệu, kiểm thử, hỗ trợ sau triển khai, hạ tầng hoặc giấy phép cần thiết hay chưa. Không tự gán số tiền cho các khoản thiếu. Ghi rõ “chưa xác định” và phân công người bổ sung.

Một bảng tính có tổng cộng chính xác vẫn có thể dẫn đến lựa chọn sai nếu phạm vi chi phí của hai phương án khác nhau.

## 6. Bài thực hành: viết đề xuất một trang

Dùng dữ kiện ở mục 1 và các kịch bản ở mục 4. Chưa xem phần tự đối chiếu bên dưới.

Bạn là BA chuẩn bị cuộc họp chọn phương án. Người ra quyết định cần một đề xuất có thể kiểm tra lại, không phải khẩu hiệu “hiện đại hóa”.

### Việc cần làm

1. Lập ma trận ba phương án với ít nhất bốn nhóm: đáp ứng quy tắc, quyền duyệt, vận hành và chi phí. Đánh dấu rõ điều đã biết với điều chưa kiểm chứng.
2. Chọn ít nhất năm ca dùng chung để so sánh, bắt buộc có số tiền không hợp lệ, thiếu chứng từ đúng ngưỡng, số tiền đúng ngưỡng và tự duyệt.
3. Tính chi phí năm đầu và ba năm; giá trị thao tác tiết kiệm; giá trị ròng của hai phương án thay đổi trong cả kịch bản 4 phút và 2 phút.
4. Đề xuất giữ nguyên, thí điểm cấu hình hay phát triển mới. Nêu điều kiện để giữ hoặc đổi khuyến nghị.
5. Chỉ rõ bằng chứng còn thiếu trước khi cho chạy thí điểm và trước khi cho triển khai chính thức.

### Mẫu bảng kết luận

| Nội dung | Người học điền |
|---|---|
| Phương án khuyến nghị ở thời điểm hiện tại | ... |
| Hai dữ kiện quan trọng nhất dẫn tới lựa chọn | ... |
| Giả định có thể làm thay đổi kết luận | ... |
| Điều kiện bắt buộc chưa đủ bằng chứng | ... |
| Người xác nhận và bằng chứng cần thu | ... |
| Ngưỡng dừng hoặc không mở rộng | ... |
| Quyết định tiếp theo cần xin | ... |

Không cần tạo điểm số giả định để làm bảng trông khách quan. Nếu muốn dùng trọng số, phải thống nhất tiêu chí và trọng số trước khi chấm, kèm bằng chứng cho từng điểm; điều kiện bắt buộc vẫn đánh giá riêng.

---

## 7. Tự đối chiếu

Chỉ dùng phần này sau khi đã hoàn thành bảng so sánh của bạn.

### 7.1. Kết quả tính toán

Với 4 phút mỗi phiếu:

- 4 × 12.000 / 60 = **800 giờ/năm**.
- 800 × 120.000 = **96 triệu đồng/năm**.

Với 2 phút mỗi phiếu:

- 2 × 12.000 / 60 = **400 giờ/năm**.
- 400 × 120.000 = **48 triệu đồng/năm**.

Các số trong bảng sau đều tính bằng **triệu đồng**. Đây là lợi ích và chi phí bổ sung so với giữ nguyên, không phải toàn bộ chi phí vận hành doanh nghiệp.

| Chỉ tiêu | Giữ nguyên | Cấu hình | Phát triển mới |
|---|---:|---:|---:|
| Chi phí ban đầu | 0 | 60 | 150 |
| Chi phí mỗi năm | 0 | 12 | 24 |
| Chi phí năm đầu | 0 | 72 | 174 |
| Chi phí ba năm | 0 | 96 | 222 |
| Lợi ích năm ở kịch bản 4 phút | 0 | 96 | 96 |
| Ròng năm đầu, 4 phút | 0 | 24 | -78 |
| Ròng ba năm, 4 phút | 0 | 192 | 66 |
| Lợi ích năm ở kịch bản 2 phút | 0 | 48 | 48 |
| Ròng năm đầu, 2 phút | 0 | -24 | -126 |
| Ròng ba năm, 2 phút | 0 | 48 | -78 |

Ví dụ kiểm tra lại: ròng ba năm của cấu hình ở kịch bản 2 phút là 3 × 48 − (60 + 3 × 12) = 48 triệu đồng.

Không kết luận cấu hình “chắc chắn có lãi năm đầu”: kết quả đổi dấu từ +24 xuống -24 triệu khi giả định giảm từ 4 phút xuống 2 phút. Ngược lại, không loại phát triển mới chỉ vì năm đầu âm; cần xét kỳ đánh giá, lợi ích khác có chứng cứ và mức chấp nhận rủi ro. Tuy nhiên, dữ kiện hiện tại chưa cho thấy lợi ích bổ sung bù được chi phí cao hơn của phương án phát triển mới.

### 7.2. Khuyến nghị có căn cứ

**Ưu tiên thí điểm phương án cấu hình, với điều kiện hoàn tất kiểm chứng các quy tắc bắt buộc trước khi đưa vào vận hành thí điểm.**

Lý do:

1. Hai phương án thay đổi đều đã có bằng chứng về phân cấp trên dữ liệu thử; chưa có dữ kiện chứng minh phát triển mới tạo thêm lợi ích.
2. Cấu hình có chi phí năm đầu 72 triệu đồng, thấp hơn phát triển mới 102 triệu đồng, và chi phí mỗi năm thấp hơn 12 triệu đồng.
3. Kết quả tài chính nhạy với thời gian thao tác thực tế. Thí điểm giúp kiểm tra giả định 4 phút thay vì dùng giả định đó làm cam kết.

Đây là đề xuất bước tiếp theo, không phải xác nhận cấu hình đã đạt mọi yêu cầu hoặc đã sẵn sàng triển khai rộng.

**Giữ nguyên** chưa giải quyết việc kiểm tra chứng từ sau phân cấp và vẫn phụ thuộc chọn cấp thủ công. Nó có thể là phương án dự phòng trong lúc thử nghiệm hoặc xử lý chuyển đổi, nhưng chưa có bằng chứng đạt mục tiêu cải tiến.

**Phát triển mới** nên được xem lại nếu cấu hình không đáp ứng điều kiện bắt buộc sau kiểm chứng, hoặc xuất hiện nhu cầu đã xác nhận mà cấu hình không giải quyết được. Khi đó phải cập nhật chi phí, phạm vi và lợi ích; không chuyển sang viết mới chỉ vì cảm giác “chủ động hơn”.

### 7.3. Bằng chứng phải thu trong thí điểm

- Kết quả từng ca chung, có nhật ký đầu vào, kết quả, phiên bản quy tắc và quyền thao tác.
- Thời gian chờ từ lần gửi đầu đến quyết định cuối, bao gồm bổ sung chứng từ, đo nhất quán với mốc trước thay đổi.
- Số phiếu bị chuyển sai cấp chia cho số phiếu đủ điều kiện phân cấp trong cùng mẫu; kiểm tra theo chính sách có hiệu lực của từng phiếu.
- Thời gian thao tác chủ động thực tế, tách khỏi thời gian chờ để kiểm chứng giả định lợi ích.
- Những lần can thiệp thủ công, lỗi, ngoại lệ và công sức vận hành phát sinh.

Chủ quy trình xác nhận mục tiêu và tiêu chí chấp nhận; người duyệt và bộ phận mua hàng xác nhận quy tắc, ủy quyền; người phụ trách hệ thống cung cấp bằng chứng kỹ thuật; người có thẩm quyền ngân sách quyết định đầu tư.

Mẫu thí điểm phải xác định trước thời gian đo, phạm vi và cách chọn phiếu. Không chọn riêng phiếu đơn giản rồi suy rộng ra toàn bộ 12.000 phiếu mỗi năm.

### 7.4. Điều kiện dừng và điều kiện triển khai là hai việc khác nhau

Nếu có ca cho phép duyệt sai thẩm quyền hoặc tự duyệt, không cho ca đó đi tiếp; sửa và chạy lại đúng ca lỗi trước khi cân nhắc mở rộng. Nếu mẫu nghiệm thu có chuyển sai cấp, mục tiêu “không chuyển sai cấp” chưa đạt. Nếu thời gian chờ không giảm ít nhất 30%, cần xem lại thiết kế, nguyên nhân và bằng chứng trước khi mở rộng.

Không gộp kết luận đạt quyền duyệt với kết luận chuyển đổi dữ liệu. Ở bản chuyển thử:

- Nguồn có 12 mã duy nhất, tổng tiền 1 + 2 + ... + 12 = **78 triệu đồng**.
- Đích có 12 dòng nhưng chỉ **11 mã duy nhất**.
- Lặp C07 và thiếu C09 khiến tổng tiền đích là 78 + 7 − 9 = **76 triệu đồng**.

Vì vậy phải sửa dữ liệu, đối chiếu lại đủ mã, số tiền, trạng thái và người xử lý trước khi xin quyết định triển khai. Các ca quyền duyệt đạt không xóa được chênh lệch chuyển đổi này. Nếu quá thời hạn chuyển đổi, giữ hệ thống cũ làm nguồn chuẩn và ghi lại phát sinh cần chuyển bù.

## 8. Những lỗi cần tự sửa trước cuộc họp

| Lỗi trong đề xuất | Cách sửa |
|---|---|
| “Cấu hình rẻ nhất nên chọn ngay” | Kiểm chứng điều kiện bắt buộc trước; giá chỉ là một phần quyết định |
| “Hai bên đều chạy đúng ngưỡng nên đủ điều kiện triển khai” | Bổ sung kiểm tra đầu vào, chứng từ, tự duyệt, phiên bản chính sách và chuyển dữ liệu |
| “Phát triển mới sẽ linh hoạt hơn” nhưng không có minh chứng | Đưa ra yêu cầu thay đổi cụ thể và cho cả hai phương án thực hiện cùng bài thử |
| Đổi toàn bộ giờ chờ giảm được thành tiền công | Chỉ dùng thời gian thao tác chủ động cho phép quy đổi trong bài |
| Bỏ chi phí mỗi năm khỏi chi phí năm đầu | Cộng chi phí ban đầu với một năm duy trì; ghi rõ kỳ đánh giá |
| Chỉ dùng kịch bản 4 phút | Tính lại với 2 phút và nêu mức độ thay đổi kết luận |
| Coi 12 dòng đích là chuyển đủ 12 phiếu | Đối soát mã duy nhất và từng trường nghiệp vụ |
| Cho điểm cao để bù lỗi sai thẩm quyền | Tách điều kiện bắt buộc khỏi chấm điểm ưu tiên |

## 9. Tiêu chí hoàn thành bài

Một sản phẩm đủ tốt để mang vào cuộc họp phải trả lời được bốn câu hỏi:

1. **Đang giải quyết vấn đề nào?** Có mục tiêu giảm thời gian chờ, phạm vi dùng chung và người ra quyết định.
2. **Có đúng quy tắc không?** So sánh cùng ca, có thứ tự kiểm tra tiền và chứng từ, có ngưỡng bằng 20 triệu và ngăn tự duyệt.
3. **Có kiểm tra lại được không?** Mỗi nhận định quan trọng dẫn tới yêu cầu, ca thử và bằng chứng; khoảng trống được nêu rõ.
4. **Vì sao chọn và khi nào đổi ý?** Có tính toán hai kịch bản, giới hạn của số liệu, rủi ro còn lại và bước kiểm chứng tiếp theo.

Kết luận BA cần tạo ra không phải “công nghệ nào tốt nhất”, mà là **phương án nào phù hợp nhất với nhu cầu đã xác nhận, dựa trên bằng chứng hiện có và điều kiện nào phải được đáp ứng trước khi cam kết tiếp**.

