---
lessons:
  - "Lần theo một khung hình từ thao tác cuộn đến lúc hiển thị và xác định renderer đang chạy"
  - "Phân tích vệt thời gian UI và raster trên thiết bị dùng Impeller trước khi sửa hiệu ứng chuyển cảnh"
  - "So sánh chi phí gửi danh sách byte và TransferableTypedData qua isolate trên thiết bị di động"
  - "Đo thời gian tạo isolate cho từng yêu cầu và tái sử dụng isolate khi xử lý hàng loạt ảnh"
---

# Đo độ mượt của thư viện ảnh

Chuẩn bị 24 bộ đệm ảnh RGBA kích thước 1.024 × 1.024. Mỗi bộ đệm có 4.194.304 byte. Sinh dữ liệu từ chỉ số ảnh và vị trí byte để có thể tạo lại cùng đầu vào. Xử lý theo lô bốn ảnh, giữ cùng số ảnh đang chờ ở mọi lần đo.

1. Trên một thiết bị thật ở chế độ profile, ghi phiên bản ứng dụng, tần số quét và renderer quan sát được. Tạo một lần cuộn và một lần mở chi tiết với hiệu ứng chuyển cảnh. Lần theo thao tác, khâu dựng giao diện và khâu raster trong cùng vệt thời gian.
2. So sánh gửi danh sách byte với TransferableTypedData. Đo riêng thời gian chuẩn bị, truyền, lấy dữ liệu ở bên nhận và xử lý. Tính tổng kiểm tra cho mỗi ảnh trước và sau khi truyền. Không bỏ chi phí tạo dữ liệu chuyển giao ra khỏi số đo toàn trình.
3. So sánh tạo isolate theo yêu cầu với dùng lại một isolate. Ghi riêng lượt đầu, sau đó đo ít nhất năm lượt cùng thao tác. Báo cáo trung vị, số khung vượt ngân sách và bộ nhớ cao nhất.

Ở 60 Hz, khoảng cách giữa hai lần làm mới liên tiếp xấp xỉ 16,67 ms. Ở 120 Hz là 8,33 ms. Tính lại theo thiết bị thực, phân tích hai vệt UI và raster riêng. Kết quả hợp lệ phải có đủ 24 mã ảnh với tổng kiểm tra khớp. Chỉ kết luận phương án nào nhanh hơn dựa trên vệt đo kèm theo.
