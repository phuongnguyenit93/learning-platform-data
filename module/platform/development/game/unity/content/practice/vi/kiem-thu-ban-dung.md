---
lessons:
  - "Đối chiếu Android Manifest sau khi ghép thư viện và đọc lỗi Gradle theo biến thể bản dựng"
  - "Tạo bản Android thử nghiệm và kiểm tra nâng cấp trên thiết bị đang có dữ liệu lưu"
  - "Xuất dự án iOS sang Xcode rồi kiểm tra định danh ứng dụng, cấu hình ký và khởi động trên thiết bị"
  - "Phục vụ bản Web đã nén rồi kiểm tra tiêu đề phản hồi, tải lần đầu và dữ liệu còn trong bộ nhớ đệm"
  - "So sánh điều khiển và âm thanh trước và sau thao tác đầu tiên trên hai trình duyệt"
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

## Bằng chứng Unity

- Android cần bản Manifest sau khi ghép, biến thể Gradle và nhật ký cài nâng cấp. iOS cần đối chiếu định danh, cấu hình ký của dự án Xcode và log khởi động trên máy thử. Không đưa khóa ký vào hồ sơ.
- Thử hai trình duyệt với bộ nhớ đệm trống rồi tải lại. Bản máy chủ thử phục vụ tệp nén Brotli nhưng thiếu thông tin mã hóa nội dung, không bật phương án giải nén dự phòng. Đối chiếu phần trả về với định dạng thật. Kiểm tra bản sửa gửi Content-Encoding phù hợp, đúng kiểu nội dung và không lấy lại tệp cũ sau khi đổi phiên bản.
- Ghi trạng thái âm thanh, bàn phím và tay cầm trước và sau thao tác đầu tiên. Nêu rõ bước nào chỉ có thể xác minh khi chạy trên thiết bị.
