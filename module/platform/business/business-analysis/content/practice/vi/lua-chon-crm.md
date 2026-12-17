---
lessons:
- Lập ma trận Fit-Gap giữa quy trình bán hàng và chức năng CRM
- Đánh giá chuyển dữ liệu khách hàng trùng lặp khi triển khai CRM
- Thực hành chọn phương án CRM từ bản chạy thử và chi phí vòng đời
---

# Chọn CRM cho hai chi nhánh

*Tình huống giả lập. Dùng đề bài và dữ liệu trước khi xem phần tự đối chiếu.*

Hai chi nhánh dùng chung một danh mục khách hàng. Nhân viên chỉ được xem hồ sơ của chi nhánh mình. Quản lý vùng được xem cả hai. Nhóm dữ liệu cần phát hiện trùng, cho phép người có thẩm quyền xác nhận trước khi gộp và giữ được lịch sử của cả hai nguồn. Hai yêu cầu về phân quyền và gộp có kiểm soát đều là điều kiện bắt buộc.

| Mã cũ | Chi nhánh | Mã liên hệ | Mã thành viên | Số lần tương tác |
|---|---|---|---|---:|
| KH-01 | Bắc | LH-77 | TV-20 | 3 |
| KH-02 | Nam | LH-77 | TV-21 | 2 |
| KH-03 | Bắc | LH-88 | TV-20 | 4 |

Mã thành viên là duy nhất cho mỗi khách. Nhiều người có thể dùng chung một đầu mối liên hệ. Mỗi lượt tương tác trong mẫu có mã riêng.

| Bằng chứng chạy thử | Phương án A | Phương án B |
|---|---|---|
| Phân quyền | Đã kiểm tra đủ ba vai trò sau cấu hình | Đã kiểm tra đủ ba vai trò với chức năng có sẵn |
| Gộp hồ sơ | Xem trước, duyệt thủ công và tra lại lịch sử đã chạy thành công | Tự gộp theo mã liên hệ. Nhà cung cấp đề nghị viết thêm chức năng duyệt, chưa chạy thử |
| Chi phí ban đầu | 90 triệu đồng | 45 triệu đồng |
| Chi phí mỗi năm | 36 triệu đồng | 42 triệu đồng |
| Tùy chỉnh bổ sung | Đã bao gồm trong dự toán | 30 triệu đồng trả một lần nếu chọn phương án này |

**Nhiệm vụ.** Lập ma trận Fit-Gap, phân biệt tính năng sẵn có, cấu hình, tùy chỉnh và điểm chưa kiểm chứng. Chạy cùng một bộ dữ liệu trên hai phương án. Đề xuất tiêu chí nghiệm thu sau di chuyển và khuyến nghị cho ba năm, bỏ qua chiết khấu.

**Tự đối chiếu.** KH-01 và KH-03 là cặp cần xác nhận gộp. KH-02 có cùng mã liên hệ với KH-01 nhưng khác khách. Sau khi duyệt đúng, còn hai hồ sơ khách, giữ đủ chín lượt tương tác, trong đó TV-20 có bảy lượt. Kiểm tra người dùng từng chi nhánh trên cả màn hình tìm kiếm và báo cáo xuất ra. Tổng chi phí A là 198 triệu đồng, B là 201 triệu đồng khi tính cả tùy chỉnh. A có bằng chứng đạt hai điều kiện bắt buộc. Chỉ đánh giá lại B sau khi chức năng mới vượt qua cùng bộ thử và nhà cung cấp xác nhận chi phí.

## Cách chấm

Mỗi bài thực hành có bốn tiêu chí. Cho 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng và 2 điểm nếu kiểm tra lại được. Người chấm ghi rõ một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa.

1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định.
2. Đưa ra quy tắc và mô hình nhất quán với dữ liệu, kể cả trường hợp biên.
3. Truy vết được yêu cầu đến ca nghiệm thu và bằng chứng thực tế.
4. Giải thích được lựa chọn, rủi ro còn lại và cách đo sau thay đổi.

Không chấp nhận lời giải cho phép hoàn tiền trùng, gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền dù tổng điểm cao. Yêu cầu người học sửa quy tắc và chạy lại đúng ca đã để lọt sai sót.
