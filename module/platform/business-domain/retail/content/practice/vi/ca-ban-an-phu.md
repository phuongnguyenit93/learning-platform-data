---
chapters:
  - "Thực hành chuỗi An Phú"
---

# Đối soát hai cửa hàng An Phú

## Dữ liệu và quy tắc giả lập

Đơn vị đồng. Đầu ca A có 20 S01 và 5 S02, B có 10 S01 và 3 S02. Giá lần lượt 50.000 và 120.000. Từ hai S01 trong một hóa đơn, giảm 10% toàn bộ S01. Một điểm mỗi 10.000 sau giảm, làm tròn xuống trên tổng hóa đơn. Trả một phần thì tính lại điểm cho lượng giữ, giữ nguyên đơn giá đã giảm.

Ca A1 của Lan mở két 1.000.000. Các giao dịch dưới đây độc lập về mã, được tính đúng một lần.
- A10 bán ba S01 tiền mặt. A11 quét lặp S02 rồi sửa thành một, trả 20.000 tiền mặt và 100.000 thẻ. A12 bán một S02, thẻ đã trừ 120.000, quầy mất phản hồi nhưng sau đó xác nhận thành công.
- Mất mạng 30 phút. A13 bán một S01 tiền mặt, A14 bán một S02 tiền mặt, A15 bán hai S01 tiền mặt. Mỗi mã được gửi hai lần khi nối lại.
- B hoàn tiền mặt một S01 từ A10, nhập lại vào B, thu hồi điểm theo hóa đơn gốc. A chuyển một S02 sang B. Đơn trực tuyến giữ chiếc cuối trước khi quầy A yêu cầu bán, chưa xuất kho.
- A nộp két 500.000. Minh đếm bàn giao 895.000.

## Nhánh kiểm kê S01 độc lập

Tại A, sổ kho lúc 16:00 có 30 S01. Giao 4 chiếc cho khách theo BH21 lúc 16:10, nhận thêm 8 chiếc theo BS22 lúc 16:20. Cả hai chứng từ chưa vào sổ. Ngừng di chuyển hàng lúc 16:30, đếm được 33 chiếc. Đến 16:40 hai chứng từ mới được ghi nhận, sau đó BH21 được gửi lại. Không có biến động nào khác. Chốt kiểm kê theo giờ hàng thực sự vào hoặc ra kho. Tính chênh lệch trước và sau khi đưa hai chứng từ về đúng kỳ, đề xuất xử lý phần còn lệch.

## Kết quả tự đối chiếu

A10 thu 135.000 và cộng 13 điểm. Giữ hai S01 trị giá 90.000, còn 9 điểm nên thu hồi 4. B hoàn 45.000, không giảm két A. A thu tiền mặt 415.000 và thẻ 220.000. Két kỳ vọng 915.000, thiếu 20.000. Tồn A là 14 S01 và 1 S02 đã giữ, còn bán được 0 S02. Tồn B là 11 S01 và 4 S02. Đối chiếu mã ngoại tuyến, tiền, điểm và hiện vật trước khi khóa ca.

**Kiểm kê.** So trực tiếp với sổ cũ sẽ thấy thừa 3. Tồn đúng tại 16:30 là 30 − 4 + 8 = 34. Thực đếm 33 nên thiếu 1. Đối chiếu BH21 và BS22 theo mã trước khi ghi bổ sung, bỏ qua bản lặp. Đếm lại và lập biên bản chênh 1 chiếc, chỉ điều chỉnh sau phê duyệt.
