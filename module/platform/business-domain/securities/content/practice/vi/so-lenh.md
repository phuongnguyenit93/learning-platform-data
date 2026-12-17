---
chapters:
  - "Thực hành nghiệm thu"
---

# Lệnh mua khớp từng phần và hủy xen kẽ

## Dữ liệu và quy tắc giả lập

Thị trường giả lập, giá bằng đồng, số lượng theo đơn vị. Không thuế, phí hoặc ký quỹ cho ca chính. Đầu phiên có 12 triệu tiền khả dụng và 100 cổ phiếu X đã về. M1 mua 100 X giá giới hạn 100.000, giữ theo giá giới hạn. F1 khớp 40 giá 99.000. Gửi yêu cầu hủy. F2 khớp thêm 30 giá 100.000 trước khi nhận xác nhận hủy 30. F2 đến lại cùng mã sau mất kết nối. Tiền chênh giá giải phóng ngay.

Các nhánh dùng lại dữ liệu đầu phiên. Hai lệnh mua cùng cần 10 triệu, không cho vay. Bán 80 X và chuyển lưu ký 50 X đồng thời, không cho bán thiếu. Nếu thay vì xác nhận hủy, sàn xác nhận khớp hết 60 còn lại đúng giá trần lệnh, yêu cầu hủy không còn lượng để hủy.

## Các ca nghiệm thu độc lập

Mỗi ca bắt đầu lại với 100 X đã về và 12 triệu đồng. Không gộp số dư với M1 trừ khi đề yêu cầu dùng lại kết quả khớp. Ghi nhận thời điểm, mã lệnh, nghĩa vụ, phần đang giữ và phần còn khả dụng sau từng sự kiện. Mọi quy tắc phí và quyền dưới đây là giả định của bài.

1. **Sửa lệnh bán.** B1 bán 80 X giá 101.000, khớp 30 đúng giá lúc 09:10. Lúc 09:11 khách sửa giá thành 102.000 và giảm **tổng lượng của lệnh** xuống 60. Sàn xác nhận lúc 09:12, không có khớp xen kẽ. Chỉ giải phóng lượng giảm khi sàn xác nhận. Phần khớp chờ giao chưa thể dùng lại. Thử gửi lại xác nhận và thử giảm tổng xuống 25.
2. **Làm tròn phí.** M2 mua 2 X giá 100.400, khớp hai lần, mỗi lần 1 X đúng giá. Phí 0,1% giá trị giao dịch. Phong tỏa phí trên tổng giá trị đặt, tính phí cuối trên từng lần khớp rồi cộng lại. Làm tròn đến đồng gần nhất, từ nửa đồng làm tròn lên. Tính chênh tiền phải giải tỏa.
3. **Thiếu tài sản thanh toán.** Dùng lại nghĩa vụ của M1. Đến hạn sàn xác nhận đã giao đủ 70 X nhưng sổ lưu ký nội bộ mới xác nhận 65 X. Tạm ghi 5 X chờ tra soát, chỉ chứng khoán đã xác nhận mới được bán. Sau đối chiếu, chứng từ BS01 ghi bổ sung phần thiếu rồi được gửi lặp. Không có giao dịch tiền mới.
4. **Chốt quyền.** Chuyển đi 20 X ngày 09/06. Chốt theo số dư đã ghi sổ lúc 16:00 ngày 10/06. Cổ tức 500 đồng mỗi X, mỗi 10 X được quyền mua 1 X, bỏ phần lẻ. So sánh hai lần chạy khi chuyển được ghi sổ lúc 15:59 hoặc 16:01 ngày 10/06. Chưa thực hiện quyền mua.
5. **Mất kết nối.** Phát lại M1 theo thứ tự nhận F2, F2, xác nhận hủy 30 rồi F1. Nguồn đánh số F1 là 1, F2 là 2 và xác nhận hủy là 3. Không kết luận lệnh đã khép khi chuỗi còn thiếu.

## Kết quả tự đối chiếu

M1 khớp 70, hủy 30, không còn mở. Nghĩa vụ thanh toán 6.960.000, khả dụng 5.040.000. Không tăng số đã về trước xác nhận thanh toán. Truy vết F2 một lần. Không duyệt cả hai lệnh mua hoặc cả bán và chuyển vượt số lượng sẵn có. Nhánh khớp hết có nghĩa vụ 9.960.000.

| Ca | Kết quả nghiệm thu |
|---|---|
| Sửa B1 | Khi chờ sửa có 30 chờ giao, 50 mở, 20 khả dụng. Khi xác nhận có 30 chờ giao, 30 mở giá 102.000 và 40 khả dụng. Giải phóng 20 đúng một lần. Phần đã khớp giữ giá 101.000. Từ chối tổng lượng 25 vì thấp hơn 30 đã khớp. |
| Phí M2 | Gốc 200.800. Phí giữ 200,8 làm tròn thành 201. Mỗi lần khớp tính 100,4 làm tròn thành 100. Phong tỏa 201.001, thực thu 201.000, giải tỏa 1 đồng. |
| Thiếu 5 X | Trước BS01 có 165 X đã về và 5 chờ xác nhận. Sau BS01 có 170 X đã về, không còn chờ. Bản lặp không tăng vị thế và không trừ tiền lần hai. |
| Chốt quyền | Ghi sổ lúc 15:59 còn 80 X, nhận 40.000 đồng và quyền mua 8 X. Lúc 16:01 thì tại mốc chốt vẫn có 100 X, nhận 50.000 đồng và quyền mua 10 X. Sau chuyển cả hai đều còn 80 X. |
| Lệch thứ tự | Giữ dấu vết F2 trùng và khoảng trống số 1. Khi có F1, khôi phục thứ tự nguồn, kết quả đúng bằng M1. Không hủy 60 hay ghi khớp F2 hai lần. |
