---
lessons:
  - "Thiết kế luồng đồng bộ bước chân từ thiết bị đeo với Health Connect và HealthKit bằng dữ liệu thử"
  - "Đối chiếu khoảng thời gian và nguồn mẫu khi điện thoại và đồng hồ cùng ghi nhận hoạt động"
---

# Đối chiếu mẫu bước chân giữa điện thoại và đồng hồ

Dùng dữ liệu tổng hợp trong cùng ngày, cùng múi giờ. Khoảng thời gian gồm đầu và loại cuối. Quy ước của bài là ưu tiên đồng hồ nếu hai nguồn cùng phủ trọn một khoảng. Khi chỉ có một nguồn, lấy nguồn đó.

```csv
source,sample_id,start,end,steps
phone,P1,07:00,07:10,900
watch,W1,07:00,07:10,960
watch,W1,07:00,07:10,960
phone,P2,07:10,07:20,700
watch,W2,07:20,07:30,820
```

Khử lần gửi trùng theo nguồn và mã mẫu. Tổng thô của bốn mẫu duy nhất là 3.380. Sau khi áp dụng quy tắc ưu tiên, ba khoảng lần lượt có 960, 700 và 820 bước, tổng 2.480. Nạp lại dữ liệu phải cho cùng kết quả.

So sánh cách lấy nguồn, khoảng thời gian và quyền đọc từ Health Connect và HealthKit. Dùng cùng mẫu khi kiểm tra quy tắc trong ứng dụng. Thử thêm hai khoảng chồng lấn một phần và đánh dấu cần quy tắc xử lý riêng. Tránh tự chia đều số bước nếu chưa biết thời điểm từng bước. Khi mất quyền đọc, phân biệt thiếu dữ liệu với giá trị 0.
