---
chapters:
  - "Kiểm thử package Dart"
lessons:
  - "Giữ ghi chú đang chọn khi bố cục đổi giữa danh sách một cột và hai khung"
  - "Kiểm tra màn hình gập để nút lưu không nằm trên vùng bản lề"
  - "Đặt ChangeNotifierProvider đúng phạm vi để hai màn hình dùng chung một bộ lọc"
  - "So sánh Consumer và Selector khi một ghi chú đổi tiêu đề trong danh sách dài"
  - "Kiểm tra vòng đời notifier khi dùng đối tượng có sẵn và khi tạo mới trong Provider"
  - "Dựng màn tìm ghi chú với dữ liệu cố định và kiểm tra lựa chọn sau khi đổi kích thước cửa sổ"
  - "Ghi lại số lần dựng lại từng hàng khi chỉ một ghi chú thay đổi và so sánh trước và sau tối ưu"
---

# Kiểm thử bộ lọc và màn hình tìm ghi chú

Viết hàm lọc trong package Dart thuần. Kiểm chứng hợp đồng của hàm trước khi dùng kết quả trong widget. Giữ hai ghi chú trùng tiêu đề thành hai hàng riêng.

## Dữ liệu đầu vào

Chỉ dùng tài khoản giả lập. Khóa của một ghi chú gồm cả `account` và `id`. Cột `rev` là phiên bản máy chủ. Mỗi ca độc lập bắt đầu từ cùng dữ liệu sau, trừ khi đề bài yêu cầu tiếp tục.

```csv
account,id,title,archived,rev
A,N01,Kế hoạch tuần,false,3
A,N02,Họp nhóm,false,1
A,N03,Họp nhóm,false,2
A,N04,Kế hoạch cũ,true,6
B,N01,Sổ riêng,false,8
```

Khi tìm, bỏ khoảng trắng ở hai đầu từ khóa, so khớp chuỗi con không phân biệt hoa thường, giữ dấu tiếng Việt và sắp theo mã. Chỉ lấy ghi chú chưa lưu trữ của tài khoản hiện tại.

| Tài khoản | Từ khóa | Danh sách mã mong đợi |
|---|---|---|
| A | toàn khoảng trắng | N01, N02, N03 |
| A | `  HỌP  ` | N02, N03 |
| A | `kế` | N01 |
| A | `sổ` | rỗng |
| B | `sổ` | N01 của B |

Gửi truy vấn T1 tìm `kế`, sau đó gửi T2 tìm `họp`. Chủ động hoàn tất T2 trước rồi mới trả T1. Kết quả cuối của A vẫn là N02 và N03. Lặp lại khi đóng màn hình hoặc đổi sang B trước lúc nhận T1. Phản hồi cũ không được thay đổi giao diện mới.

## Từ package đến giao diện

1. Dùng `package:test` chạy từng dòng trong bảng. Thay nguồn mạng bằng hai `Completer` để điều khiển T1 và T2 mà không cần chờ theo số giây cố định. Với nguồn Stream, phát dữ liệu, phát một lỗi có thể thử lại rồi hủy lắng nghe. Xác nhận nguồn nhận tín hiệu hủy và không có cập nhật nào sau đó.
2. Gắn cùng bộ lọc vào màn hình danh sách và chi tiết. Chọn N03, đổi chiều rộng cửa sổ từ 390 sang 1.024 rồi về 390. Khung chi tiết vẫn gắn với N03. Trên cấu hình có bản lề, thử chạm nút lưu ở cả hai tư thế.
3. Khi bộ lọc trống, đổi riêng tiêu đề N02. Ghi số lần dựng lại từng hàng sau thao tác với Consumer và Selector. Đối chiếu kết quả theo mã hàng cùng một cấu hình. Thử cả notifier được tạo trong cây và notifier do đối tượng bên ngoài sở hữu. Ghi rõ bên chịu trách nhiệm hủy mỗi đối tượng.

**Mở rộng cho bài đo Dart.** So sánh hai chuỗi số `9007199254740992` và `9007199254740993` khi giữ nguyên chuỗi và khi chuyển thành số nguyên trên VM và bản JavaScript. Ghi kết quả thực đo. Để đo JIT và AOT, lặp cùng phép lọc trên cùng đầu vào, đo riêng lúc khởi động và các lượt sau khi làm nóng. Xác nhận hai bản cho cùng danh sách mã trước khi so thời gian.

Bàn giao lệnh chạy test, bảng kết quả mong đợi và thực tế, cùng một kiểm thử thất bại nếu mã dùng tiêu đề làm khóa.
