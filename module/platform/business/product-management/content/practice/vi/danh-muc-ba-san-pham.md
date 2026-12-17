---
lessons:
  - "Mô phỏng danh mục ba sản phẩm để điều chỉnh ngân sách khi tỷ lệ giữ chân, biên lợi nhuận hoặc tác động chéo thay đổi"
---

# Chọn danh mục khi ba dự án dùng chung một đội dữ liệu

Một studio có thể đầu tư vào ba cải tiến trong quý tới. Mỗi sản phẩm có đúng một dự án, chỉ nhận trọn gói. Tất cả số tiền là triệu đồng trong cùng một quý. Quy ước lợi ích gộp kỳ vọng bằng số khách đủ điều kiện × tỷ lệ giữ chân × doanh thu mỗi khách còn lại × biên đóng góp. Giá trị ròng bằng lợi ích gộp kỳ vọng trừ ngân sách triển khai. Các giá trị đã bao gồm xác suất giữ chân, không nhân thêm lần nữa.

```csv
project,product,customers,retention,revenue_each,margin,budget,data_days,ready_day
A,Starlight,1000,0.60,0.50,0.60,90,4,1
B,Orbit,800,0.50,0.50,0.80,80,3,1
C,Atlas,500,0.80,0.50,0.70,70,2,1
```

Nếu làm cả A và B, trừ 30 triệu lợi ích do hai sản phẩm thay thế doanh thu của nhau. Làm B cùng C thì cộng 10 triệu nhờ dùng chung kênh phân phối. A cùng C không có điều chỉnh. Đội dữ liệu làm một dự án mỗi ngày, các dự án không chia nhỏ. Thời gian tích hợp ngoài đội dữ liệu đã tính trong mốc sẵn sàng. Lúc đầu có 240 triệu, 9 ngày công và hạn cuối ngày 9. Phương án cũ làm A, B, C theo thứ tự đó.

## Thay đổi cần xử lý

Trước ngày 1, ngân sách giảm còn 160 triệu, đội dữ liệu chỉ rảnh từ ngày 1 đến hết ngày 6. Dữ liệu đầu vào của C lùi sang đầu ngày 5. Không tính chi phí đã chìm. Cần hoàn tất đủ các ngày công trước hạn. Không dự án nào bắt buộc. Quyền phê duyệt danh mục thuộc hội đồng đầu tư.

1. Product Manager liệt kê giá trị ròng của từng dự án và các tổ hợp. Ghi riêng điều chỉnh doanh thu chéo. Thử độc lập ba thay đổi so với kịch bản sau cắt giảm, gồm A giữ chân 50%, biên của B còn 60%, hoặc lợi ích cộng thêm của B và C giảm về 0.
2. Project Manager lập lịch theo ngày cho hai phương án khả thi tốt nhất. Đánh dấu ngày rảnh, phụ thuộc và nguồn lực dùng chung. Nêu cách xử lý nếu C chỉ sẵn sàng đầu ngày 6. Ghi ngày kiểm tra lại và ai phải phê duyệt việc hoãn.
3. Lập biên bản chung nêu quyết định, giá trị dự kiến, phần hoãn, người xác nhận giả định và chỉ số cần đo trong quý. Giữ cùng phương pháp tính để đối chiếu lợi ích thực tế.

## Kết quả kiểm tra

A, B, C tạo giá trị ròng lần lượt 90, 80 và 70. Làm cả ba được 220 sau hai điều chỉnh. A+B được 140 nhưng cần 170 triệu và 7 ngày. A+C được 160 với 160 triệu và 6 ngày. B+C cũng được 160 với 150 triệu và 5 ngày. Dùng ít ngân sách hơn làm tiêu chí phụ khi bằng giá trị, chọn B+C. B chạy ngày 1–3, ngày 4 chờ, C chạy ngày 5–6. A+C cần A chạy ngày 1–4.

Giảm giữ chân của A đưa giá trị A xuống 60. Giảm biên của B còn 60% đưa B xuống 40. Bỏ cộng hưởng B+C đưa tổ hợp đó xuống 150. Ba phép thử độc lập lần lượt ưu tiên B+C, A+C và A+C. Nếu C lùi sang ngày 6 thì không đủ hai ngày liên tục. Với các giả định tài chính cơ sở sau cắt giảm, chọn riêng A được 90. Những ngày công trống không tự động tạo thêm lợi ích.
