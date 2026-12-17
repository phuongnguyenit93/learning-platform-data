---
chapters:
  - "Thực hành CDC với Kafka"
---

# Khôi phục đơn hàng ở ranh giới snapshot và log

Dữ liệu dưới đây đã được rút gọn để kiểm tra quy tắc xử lý. Đây là các bản ghi mô phỏng sau bước chuyển đổi từ nguồn. Khi thực hành Debezium, lưu một thông điệp thật từ môi trường thử và chỉ rõ cách ánh xạ từng trường.

## Trạng thái ban đầu

```csv
order_id,version,amount
O1,2,100
O2,1,60
```

Đọc theo thứ tự dòng. Offset chỉ so sánh được trong cùng phân vùng. Cột `version` là phiên bản nghiệp vụ tăng theo đơn, độc lập với offset. Bản cập nhật mang giá trị thay thế. Dòng có phiên bản thấp hơn mô phỏng một lần phát lại dữ liệu cũ vào topic.

```csv
partition,offset,order_id,version,op,amount
0,10,O1,2,upsert,100
1,20,O2,2,upsert,75
0,11,O1,3,upsert,120
1,21,O3,1,upsert,40
0,12,O1,4,delete,
0,13,O1,,tombstone,
0,14,O1,3,upsert,120
1,22,O2,3,upsert,90
```

1. So sánh phiên bản theo từng khóa. Bỏ qua sự kiện cùng phiên bản và nội dung. Báo nếu dữ liệu khác nhau ở cùng phiên bản. Sau ba dòng đầu có O1 bằng 120 và O2 bằng 75, tổng 195.
2. Lưu vị trí đọc kế tiếp là 12 ở phân vùng 0 và 21 ở phân vùng 1. Ghi tiếp O3 và xóa O1 rồi dừng trước khi cập nhật vị trí. Lúc dừng bảng đang hoạt động còn O2 và O3, tổng 115.
3. Khởi động lại từ hai vị trí vừa lưu. Giữ phiên bản xóa 4 cho O1 ở nơi kiểm soát phiên bản. Tombstone có giá trị thông điệp rỗng, không làm mất mốc này. Lượt cũ của O1 không được khôi phục đơn.
4. Kết thúc với O2 phiên bản 3 bằng 90, O3 phiên bản 1 bằng 40, tổng 130. Offset đọc tiếp lần lượt là 15 và 23. Nếu đây cũng là hai vị trí cuối log, độ trễ còn lại của từng phân vùng bằng 0.

Nộp bảng sau từng dòng gồm trạng thái khóa, quyết định áp dụng hay bỏ qua, lý do và vị trí đọc tiếp. Đối chiếu với lần chạy liên tục và một lần dựng lại từ snapshot ban đầu.
