---
chapters:
  - "Dữ liệu chủ và tham chiếu"
---

# Tách hai hồ sơ bị ghép nhầm

Một lần nạp cũ đã ghép ba hồ sơ vào C1 theo số liên lạc chung của gia đình. Dữ liệu giả bên dưới có hai mã xác minh khác nhau. Dùng mã nguồn kèm mã hồ sơ để giữ đường truy ngược.

```csv
source,local_id,verified_id,contact,display_name,updated_on
CRM,A1,V1,P7,An,2026-01-03
SHOP,B8,V1,P7,An Nguyen,2026-01-10
CRM,A2,V2,P7,Binh,2026-01-04
SHOP,B9,,P7,Binh Tran,2026-01-11
```

```csv
order_id,source,local_id,day,region_code,amount
O1,CRM,A1,2026-01-09,N,80
O2,SHOP,B8,2026-01-10,N,20
O3,CRM,A2,2026-01-11,N,50
O4,SHOP,B9,2026-01-11,N,10
```

1. Trước khi sửa, A1, B8 và A2 đều đang thuộc C1. B9 chưa gán. Đối soát C1 có 150 và nhóm chờ có 10.
2. Chỉ tự động ghép theo mã xác minh đã có. Giữ V1 ở C1, chuyển V2 sang C2 và để B9 chờ đến khi có thêm bằng chứng. Ưu tiên tên từ CRM, nếu có nhiều dòng cùng độ tin cậy thì lấy dòng mới nhất. C1 mang tên An và C2 mang tên Binh.
3. Đổi mã vùng nguồn N thành R1 trước ngày 10/01/2026 và thành R2 từ đầu ngày 10/01/2026. Giữ mã gốc trên từng đơn. Kiểm tra biên bằng O1 và O2.
4. Tính lại các bảng phụ thuộc. Đối soát C1 bằng 100, C2 bằng 50, chờ xác minh bằng 10. R1 và R2 mỗi vùng 80. Tổng luôn là 160, bốn mã đơn vẫn duy nhất.

Nộp bảng ánh xạ trước và sau, lý do tách, hàng chờ xác minh và truy vấn tìm những đơn có chủ sở hữu thay đổi. Thử chạy lại cùng quyết định tách để xác nhận không sinh thêm khách hàng.
