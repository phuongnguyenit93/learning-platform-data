---
lessons:
  - "Cập nhật tiến độ giao hàng bằng Live Activities trên iOS và thông báo tiến trình trên Android"
  - "Xử lý trạng thái đã kết thúc khi người dùng mở lại thông báo hoặc widget cũ"
---

# Theo dõi một đơn hàng đã kết thúc

Mô phỏng đơn G7 đi qua năm thông báo theo thứ tự nhận bên dưới. Phiên bản tăng theo đơn. Sau khi giao xong, bản cập nhật cũ hoặc lặp không được làm hoạt động xuất hiện lại.

```csv
delivery_id,version,state
G7,1,accepted
G7,3,on_the_way
G7,2,preparing
G7,4,delivered
G7,4,delivered
```

Trên iOS, ghi lại lúc bắt đầu, cập nhật và kết thúc Live Activity. Trên Android, theo dõi cùng chuỗi bằng một mã thông báo tiến trình cho G7. Kết quả sau mỗi dòng lần lượt là đã nhận, đang giao, đang giao, đã giao và đã giao. Chỉ có một lần chuyển sang trạng thái kết thúc.

Mở liên kết của bản 2 sau khi đơn đã giao. Kiểm tra phiên hiện tại, tải trạng thái mới nhất rồi mở biên nhận nếu còn quyền. Thử thêm khi thiết bị mất mạng. Giao diện phải cho biết thời điểm dữ liệu được xác nhận gần nhất, không tự khởi động lại tiến trình giao hàng.
