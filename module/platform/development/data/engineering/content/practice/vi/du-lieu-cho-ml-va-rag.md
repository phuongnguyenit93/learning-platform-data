---
chapters:
  - "Dữ liệu cho ML và RAG"
---

# Dựng lại dữ liệu có thể dùng tại thời điểm dự báo

Dùng đồng hồ UTC trong cùng một ngày. Dòng đặc trưng chỉ hợp lệ khi cả thời điểm phát sinh và thời điểm sẵn sàng đều không sau thời điểm dự báo. Trong số các dòng hợp lệ của cùng khách hàng, chọn thời điểm phát sinh mới nhất.

```csv
customer,event_at,available_at,value
C1,08:00,08:05,10
C1,08:50,09:20,25
C1,09:10,09:15,30
C2,08:30,09:10,60
```

| Khách hàng | Mốc dự báo | Kết quả |
|---|---|---|
| C1 | 08:04 | Chưa có dữ liệu |
| C1 | 09:00 | 10 |
| C1 | 09:15 | 30 |
| C1 | 09:25 | 30 |
| C2 | 09:00 | Chưa có dữ liệu |
| C2 | 09:10 | 60 |

Viết truy vấn SQL trên mẫu và dựng tập đầu vào có kiểm soát thời điểm sẵn sàng cho bài Feast. Kiểm tra riêng ca C1 lúc 09:00 nếu chỉ lọc thời điểm phát sinh. Đối chiếu với lịch sử giá trị đã phục vụ trực tuyến tại từng mốc. Lưu mã phiên bản dữ liệu, thời điểm chốt và các khóa lệch. Không tự đổi giá trị thiếu thành 0.

## Thu hồi quyền trong chỉ mục tìm kiếm

Tài liệu D7 phiên bản 1 có hai đoạn, ban đầu cả A và B đều đọc được. Truy vấn kiểm thử là “Quy định đổi lịch của D7 là gì?”. Để kết quả dễ đối chiếu, chỉ đưa D7 vào bộ dữ liệu.

| Giờ | Sự kiện | Điều cần kiểm tra |
|---|---|---|
| 10:00 | D7 phiên bản 1 đã được lập chỉ mục | A và B tra được nguồn D7, phiên bản 1 |
| 10:05 | Nguồn thu hồi quyền của B | B không nhận được đoạn, trích dẫn hay dữ liệu đã lưu đệm ngay cả khi chỉ mục còn cũ |
| 10:08 | Chỉ mục cập nhật quyền | Độ trễ đồng bộ quyền là 3 phút. A vẫn truy xuất được |
| 10:12 | Phiên bản 2 đã thay hoàn toàn phiên bản 1 | A chỉ nhận đoạn thuộc phiên bản 2, B vẫn bị chặn |
| 10:15 | Nguồn xóa D7 | Không phục vụ D7 cho cả hai tài khoản |
| 10:19 | Xóa xong các đoạn khỏi chỉ mục | Độ trễ xóa là 4 phút. Phát lại bản cập nhật cũ không được làm D7 xuất hiện |

Nộp nhật ký truy vấn theo tài khoản và mốc, gồm mã nguồn, phiên bản, quyền tại thời điểm đọc và số đoạn hợp lệ. Tách thời gian ngăn truy cập khỏi thời gian dọn dữ liệu trong chỉ mục.
