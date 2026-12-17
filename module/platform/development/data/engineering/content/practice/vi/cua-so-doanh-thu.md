---
chapters:
  - "Cửa sổ dữ liệu với Flink và Beam"
---

# Chốt doanh thu khi có giao dịch đến muộn

Dùng đồng hồ giả lập trong cùng một ngày UTC. Tất cả dòng dưới đây là đầu vào của một luồng đã hợp nhất. Thứ tự dòng là thứ tự nhận. Với dòng `watermark`, cột cuối là mốc tiến độ toàn luồng do bộ kiểm thử phát.

```csv
kind,received_at,event_id,event_at,amount,watermark
event,10:01:00,E1,10:00:20,30,
event,10:03:00,E2,10:02:00,40,
event,10:05:10,E3,10:05:00,50,
watermark,10:05:20,,,,10:05:10
event,10:05:30,E4,10:04:00,20,
event,10:05:40,E2,10:02:00,40,
watermark,10:07:30,,,,10:07:10
event,10:08:00,E5,10:04:50,10,
watermark,10:12:30,,,,10:12:10
```

## Hợp đồng kiểm thử

- Dùng cửa sổ năm phút theo thời gian sự kiện, gồm đầu và loại cuối. E3 nằm ở cửa sổ bắt đầu lúc 10:05. Khử trùng theo mã sự kiện trước khi tính tổng.
- Phát bản đầu khi watermark vượt cuối cửa sổ. Giữ trạng thái thêm hai phút theo watermark, cập nhật ngay nếu có dữ liệu hợp lệ đến muộn. Sau đó ghi riêng mọi sự kiện mới đến quá hạn. Dùng tổng tích lũy và thay thế kết quả theo khóa cửa sổ.
- Thiết lập điều kiện phát và nơi giữ sự kiện bị loại trong từng bài Flink và Beam. Với công cụ không xuất trực tiếp bản ghi quá hạn, dùng nhật ký đầu vào để đối chiếu. Ghi rõ sự khác biệt giữa cấu hình thực tế và hợp đồng bài tập.

| Lần quan sát | Kết quả mong đợi |
|---|---|
| Watermark 10:05:10 | Cửa sổ đầu phát 70. Cửa sổ sau có E3 nhưng chưa chốt |
| E4 rồi E2 lặp | Cửa sổ đầu thay 70 bằng 90. E2 không cộng thêm |
| Watermark 10:07:10 rồi E5 | Cửa sổ đầu đã hết thời gian giữ. Ghi E5 vào danh sách điều chỉnh |
| Watermark 10:12:10 | Báo cáo luồng có 90 và 50, tổng 140 |
| Chạy bù từ toàn bộ sự kiện duy nhất | Hai cửa sổ lần lượt là 100 và 50, tổng 150 |

Chạy lại với thời gian giữ bằng 0. Khi đó E4 và E5 đều cần điều chỉnh, tổng luồng là 120. So sánh bản cuối theo từng cửa sổ ở Spark, Flink và Beam. Ghi riêng số lần phát trung gian, chi phí giữ trạng thái và cách phát lại đầu ra an toàn.
