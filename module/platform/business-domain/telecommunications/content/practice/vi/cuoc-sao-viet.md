---
chapters:
  - "Thực hành vòng đời thuê bao"
---

# Sao Việt và hóa đơn tháng 4

## Dữ liệu và quy tắc giả lập

KH001 sở hữu TB001 trả trước, ICC001, TK001. KH002 sở hữu TB002 trả sau, ICC002, TK002. Cùng một số chỉ có một giữ chỗ còn hiệu lực. Tiền bằng đồng, dung lượng 1 GB = 1.000 MB. Bỏ qua thuế. Kỳ [01/04/2026 00:00, 01/05/2026 00:00) UTC+7.

TB001 số dư đầu 0. Nạp 120.000, mua D30 giá 90.000 cho 10 GB trong 30 ngày. CDR001 dùng 2 GB, bị phát lại ba lần. Hai phiên khác giữ tổng 1 GB và hoàn lại 200 MB chưa dùng. Tại kỳ gia hạn nạp 90.000 rồi gửi hai lệnh cùng một kỳ D30, không chuyển dung lượng dư sang kỳ mới.

TB002 đổi P30 giá 180.000 cho 30 GB sang P60 giá 300.000 cho 60 GB lúc 12:00 ngày 16/04. Phân bổ cả phí và quyền lợi theo giây. HD001 ngày 01/05 gồm phí gói và dòng phụ thu 25.000. CDR002 phát sinh ngày 30/04 nhưng về ngày 02/05, phụ thu thêm 8.000. Sau chốt phát hành điều chỉnh dòng 25.000 còn 15.000. Hai kênh lần lượt trả 261.000 và 20.000.

## Chấm dứt TB002 sau kỳ tháng 4

KH002 xác nhận dùng toàn bộ tiền thừa của HD001 để bù cước cuối. P60 tiếp tục từ 00:00 ngày 01/05 đến trước 00:00 ngày 11/05, khi yêu cầu chấm dứt có hiệu lực. Tháng 5 có 31 ngày, phân bổ giá gói theo giây và làm tròn đến đồng trên tổng phí gói. Không có phí hủy. Khóa sử dụng ngay khi ngừng dịch vụ, chờ nhận bản ghi đến trước 00:00 ngày 13/05 rồi mới chốt.

- CDR003 phát sinh 23:50 ngày 10/05, phụ thu 5.000 đồng, nhận ngày 12/05 hai lần cùng mã.
- CDR004 ghi thời điểm sử dụng đúng 00:00 ngày 11/05, phụ thu 6.000 đồng, nhận ngày 12/05. Sự kiện từ lúc ngừng trở đi phải tách để xác minh, chưa tính tiền. Ngày 13/05 xác minh CDR004 ghi sai, hủy phụ thu này.
- Khách thanh toán đủ số còn thiếu ngày 14/05. Chỉ đưa số về trạng thái chờ tái cấp khi đã đối soát xong, hết tranh chấp và công nợ bằng 0.

Lập bảng từ hóa đơn gốc qua các điều chỉnh đến số phải trả cuối cùng. Phân biệt giờ ngừng dịch vụ, giờ khóa dữ liệu và thời điểm được thu hồi số.

## Kết quả tự đối chiếu

TB001 còn 30.000 sau mua và cũng còn 30.000 sau gia hạn đúng một lần. Trước gia hạn còn 7.200 MB. TB002 ở hai gói 15,5 và 14,5 ngày. Phí 93.000 + 145.000 = 238.000, quyền lợi 15,5 + 29 = 44,5 GB. Hóa đơn gốc 263.000, sau hai điều chỉnh còn 261.000. Tiền dư 20.000 cần hoàn hoặc chuyển theo lựa chọn được xác nhận. Giữ hóa đơn gốc cùng lịch sử điều chỉnh.

**Cước cuối.** TB002 dùng 10 ngày trong tháng 5. Phí P60 bằng 300.000 × 10/31, làm tròn thành 96.774 đồng. Cộng CDR003 một lần được 101.774 đồng. CDR004 ngoài kỳ, giữ dấu vết xác minh và không thu 6.000 đồng. Bù 20.000 từ HD001 một lần, khách trả 81.774 đồng. Chỉ sau khi xác nhận tiền ngày 14/05 và đối chiếu dư nợ bằng 0 mới được chuyển số sang chờ tái cấp. Không hoàn lại khoản đã bù.
