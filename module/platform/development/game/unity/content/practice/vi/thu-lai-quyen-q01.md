---
lessons:
  - "Bàn giao bản Unity Hành Trình Sao kèm bằng chứng Q01 chỉ cộng 100 vàng một lần khi yêu cầu được gửi lại"
---

# Thử lại quyền nhận thưởng khi đổi kết nối

Bài thử Hành Trình Sao sử dụng máy chủ mô phỏng và hai máy khách. P01 có 50 vàng, đã hoàn thành Q01 trong M01. Quyền nhận được nhận diện bằng mùa, nhiệm vụ và tài khoản. Một quyền chỉ tạo một bút toán 100 vàng. Mỗi lần gửi có mã riêng. Mã kết nối có thể thay đổi giữa hai lần đăng nhập.

```csv
step,account,device,connection,request,server_action,response
1,P01,desktop,C1,R1,commit_X05,lost
2,P01,desktop,C1,,disconnect,none
3,P01,mobile,C2,R2,replay_X05,ok
4,P01,desktop,C1,R1,late_response,ok
5,P01,mobile,C2,R3,replay_X05,ok
```

Chạy theo thứ tự dòng. Bước 4 mô phỏng callback cũ đã nằm trong hàng chờ của thiết bị, không phải giao dịch mới. Tách sự kiện giao diện khỏi nghiệp vụ. Không dùng mã kết nối, mã lần gửi hay việc nút đã đổi màu làm chứng cứ cấp thưởng.

1. Lưu dấu vết gồm mã quyền, mã lần gửi, mã bút toán và số dư máy chủ sau từng bước. Chụp trạng thái đang chờ trước khi nối lại. Kiểm tra cả trường hợp đóng và mở lại ứng dụng.
2. Làm lại trên bản sao dữ liệu, cho R1 và R2 tới gần như đồng thời. Mã lần gửi thắng có thể khác. Điều kiện đạt là chỉ một lần ghi sổ. Thử thêm tài khoản P02 chưa hoàn thành Q01 và kiểm tra không nhận nhầm quyền của P01.
3. Đối chiếu số dư bằng phản hồi đã xác minh từ máy chủ. P01 có 150 vàng sau bước 1 và vẫn 150 ở cuối. Chỉ X05 là bút toán phát sinh. C2 không nhận thêm 100 vàng do callback đến muộn ở C1. Khi chưa có bằng chứng từ máy chủ, giữ trạng thái chờ và cho phép tra cứu lại.

## Phần bàn giao

Trong Unity, thử hai phiên chạy riêng. Đăng ký và hủy đăng ký xử lý kết quả theo vòng đời màn hình. Sau khi chuyển scene và đăng nhập lại, kiểm tra đối tượng mạng đại diện người chơi cùng số lần HUD cập nhật số dư. Bàn giao nhật ký của bản dựng và máy chủ.
