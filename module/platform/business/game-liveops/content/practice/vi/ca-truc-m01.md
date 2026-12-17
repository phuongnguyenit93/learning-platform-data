---
lessons:
  - "Kiểm tra chất lượng, độ trễ và tính đầy đủ của dữ liệu"
  - "Đối soát phần thưởng thiếu, sai hoặc được cấp nhiều lần"
  - "Lập kế hoạch đền bù và xác minh người chơi đã nhận"
  - "Thiết kế bảng theo dõi theo mục tiêu và giai đoạn sự kiện"
  - "Đo người đủ điều kiện, nhìn thấy, tham gia và hoàn thành"
  - "Theo dõi phân phối phần thưởng và biến động kinh tế"
  - "Xử lý số liệu trễ, sai lệch và diễn giải chưa chắc chắn"
  - "Áp dụng ngưỡng dừng theo mức độ ảnh hưởng người chơi"
  - "Đánh giá phạm vi ảnh hưởng theo người chơi và hệ thống"
  - "Tạm dừng nhiệm vụ, cửa hàng hoặc toàn bộ sự kiện"
  - "Đối soát giao dịch và phần thưởng trong thời gian sự cố"
  - "Phối hợp thông báo nội bộ, cộng đồng và hỗ trợ"
  - "Tổ chức họp vận hành, bàn giao ca và nhật ký quyết định"
  - "Tổng kết sự kiện theo mục tiêu, chi phí và kết quả thực tế"
---

# Ca cuối mùa M01 của Hành Trình Sao

Đây là bản diễn tập độc lập với ca nghiệm thu P01–P03. Mùa chạy từ 00:00 ngày 01/04/2027 đến trước 00:00 ngày 01/05/2027, UTC+7. Khóa nghiệp vụ là bộ ba mùa, nhiệm vụ và tài khoản. Mỗi tài khoản hoàn thành Q01 được nhận 100 vàng một lần trong mùa. Mã yêu cầu phân biệt các lần nhấn. Mã bút toán phân biệt các lần ghi sổ.

## Dữ liệu lúc 23:45 ngày 30/04

1. Cả 1.000 tài khoản từ S0001 đến S1000 đã đủ điều kiện. Chỉ S0001 đến S0600 gửi yêu cầu đầu, mỗi tài khoản một lượt.
2. S0001 đến S0090 không thấy phản hồi ngay. Mỗi tài khoản gửi lại hai lần. Mọi yêu cầu đều đến trong hạn. Cùng một mã yêu cầu xuất hiện lại trong tệp vận chuyển chỉ được đếm một lần.
3. Sổ gốc có một giao dịch 100 vàng cho mỗi yêu cầu đầu. Bảng dưới là toàn bộ các bút toán phát sinh thêm. Các yêu cầu gửi lại khác chỉ trả kết quả cũ. Không có điều chỉnh hay bồi hoàn nào trước giờ chốt.

```csv
tx_id,request_id,account,posted_at,gold
T0601,R0003-1,S0003,23:32,100
T0602,R0003-2,S0003,23:36,100
T0603,R0012-1,S0012,23:32,100
T0604,R0017-2,S0017,23:36,100
T0605,R0041-1,S0041,23:32,100
T0606,R0041-2,S0041,23:36,100
T0607,R0058-2,S0058,23:36,100
T0608,R0089-1,S0089,23:32,100
```

Có thể dựng ba bảng đầy đủ bằng Python 3. Lưu khối CSV vào `extra.csv` cạnh chương trình rồi chạy trong thư mục thực hành trống. Chương trình ghi tệp mới và giữ nguyên các tệp đã có.

```python
import csv
from pathlib import Path

def save(name, fields, rows):
    with Path(name).open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields.split(","))
        writer.writerows(rows)

with Path("extra.csv").open(encoding="utf-8-sig", newline="") as stream:
    extra = list(csv.DictReader(stream))
save("eligible.csv", "season,quest,account",
     (("M01", "Q01", f"S{i:04}") for i in range(1, 1001)))
requests = []
ledger = []
for i in range(1, 601):
    player = f"S{i:04}"
    for n, clock in enumerate(["23:30", "23:32", "23:36"] if i <= 90 else ["23:30"]):
        requests.append(("M01", "Q01", player, f"R{i:04}-{n}", clock, n))
    ledger.append((f"T{i:04}", f"R{i:04}-0", player, "23:31", 100))
for row in extra:
    ledger.append((row["tx_id"], row["request_id"], row["account"],
                   row["posted_at"], int(row["gold"])))
save("requests.csv", "season,quest,account,request_id,sent_at,retry_no", requests)
save("ledger.csv", "tx_id,request_id,account,posted_at,gold", ledger)
```

## Bàn giao ca trực

- Ghép sổ với yêu cầu theo mã yêu cầu và tài khoản, kiểm tra bản ghi không đối ứng. Trong mỗi quyền, sắp theo giờ ghi sổ rồi mã bút toán. Giữ giao dịch đầu, liệt kê riêng từng giao dịch thừa và số vàng thừa theo tài khoản.
- Ngưỡng cho phép là không có bút toán trùng. Lập quyết định lúc 23:45 nêu phạm vi cần dừng, người duyệt và cách bảo toàn các quyền chưa nhận. Ghi thông báo cho nhóm hỗ trợ, không tự thu hồi vàng hay phát bù từ số gộp.
- Lúc 00:00 đóng mùa theo lịch, ngừng yêu cầu mới và tra cứu riêng yêu cầu cũ. Bàn giao danh sách chờ xử lý kèm mã giao dịch, người phụ trách, giờ kiểm tra tiếp và tiêu chí khép sự cố.

## Kiểm tra kết quả

Có 780 yêu cầu riêng, gồm 600 lần đầu và 180 lần gửi lại từ 90 tài khoản. Có 600 tài khoản thực nhận trên 1.000 tài khoản đủ điều kiện, đạt 60%. Sổ có 608 bút toán, tổng 60.800 vàng. S0003 và S0041 thừa 200 vàng mỗi người. S0012, S0017, S0058 và S0089 thừa 100 vàng mỗi người. Tám lần cấp thừa thuộc sáu tài khoản, tổng 800 vàng.

Thử bỏ bút toán gốc T0600 và thêm một lần cấp thừa cho S0004 qua R0004-1. Tổng vẫn là 60.800 vàng nhưng chỉ 599 tài khoản nhận được, thiếu một quyền đã yêu cầu và thừa chín lần cấp. Tỷ lệ người gửi yêu cầu đầu vẫn là 60%, tỷ lệ thực nhận giảm còn 59,9%.
