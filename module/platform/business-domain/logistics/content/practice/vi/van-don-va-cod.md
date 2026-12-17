---
chapters:
  - "Bài tập tổng hợp"
---

# Ba kiện từ hai kho và tiền thu hộ

## Dữ liệu và quy tắc giả lập

DH8 xuất K1 trị giá 300.000, K2 trị giá 200.000 từ kho Bắc và K3 trị giá 500.000 từ kho Nam. Một vận đơn VD8 có ba mã kiện. Chuyến lấy đầu thiếu K2, chuyến sau có bản quét bổ sung. Ngày 1 giao K1, khách từ chối K2, hoàn về kho Bắc. Ngày 2 giao K3. Tiền COD thu theo kiện, phí vận chuyển tính riêng.

Máy mất mạng, gửi sự kiện giao K3 mã E9 trước E8 xuất tuyến rồi gửi E9 lại. Phiếu thu PT3 500.000 xuất hiện hai lần trong bảng kê. PT1 thu 300.000. Hai nhánh độc lập thay hành trình chuẩn. Nhánh mất kiện thiếu quét nhận K3 ở hub đích sau khi hub đi đã niêm phong. Nhánh giao nhầm có ảnh đúng địa chỉ nhưng nhãn K2 thay cho K1.

**Đổi địa chỉ sau xuất tuyến.** Thử riêng với K3. Lúc 09:00 K3 đã lên tuyến T1. Đơn vị gửi xác nhận yêu cầu DC3 lúc 09:10, địa chỉ mới thuộc T2. Chặn giao theo địa chỉ cũ ngay khi xác nhận. T1 bàn giao cho T2 qua hai lượt quét cùng mã BG3 lúc 09:30 và 09:32. Chỉ sau khi bên nhận quét mới được tiếp tục giao. Lúc 09:33 hệ thống nhận lại DC3. Đối chiếu quyền giao ở 09:31 và 09:33 cùng số tiền còn phải thu.

## Nhánh thu hồi độc lập

Lúc 14:00 ngày 18/06, chủ hàng yêu cầu thu hồi toàn bộ lô L18. Mỗi kiện chứa một sản phẩm. Lấy trạng thái từ lần quét hợp lệ cuối cùng trước giờ chốt. Hàng trả về còn ở khu nhận hoàn, chưa nhập lại tồn bán được. Không dùng các kiện của DH8 cho nhánh này.

| Lô | Kiện | Quét lúc | Trạng thái | Vị trí và người phụ trách |
|---|---|---|---|---|
| L18 | K41 | 13:42 | Đang lưu kho | Kệ B3, thủ kho Bắc |
| L18 | K42 | 13:46 | Đang giao | Tuyến T7, nhân viên giao GN7 |
| L18 | K43 | 13:51 | Đã trả về | Khu nhận hoàn, tổ hoàn Bắc |
| L19 | K44 | 13:55 | Đang lưu kho | Kệ B3, thủ kho Bắc |

Lập danh sách cần chặn, lệnh gửi từng đầu mối và bằng chứng đóng thu hồi. Lúc 14:05 GN7 xác nhận dừng giao, 15:10 kho quét nhận K42 vào khu cách ly. Thủ kho và tổ hoàn đã xác nhận cách ly các kiện thuộc diện thu hồi tại chỗ lúc 14:08. Lập báo cáo lúc 14:10 và 15:10.

## Kết quả tự đối chiếu

Giao hai kiện, hoàn một, thu thực 800.000 đồng. Bảng kê thô 1.300.000, loại bản PT3 lặp rồi chốt 800.000. Sắp sự kiện theo kiện và thứ tự nguồn, chỉ một kết quả giao K3. Đối chiếu biên bản niêm phong và bên nhận cuối cùng trước khi quy trách nhiệm. Ảnh đúng địa chỉ chưa xác nhận đúng kiện. Với DC3, lúc 09:31 K3 đang bàn giao, cả hai tuyến đều chưa được giao khách. Đến 09:33 chỉ T2 có quyền giao theo địa chỉ mới. Bản lặp không tạo lần bàn giao khác. K3 vẫn cần thu 500.000 đúng một lần.

**Thu hồi L18.** Khóa xuất K41, dừng giao và đưa K42 về kho, chặn tái nhập bán K43 đã trả về. K44 thuộc L19 nên vẫn được xuất dù cùng kệ. Lúc 14:10 đã cách ly 2/3, K42 đang trên đường về. Đến 15:10 đã đủ 3/3. Chỉ đóng sau khi đối chiếu mã lô, ba mã kiện riêng biệt, người xác nhận, thời điểm và vị trí cách ly. Quét lại K42 không làm tăng số kiện.
