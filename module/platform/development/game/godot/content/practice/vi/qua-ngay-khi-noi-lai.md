---
lessons:
  - "Cập nhật bảng xếp hạng theo mã người chơi ổn định khi peer đổi ID sau kết nối lại"
  - "Hiển thị quà hằng ngày và lấy lại kết quả lần nhận trước khi phản hồi từ máy chủ đến muộn"
  - "Khôi phục phiên bằng mã tài khoản khi máy khách Godot kết nối lại với peer ID mới"
  - "Thử nhận quà sát giờ đổi ngày và đối chiếu phản hồi cũ bằng mã quyền theo ngày máy chủ"
---

# Quà hằng ngày qua hai phiên Godot

Máy chủ thử đặt lại ngày lúc 00:00 UTC+7. Một tài khoản nhận tối đa 10 pha lê mỗi ngày. Ngày của quyền do máy chủ xác lập khi xử lý lần đầu. Tra cứu quyền cũ giữ nguyên ngày cũ. Mở ứng dụng ngày mới không tự phát quà. Dùng cùng một tài khoản G01 có 4 pha lê và 80 điểm xếp hạng ban đầu.

```csv
local_time,peer_id,account,action,claim_day,request_id,receipt
2027-04-30 23:59:58,21,G01,grant_lost,2027-04-30,N1,Z1
2027-04-30 23:59:59,21,G01,disconnect,,,
2027-05-01 00:00:01,38,G01,reconnect,,,
2027-05-01 00:00:02,38,G01,lookup,2027-04-30,N2,Z1
2027-05-01 00:00:03,38,G01,grant,2027-05-01,N3,Z2
2027-05-01 00:00:04,21,G01,delayed_ui,2027-04-30,N1,Z1
2027-05-01 00:00:05,38,G01,retry,2027-05-01,N4,Z2
```

Dùng máy chủ và máy khách Godot chạy riêng hoặc mô phỏng nhật ký. Bản ghi delayed_ui là tín hiệu cũ còn trong hàng chờ giao diện. Giữ liên kết giữa tài khoản và peer hiện hành ở máy chủ. Dựng lại bảng điểm khi kết nối lại. Kiểm tra số lần xử lý signal sau khi rời và vào lại scene. Đổi đồng hồ máy khách rồi chạy lại, giữ nguyên thời gian máy chủ.

Tự đối chiếu tại ba mốc. Sau N1 có 14 pha lê dù mất phản hồi. N2 chỉ tra cứu Z1 nên số dư vẫn 14. Sau N3 có 24. Callback cũ không được ghi đè số dư về 14. N4 chỉ trả Z2 nên cuối cùng vẫn có 24, hai bút toán và một dòng bảng điểm G01 với 80 điểm. Nếu bỏ N3 và N4, đăng nhập lại cùng N2 không được sinh Z2.
