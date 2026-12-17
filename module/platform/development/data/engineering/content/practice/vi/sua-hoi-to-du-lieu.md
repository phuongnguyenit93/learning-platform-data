---
lessons:
  - "Dựng hub, link và satellite cho khách hàng và đơn hàng rồi so sánh với mô hình hình sao"
  - "Tách thời điểm có hiệu lực và thời điểm nạp khi sửa hồi tố một thuộc tính SCD loại 2"
---

# Sửa hồi tố địa chỉ khách hàng

Khách C7 ban đầu thuộc vùng Bắc từ 01/01/2026. Ngày 20/01/2026, nguồn báo khách đã chuyển sang vùng Nam từ 10/01/2026. Ba đơn dưới đây đều đã nạp trước khi nhận thông báo sửa.

```csv
order_id,customer,day,amount
O1,C7,2026-01-09,80
O2,C7,2026-01-10,20
O3,C7,2026-01-11,50
```

Dựng hub cho khách và đơn, link biểu diễn quan hệ đặt hàng, satellite lưu lịch sử vùng với ngày có hiệu lực và ngày nạp. Sau đó dựng một chiều khách hàng SCD loại 2 và bảng sự kiện đơn hàng. Quy ước khoảng hiệu lực gồm đầu và loại cuối.

- Theo thông tin đã biết vào ngày 19/01, cả ba đơn thuộc Bắc, tổng 150.
- Khi tính lại ngày 21/01 theo ngày có hiệu lực, Bắc còn 80 và Nam có 70. Đơn O2 thuộc Nam ngay tại ngày đổi vùng.
- Giữ được bằng chứng báo cáo trước khi sửa. Nạp lại cùng thông báo không sinh thêm khoảng lịch sử hoặc làm nhân đôi đơn.

Nộp sơ đồ khóa, lịch sử hai mốc thời gian, phép nối đơn với vùng và bảng so sánh việc truy ngược thay đổi từ hai mô hình.
