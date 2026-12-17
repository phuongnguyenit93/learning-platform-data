---
chapters:
- Dự án phê duyệt mua hàng
lessons:
- Thực hành đổi ngưỡng phê duyệt và cập nhật yêu cầu, DMN cùng ca kiểm thử
---

# Dự án phê duyệt mua hàng

*Tình huống giả lập. Dùng đề bài và dữ liệu trước khi xem phần tự đối chiếu.*

Bộ phận mua hàng muốn giảm ít nhất 30% thời gian chờ trung bình và không chuyển sai cấp duyệt trong mẫu nghiệm thu. Hiện tại nhân viên gửi phiếu, bộ phận mua hàng chọn cấp duyệt thủ công, người duyệt mới kiểm tra chứng từ. Phiếu thiếu bị trả về cho người đề nghị rồi đi lại từ đầu. Quy trình mục tiêu kiểm tra chứng từ trước khi chọn cấp duyệt.

## Dữ liệu và quy tắc chung cho 11 bài

- Kiểm tra số tiền trước khi gọi bảng quyết định. Nếu thiếu số tiền, số tiền không nguyên hoặc không dương, dừng và yêu cầu sửa số tiền, kể cả khi đồng thời thiếu chứng từ.
- Khi số tiền hợp lệ, kiểm tra chứng từ trước khi so với ngưỡng chọn cấp duyệt. Phiếu thiếu chứng từ phải trả lại để bổ sung, chưa chuyển cho người duyệt.
- Phiếu đủ chứng từ, số tiền nguyên dương dưới 20 triệu đồng do trưởng bộ phận duyệt. Từ đúng 20 triệu đồng trở lên do giám đốc duyệt.
- Người đề nghị không được tự duyệt. Nếu trùng vai trò, chuyển bộ phận mua hàng xử lý ủy quyền trước khi tiếp tục.
- Thời gian chờ trong mẫu tính từ lần gửi đầu đến quyết định cuối cùng, gồm thời gian bổ sung chứng từ. Các phiếu đều hoàn tất trong cùng ngày. Cột cấp duyệt ghi nơi nhận đầu tiên sau khi đủ chứng từ. Các phiếu có chứng từ thiếu đều đã được bổ sung trước quyết định cuối.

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

Kiểm thử biên riêng, không tính vào mẫu đo thời gian. P09 thiếu chứng từ và đúng 20 triệu, P10 đủ chứng từ nhưng số tiền bằng 0. P11 đủ chứng từ 12 triệu nhưng người đề nghị cũng là trưởng bộ phận. P12 vừa thiếu chứng từ vừa có số tiền bằng 0. Gửi lại P12 sau khi chỉ sửa số tiền thành 20 triệu, rồi gửi lần cuối sau khi bổ sung đủ chứng từ. Khi thử thay ngưỡng ở bài kiểm soát thay đổi, dùng một bản sao chính sách áp dụng từ ngày 01/07 với ngưỡng 25 triệu, giữ phiên bản cũ cho phiếu đã nộp trước đó.

Ngày chuyển đổi có 12 phiếu đang chờ trên hệ thống cũ. Nguồn có C01–C12, số tiền của Cnn bằng nn triệu đồng, đủ chứng từ, đều chờ trưởng bộ phận duyệt. Bản chạy thử ghi nhận 12 dòng ở hệ thống mới, nhưng phiếu C07 xuất hiện hai lần và thiếu C09. Các ca kiểm thử quyền duyệt đều đạt.

## Sản phẩm bàn giao theo từng bài

| Bài | Việc cần làm | Cách kiểm tra kết quả |
|---|---|---|
| 1 | Phỏng vấn người đề nghị, bộ phận mua hàng và hai cấp duyệt | Tách dữ kiện từ nhật ký với giả thuyết về nguyên nhân chậm |
| 2 | Vẽ BPMN As-Is | Thể hiện bước chọn cấp thủ công, vòng bổ sung rồi gửi lại và điểm kết thúc |
| 3 | Vẽ BPMN To-Be | Có bước kiểm tra chứng từ, nhánh bổ sung và điểm gọi quyết định chọn cấp |
| 4 | Lập ma trận chênh lệch và viết yêu cầu | Mỗi thay đổi có nguồn, người xác nhận, quy tắc, tiêu chí và mã truy vết |
| 5 | Vẽ sơ đồ phụ thuộc và lập bảng DMN | Các dòng loại trừ nhau và bao phủ mọi đầu vào đã qua kiểm tra |
| 6 | Viết điều kiện FEEL và ca biên | Thử dưới, bằng, trên ngưỡng và phiếu thiếu chứng từ ở đúng ngưỡng |
| 7 | So sánh giữ nguyên, cấu hình và phát triển mới | So tính khả thi, quyền duyệt, chi phí và bằng chứng theo cùng kịch bản |
| 8 | Viết business case và kế hoạch thí điểm | Nêu giả định lợi ích, cách kiểm chứng và ngưỡng dừng |
| 9 | Tổ chức UAT và đối soát phiếu đang chờ | Biên bản nghiệm thu và quyết định triển khai có căn cứ riêng |
| 10 | Định nghĩa hai KPI | Công thức, dữ liệu, mẫu số, cửa sổ đo và người phụ trách phải rõ |
| 11 | Phân tích kết quả và kiến nghị | Báo cáo mức cải thiện, tính đúng thẩm quyền, rủi ro và giới hạn của mẫu |

## Dữ kiện để so sánh phương án

Giữ nguyên không phát sinh đầu tư nhưng vẫn chọn cấp thủ công. Cấu hình giải pháp hiện có tốn 60 triệu đồng ban đầu và 12 triệu đồng mỗi năm. Phát triển mới tốn 150 triệu đồng ban đầu và 24 triệu đồng mỗi năm. Cả hai phương án thay đổi đã chứng minh được quy tắc phân cấp trên dữ liệu thử. Giả sử tiết kiệm được 4 phút thao tác chủ động mỗi phiếu, 12.000 phiếu mỗi năm và chi phí quy đổi 120.000 đồng mỗi giờ. Tính thêm kịch bản chỉ tiết kiệm được 2 phút.

## Kết quả đối chiếu cho người hướng dẫn

| Mã quy tắc | Đủ chứng từ | Điều kiện FEEL trên số tiền | Kết quả mong đợi |
|---|---|---|---|
| BR-01 | Không | `-` | Trả bổ sung |
| BR-02 | Có | `< 20000000` | Trưởng bộ phận |
| BR-03 | Có | `>= 20000000` | Giám đốc |

Bảng dùng chính sách khớp **Unique** sau khi xác thực số tiền. Dấu `-` cho phép mọi giá trị hợp lệ ở cột đó. Bảng quyết định trả bổ sung hoặc chọn cấp duyệt. Việc kiểm tra người duyệt có trùng người đề nghị hay không cần diễn ra trước khi giao quyền thao tác.

- **Truy vết.** BR-03 → REQ-04 → UAT-03. Khi gửi phiếu đủ chứng từ đúng 20 triệu đồng, hồ sơ phải vào hàng chờ giám đốc. Trưởng bộ phận không thể phê duyệt thay. Thử bỏ dấu bằng để biết ca biên có phát hiện lỗi hay không.
- **Hiệu quả.** Trước thay đổi, tổng thời gian chờ là 44 giờ cho bốn phiếu. Sau thay đổi, tổng là 24 giờ cho bốn phiếu. Trung bình giảm từ 11 giờ xuống 6 giờ, xấp xỉ 45,45%. Tỷ lệ sai cấp giảm từ 1/4 xuống 0/4. P02 là phiếu sai cấp. Mẫu nhỏ chưa đủ để khẳng định kết quả sẽ giữ nguyên khi áp dụng rộng.
- **Lợi ích.** Bốn phút trên 12.000 phiếu tương đương 800 giờ, trị giá quy đổi 96 triệu đồng mỗi năm. Nếu chỉ tiết kiệm 2 phút thì giá trị còn 48 triệu đồng. Chi phí năm đầu của cấu hình là 72 triệu đồng, của phát triển mới là 174 triệu đồng. Nên thí điểm cấu hình và đo thời gian thao tác thực tế. Không dùng toàn bộ số giờ chờ giảm được để quy ra tiền công.
- **Ca tách riêng.** P09 trả bổ sung, P10 dừng ở kiểm tra đầu vào, P11 chờ xử lý ủy quyền. P12 ban đầu dừng ở kiểm tra số tiền, chưa chạy bảng. Sau khi sửa tiền, BR-01 trả bổ sung. Lần cuối BR-03 chuyển giám đốc theo ngưỡng gốc. Khi thay ngưỡng, cùng phiếu đủ chứng từ 22 triệu gửi ngày 30/06 và ngày 01/07 phải dùng hai phiên bản khác nhau.
- **Chuyển đổi.** Có thể ký xác nhận phạm vi UAT về quyền duyệt nếu đủ bằng chứng. Hoãn chuyển dữ liệu vì chỉ có 11 mã phiếu đích duy nhất. Tổng tiền đích 76 triệu so với nguồn 78 triệu. Sửa C07 và C09, đối chiếu lại đủ 12 mã, số tiền, trạng thái và người xử lý trước khi xin quyết định triển khai. Nếu quá thời hạn chuyển đổi, duy trì hệ thống cũ làm nguồn chuẩn và ghi lại mọi phát sinh cần chuyển bù.

## Cách chấm

Mỗi bài thực hành có bốn tiêu chí. Cho 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng và 2 điểm nếu kiểm tra lại được. Người chấm ghi rõ một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa.

1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định.
2. Đưa ra quy tắc và mô hình nhất quán với dữ liệu, kể cả trường hợp biên.
3. Truy vết được yêu cầu đến ca nghiệm thu và bằng chứng thực tế.
4. Giải thích được lựa chọn, rủi ro còn lại và cách đo sau thay đổi.

Không chấp nhận lời giải cho phép hoàn tiền trùng, gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền dù tổng điểm cao. Yêu cầu người học sửa quy tắc và chạy lại đúng ca đã để lọt sai sót.
