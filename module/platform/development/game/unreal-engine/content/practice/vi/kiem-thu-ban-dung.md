---
lessons:
  - "Chọn cấu hình Android và iOS theo thiết bị thử rồi kiểm tra SDK cùng thiết lập ký của bản đóng gói"
  - "Đối chiếu định dạng nén texture và Device Profile thực sự áp dụng trên hai máy Android"
  - "Kiểm tra vùng an toàn của UMG, cần điều khiển ảo và thao tác chạm sau khi đổi hướng màn hình"
  - "Đo nhiệt độ, bộ nhớ và thời gian khung hình khi chơi liên tục trên thiết bị di động"
  - "Cài bản cập nhật trên máy có dữ liệu cũ rồi thử tạm ngưng và tiếp tục giữa lúc chuyển màn"
---

# Kiểm tra bản phát hành trên thiết bị

Bản 41 có hồ sơ thử với 3 màn đã mở và 20 pha lê. Bản 42 bổ sung tùy chọn giảm chuyển động. Chạy hai tuyến kiểm thử riêng gồm cài mới và nâng cấp từ bản 41. Dùng cùng cảnh, đường đi và mức sáng màn hình. Ghi mã thiết bị, hệ điều hành, phiên bản engine, biến thể bản dựng và lỗi phát sinh. Các số liệu sau là mẫu giả lập để tập ra quyết định trước khi thay bằng số đo của mình.

| Máy | Thời gian khung hình P95 phút đầu và phút 20 | Bộ nhớ đỉnh | Kết quả nâng cấp |
|---|---|---:|---|
| Android A | 26 và 31 ms | 640 MB | Còn 3 màn và 20 pha lê |
| Android B | 30 và 46 ms | 920 MB | Còn 3 màn và 20 pha lê |
| iOS C | 21 và 27 ms | 700 MB | Còn 3 màn nhưng chỉ 10 pha lê |

Giới hạn của bài là P95 không quá 33,3 ms, bộ nhớ đỉnh không quá 800 MB và không mất tiến trình. Kiểm tra các nút sát mép sau khi đổi hướng và sau khi đưa ứng dụng về nền giữa lúc tải cảnh. Ghi trạng thái nhiệt do thiết bị báo nếu có. Không quy nguyên nhân cho nhiệt độ chỉ vì thời gian khung hình tăng.

Tự kiểm tra A đạt ba chỉ số trong bảng. B vượt cả ngân sách thời gian và bộ nhớ. C mất dữ liệu dù hiệu năng đạt. Tạm dừng mở rộng cho tới khi kiểm tra lại B và chạy lại đường nâng cấp trên C bằng bản sao hồ sơ gốc.

## Bằng chứng Unreal

Ghi cấu hình SDK và ký dùng cho bản thử, định dạng nén texture và Device Profile lấy từ nhật ký trên hai máy Android. Dùng cùng tuyến đo trên A và B, thay từng thiết lập rồi chạy lại. Chụp bố cục UMG và vùng nhận chạm trước và sau khi xoay màn hình. Trên C, so sánh nội dung bản lưu trước khi nạp, sau khi chuyển đổi và sau khi khởi động lại để khoanh vùng mất pha lê.
