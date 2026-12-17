---
chapters:
  - "Gửi lại và trùng lệnh"
  - "Tải giao dịch cao"
  - "Thực hành thanh toán"
---

# Đợt chi lương qua hai ngân hàng

## Dữ liệu và quy tắc giả lập

NH-A nhận lệnh từ doanh nghiệp, trung gian TG chuyển tới NH-B. Mỗi ca bắt đầu lại với số dư khả dụng 1.000.000 đồng, không thấu chi, không phí trừ khi có ghi riêng. Khóa nghiệp vụ gồm bên ra lệnh và mã lệnh. Lưu cả mã lần gửi, mã bút toán và tham chiếu của TG. Giữ tiền làm giảm khả dụng, ghi nợ đồng thời giải phóng phần đã giữ.

| Ca | Chuỗi yêu cầu |
|---|---|
| A | Lệnh L1 chuyển 600.000, gửi lại trước và sau khi mất phản hồi, lặp qua ngày. Lần cuối dùng L1 nhưng đổi thành 650.000. |
| B | L2 và L3 đều chuyển 400.000 cho cùng người nhận, là hai ý định khác nhau. |
| C | L4 và L5 cùng chuyển 600.000, không cho phép chờ bổ sung số dư. |
| D | Lô L6, L7, L8 lần lượt 200.000, 300.000, 100.000. L6 thành công, L7 bị từ chối, L8 chưa có xác nhận lúc khóa ngày. TG báo L8 thành công hôm sau. |
| E | Đã chuyển 400.000, phí 5.000 không hoàn. Bên nhận trả lại 150.000 tiền gốc. |

Ca tải độc lập trên nhiều tài khoản đủ tiền. Trong 600 giây, gửi 100 lệnh mới mỗi giây, mỗi lệnh 10.000 đồng. Gửi lại một lần 5% số lệnh. Tất cả lệnh gốc hợp lệ. Mục tiêu giả định ít nhất 95% lượt tiếp nhận trong 2 giây, 99% lệnh gốc hoàn tất trong 30 giây, không còn kết quả chưa rõ sau 15 phút tính từ cuối đợt. Báo cáo ghi 60.480 lượt nhận đúng hạn, 59.280 lệnh hoàn tất trong 30 giây và 12 lệnh còn chờ sau 15 phút.

## Kết quả tự đối chiếu

A ghi nợ một lần, còn 400.000. Chặn xung đột 650.000. B ghi nợ hai lần, còn 200.000. C chỉ một lệnh thành công, còn 400.000. D lúc khóa ngày số dư sổ 800.000, giữ 100.000, khả dụng 700.000. Sau xác nhận còn 700.000 trên sổ và không giữ. E còn 745.000.

Nếu đã hoàn tác L8 trước khi nhận thành công muộn, chuyển tra soát, nối bút toán điều chỉnh với lệnh gốc và đối chiếu nghĩa vụ trước khi ghi thêm. Không chuyển lại cho người nhận.

Ca tải có 60.000 lệnh, 63.000 lượt gửi. Tiếp nhận đạt 96%, hoàn tất đúng hạn đạt 98,8% nên chưa đạt. Còn 12 lệnh phải đối soát. Khi giải quyết hết theo giả định, tổng gốc ghi nợ duy nhất phải là 600 triệu đồng. Báo cáo số dư, số bút toán và mã chưa khớp bên cạnh thời gian phản hồi.
