---
lessons:
  - "Thiết kế hàng chờ ghép trận theo khu vực và nhóm bạn rồi xử lý trường hợp một người hủy tìm"
  - "Duy trì danh tính người chơi khi chuyển từ máy tính sang điện thoại và phát hiện hai bản lưu xung đột"
  - "Thử chơi chéo giữa máy tính và điện thoại rồi từ chối phiên có giao thức không tương thích"
  - "Theo dõi số phòng hoạt động, thời gian chờ ghép trận và tỷ lệ nối lại thành công khi tăng tải"
---

# Từ hàng chờ đến phiên chơi hai người

Hai người G01 và G02 muốn chơi hợp tác từ máy tính và điện thoại. Đây là bài mô phỏng, mọi ngưỡng do nhóm thử đặt. Một nhóm bạn chỉ được có một yêu cầu tìm trận còn hiệu lực. Máy chủ chỉ ghép khi hai bên cùng chế độ, giao thức và cùng đồng ý chơi chéo. Ưu tiên khu vực gần nhất mà cả hai đo được độ trễ dưới 120 ms. Không tự tách nhóm khi hết hạn.

| Ca | Dữ kiện | Điều cần quan sát |
|---|---|---|
| N1 | Cùng giao thức 7, cả hai bật chơi chéo, khu vực Đông có độ trễ 42 và 90 ms, Tây có 130 và 25 ms | Chọn vùng thỏa cả hai người |
| N2 | Điện thoại chỉ hỗ trợ giao thức 6 | Đưa ra thông báo và yêu cầu cập nhật trước khi tham gia |
| N3 | G02 hủy sau 15 giây, phản hồi ghép thành công về sau 17 giây | Không chuyển vào phòng ngoài ý muốn |
| N4 | Hết thời gian tìm ở giây 30, người chơi nhấn thử lại ở giây 31 | Ghi hai mã yêu cầu và xử lý dứt điểm mã cũ |
| N5 | Chủ phòng rời trước khi cả hai sẵn sàng, lời mời cũ được mở lại | Kết thúc phiên theo quy ước bài và trả người còn lại về sảnh |

Đợt tải thấp có 20 phòng hoạt động, thời gian chờ trung vị 8 giây, 19/20 lượt nối lại thành công. Đợt tải cao có 80 phòng, trung vị 22 giây, 34/40 lượt nối lại thành công. Nhóm yêu cầu trung vị không quá 20 giây và nối lại ít nhất 90%. Lưu trạng thái từng mã yêu cầu để không đếm hai lần khi kết quả về muộn.

Tự kiểm tra N1 chọn Đông, N2 không vào phòng, N3 và N4 không để lại phiên thừa. Tỷ lệ nối lại giảm từ 95% xuống 85%. Đợt tải cao vi phạm cả hai ngưỡng, cần đo thêm thời gian phân bổ phòng và kết nối trước khi kết luận nguyên nhân.

Bản lưu cục bộ của G01 ở lần sửa 10 trên máy tính. Điện thoại gửi bản sửa 11 dựa trên lần sửa 9, trong khi máy chủ đã nhận lần sửa 10. Dùng lịch sử bản gốc để phát hiện xung đột. Giữ hai bản cho bước đối chiếu và không hợp nhất hai số dư bằng phép cộng. Nộp sơ đồ trạng thái tài khoản và phiên.
