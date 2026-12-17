---
lessons:
- Thực hành đối soát API giao hàng khi sự kiện đến sai thứ tự
- Nghiệm thu sau khi gửi lại sự kiện giao hàng bị trùng hoặc thất lạc
---

# Đối soát sự kiện giao hàng

*Tình huống giả lập. Dùng đề bài và dữ liệu trước khi xem phần tự đối chiếu.*

Đơn vị vận chuyển là nguồn chuẩn về trạng thái kiện hàng. Mỗi vận đơn có dãy số thứ tự riêng bắt đầu từ 1. Một sự kiện gửi lại giữ nguyên mã. Hệ thống nhận phải giữ lịch sử, phát hiện số thứ tự bị khuyết và tránh làm lùi trạng thái khi sự kiện cũ đến muộn. Chỉ phát thông báo đã giao khi đủ chuỗi sự kiện và mỗi vận đơn chỉ được thông báo một lần.

| Lúc nhận | Vận đơn | Mã sự kiện | Thứ tự tại nguồn | Trạng thái |
|---|---|---|---:|---|
| 09h00 | VD-10 | E01 | 1 | Đã nhận hàng |
| 09h03 | VD-10 | E03 | 3 | Đã giao |
| 09h04 | VD-10 | E03 | 3 | Đã giao |
| 09h05 | VD-10 | E02 | 2 | Đang vận chuyển |
| 09h06 | VD-11 | E11 | 1 | Đã nhận hàng |
| 09h07 | VD-11 | E13 | 3 | Đã giao |

**Nhiệm vụ.** Dựng sơ đồ tuần tự giữa đơn vị vận chuyển, hệ thống bán hàng và dịch vụ thông báo. Lập bảng đối soát tại 09h08. Nêu cách xử lý nếu truy vấn lại nguồn xác nhận VD-11 có E12, thứ tự 2, trạng thái đang vận chuyển. Giả sử E12 được gửi bù lúc 09h10, E13 được phát lại lúc 09h11.

**Tự đối chiếu.** Tại 09h08 có sáu lần nhận và năm sự kiện duy nhất. VD-10 đủ ba số thứ tự, kết quả là đã giao và một thông báo. E02 đến sau E03 nhưng không đưa kiện hàng về trạng thái đang vận chuyển. VD-11 còn thiếu số 2 nên chưa được thông báo. Khi nhận E12, hệ thống hoàn tất chuỗi đến E13 và gửi đúng một thông báo cho VD-11. Đến 09h11 có tám lần nhận, sáu sự kiện duy nhất, hai thông báo và không còn khoảng trống.

**Bằng chứng cần nộp.** Bảng ánh xạ mã vận đơn, mã sự kiện, số thứ tự và trạng thái giữa hai hệ thống. Kèm nhật ký phát hiện trùng, thời điểm yêu cầu gửi bù, số thông báo và kết quả sau xử lý. Phân biệt việc API đã nhận thông điệp với việc giao dịch nghiệp vụ đã hoàn tất.

## Cách chấm

Mỗi bài thực hành có bốn tiêu chí. Cho 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng và 2 điểm nếu kiểm tra lại được. Người chấm ghi rõ một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa.

1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định.
2. Đưa ra quy tắc và mô hình nhất quán với dữ liệu, kể cả trường hợp biên.
3. Truy vết được yêu cầu đến ca nghiệm thu và bằng chứng thực tế.
4. Giải thích được lựa chọn, rủi ro còn lại và cách đo sau thay đổi.

Không chấp nhận lời giải cho phép hoàn tiền trùng, gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền dù tổng điểm cao. Yêu cầu người học sửa quy tắc và chạy lại đúng ca đã để lọt sai sót.
