---
lessons:
  - "Ghi nhận lượt mở thông báo theo sự đồng ý và chống đếm đôi khi ứng dụng khởi động lại"
  - "Đối chiếu sự kiện mua trên giao diện với quyền thuê bao đã được xác nhận trước khi tính chuyển đổi"
---

# Từ lượt mở thông báo đến quyền thuê bao

Dùng sự kiện giả lập. Mỗi lượt mở duy nhất được xác định bằng tài khoản và mã lượt mở. Một chuyển đổi yêu cầu quyền đã xác nhận và có mã liên kết với lượt mở đủ điều kiện trong cùng phiên thử. Không gửi sự kiện phân tích khi chưa có sự đồng ý.

```csv
account,open_id,consent,event,purchase_id
A,O1,yes,open,
A,O1,yes,open,
A,O1,yes,purchase_tap,P1
A,O1,yes,entitlement_confirmed,P1
A,O1,yes,entitlement_confirmed,P1
B,O2,no,open,
B,O2,no,entitlement_confirmed,P2
C,O3,yes,open,
C,O3,yes,purchase_tap,P3
```

Đọc dòng thứ hai như một lần khởi động lại sau O1. Hai dòng của B chỉ có trong bộ thử đầu vào để kiểm tra việc lọc trước khi gửi. Quyền sử dụng của B vẫn được xử lý trong luồng nghiệp vụ.

Kỳ vọng có hai lượt mở được phép tính, một chuyển đổi duy nhất và tỷ lệ 1/2. C chưa có quyền được xác nhận. Khi phát lại cả lô, thống kê giữ nguyên. Nộp nhật ký các mã đã xử lý và một kiểm thử xác minh không có sự kiện phân tích của B rời thiết bị.
