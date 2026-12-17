---
chapters:
  - "Thực hành xuyên suốt"
---

# Chuyến T0700 và xe trung chuyển

## Dữ liệu và quy tắc giả lập

Tuyến A–B–C xuất phát 07:00, xe X16 có 16 ghế, xe thay X12 có 12. N01 đặt thay cho hành khách trong tập K01–K18. Vé A–C 200.000, A–B 120.000, B–C 100.000 đồng. Các ca dưới đặt lại dữ liệu trước mỗi lần.

1. Ghế A03 đã bán A–B cho K01 và B–C cho K03. Thử bán A–C cho K02. Ca tranh ghế khác bắt đầu với ghế trống, K01 được xác nhận giữ A–B trước, K02 cũng thanh toán. Hết hạn giữ sau 3 phút, khoản thu đến sau hạn và ghế đã bán phải hoàn đủ.
2. R09 đón K09. D01 xác nhận trước D02 một giây, D03 dự phòng. Chờ đủ 5 phút kể từ 06:40 đã đến đúng điểm mới ghi khách vắng. Mất định vị 06:41–06:48. Bản tin vị trí 06:39 về sau bản tin 06:48.
3. T0700 đã xác nhận K01–K15 đi toàn tuyến, K16–K18 chờ và chưa trả tiền. K01–K06 trả tiền mặt tại quầy, K07–K15 trả trực tuyến. Mỗi khách đã xác nhận trả đủ giá A–C đúng một lần. Đổi X16 thành X12, K01–K12 lên xe, K13 và K14 được chuyển vé sang xe khác cùng giá và đã đi. K15 hủy vé, yêu cầu hoàn đủ về kênh gốc. Cổng gửi hai thông báo thành công cho cùng mã hoàn HT15. T0700 đến B lúc 08:40 làm lỡ T0830. Tách riêng hỗ trợ nối chuyến, không có phí hoặc bồi thường trong bảng thu này.

Lập bảng số vé, tiền đã thu, đã hoàn và còn giữ theo kênh. Đối chiếu với số khách trên từng xe và danh sách chờ. Ghi riêng trạng thái lúc mới đề nghị hoàn và sau khi cổng xác nhận.

## Kết quả tự đối chiếu

Ca 1 ghế được dùng trên hai chặng rời nhau, không bán A–C. Khi thu cả hai lần trên cùng chặng chỉ một quyền đi, hoàn 120.000 cho người còn lại. Ca 2 chỉ D01 nhận, mốc sớm nhất ghi vắng là 06:45 nếu có bằng chứng chờ, vị trí cũ không ghi đè.

**Ca 3.** Đối soát sau khi xác nhận HT15, đơn vị đồng.

| Kênh | Vé thu tiền | Thu | Hoàn | Thu ròng |
|---|---:|---:|---:|---:|
| Tiền mặt | 6 | 1.200.000 | 0 | 1.200.000 |
| Trực tuyến | 9 | 1.800.000 | 200.000 | 1.600.000 |
| Tổng | 15 | 3.000.000 | 200.000 | 2.800.000 |

Trước khi xác nhận, ghi 200.000 chờ hoàn. Sau xác nhận, HT15 chỉ ghi tiền ra một lần. Có 12 khách trên X12 và 2 khách trên xe thay thế, 1 khách đã hoàn và 3 khách chờ. Không thu lại tiền của K13 và K14. Ghi riêng trách nhiệm hỗ trợ nối chuyến, không tự coi vé nối đã sử dụng.
