---
lessons:
  - "Chạy tác vụ dữ liệu trong container có giới hạn bộ nhớ rồi phân biệt lỗi tài nguyên với lỗi schema"
  - "Thử triển khai và quay lui một phiên bản pipeline khi schema đầu ra đã có người dùng"
---

# Phân biệt lỗi bộ nhớ và lỗi hợp đồng đầu ra

Chuẩn bị bản v1 đọc lô thử có 1.000 khóa duy nhất. Mỗi dòng có cột số nguyên `amount` bằng 10. Bản đã công bố có 1.000 dòng, tổng 10.000. Giữ nguyên vùng công bố này trong khi thử bản v2.

| Lượt | Thay đổi duy nhất | Dấu hiệu cần thu thập |
|---|---|---|
| A | Chạy v1 với dữ liệu chuẩn | Mã kết thúc, bộ nhớ cao nhất, schema và tổng kiểm soát |
| B | Hạ giới hạn bộ nhớ của container thử xuống dưới mức cần cho cùng tải | Trạng thái do môi trường chạy ghi nhận, biểu đồ bộ nhớ và bước cuối cùng hoàn tất |
| C | Dùng đủ bộ nhớ nhưng đổi tên cột đầu ra thành `gross_amount` | Kiểm tra hợp đồng phát hiện thiếu `amount` trước khi chuyển bản |
| D | Khôi phục tên cột, chia lô nhỏ rồi chạy lại | Vẫn có 1.000 khóa, 1.000 dòng và tổng 10.000 |

Không suy ra nguyên nhân hết bộ nhớ chỉ từ mã thoát. Nếu chưa tái hiện được lỗi B, báo mức đã đo thay vì ghi một lỗi giả định. Chuyển bản bằng một mốc công bố có thể khôi phục. Diễn tập đưa người đọc về v1, kiểm tra lại schema và tổng tiền. Nộp bằng chứng rằng người đọc chưa từng thấy lô dở dang.
