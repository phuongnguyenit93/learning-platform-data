---
lessons:
- Mô hình hóa vòng đời đơn hàng từ đặt hàng đến trả hàng
- Đặc tả hoàn tiền từng phần và giới hạn số tiền còn được hoàn
- Thực hành nghiệm thu đơn hàng có hai lần trả và một yêu cầu hoàn trùng
- Thực hành chia nhỏ tính năng hoàn tiền và xử lý thay đổi giữa sprint
---

# Đơn hàng được hoàn tiền hai lần

*Tình huống giả lập. Dùng đề bài và dữ liệu trước khi xem phần tự đối chiếu.*

Đơn DH-17 đã thanh toán 900.000 đồng và giao thành công. Khách được hoàn tối đa số tiền đã thanh toán. Mỗi lần trả hàng hợp lệ có một mã yêu cầu riêng. Khi gửi lại cùng mã và cùng nội dung, hệ thống trả lại kết quả đã ghi. Nếu cùng mã nhưng nội dung khác, bộ phận vận hành phải kiểm tra trước khi xử lý. Trong bài này, các giao dịch hợp lệ được xác nhận ngay.

| Thứ tự nhận | Mã yêu cầu | Số tiền (đồng) | Tình huống |
|---|---|---:|---|
| 1 | HT-01 | 300.000 | Trả mặt hàng thứ nhất |
| 2 | HT-02 | 200.000 | Trả mặt hàng thứ hai |
| 3 | HT-02 | 200.000 | Thiết bị gửi lại do mất phản hồi |
| 4 | HT-02 | 250.000 | Cùng mã, khác số tiền |
| 5 | HT-03 | 400.001 | Yêu cầu mới |

**Nhiệm vụ.** Vẽ vòng đời đơn từ đặt hàng đến hoàn tiền. Ghi rõ trạng thái đơn, trạng thái từng giao dịch và số dư có thể hoàn sau mỗi dòng. Viết hai user story có thể nghiệm thu riêng cho hoàn từng phần và gửi lại yêu cầu. Nếu phát hiện rủi ro hoàn trùng giữa sprint, hãy chỉ ra phần nào bắt buộc phải xử lý trước khi phát hành.

**Tự đối chiếu.** Hai lần hoàn hợp lệ có tổng 500.000 đồng. Số dư sau năm dòng lần lượt là 600.000, 400.000, 400.000, 400.000 và 400.000 đồng. Dòng 3 trả lại kết quả cũ, dòng 4 chuyển kiểm tra xung đột, dòng 5 bị từ chối vì vượt số dư. Đơn vẫn ở trạng thái hoàn một phần. Thử một yêu cầu mới đúng 400.000 đồng để kiểm tra ranh giới chuyển sang hoàn toàn bộ.

| Điều kiện ban đầu | Thao tác | Kết quả chấp nhận |
|---|---|---|
| HT-02 đã hoàn 200.000 đồng | Gửi lại HT-02 cùng nội dung | Cùng kết quả, cùng mã giao dịch, chỉ một lần ghi nhận tiền ra cho HT-02 |
| Còn được hoàn 400.000 đồng | Gửi mã mới với 400.001 đồng | Báo vượt hạn mức, số dư giữ nguyên |
| Còn được hoàn 400.000 đồng | Gửi mã mới với 400.000 đồng | Số dư bằng 0, trạng thái đơn chuyển sang hoàn toàn bộ |

**Điểm cần bảo vệ khi trình bày.** Có thể tách phần tra cứu lịch sử và cảnh báo cho nhân viên sang đợt sau. Khả năng ngăn ghi tiền hai lần phải được kiểm chứng trước khi mở luồng hoàn tiền cho khách hàng.

## Cách chấm

Mỗi bài thực hành có bốn tiêu chí. Cho 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng và 2 điểm nếu kiểm tra lại được. Người chấm ghi rõ một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa.

1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định.
2. Đưa ra quy tắc và mô hình nhất quán với dữ liệu, kể cả trường hợp biên.
3. Truy vết được yêu cầu đến ca nghiệm thu và bằng chứng thực tế.
4. Giải thích được lựa chọn, rủi ro còn lại và cách đo sau thay đổi.

Không chấp nhận lời giải cho phép hoàn tiền trùng, gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền dù tổng điểm cao. Yêu cầu người học sửa quy tắc và chạy lại đúng ca đã để lọt sai sót.
