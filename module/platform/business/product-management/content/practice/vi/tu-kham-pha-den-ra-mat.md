---
chapters:
  - "Thực hành tổng hợp"
---

# Từ lời mời đồng đội đến quyết định đầu tư

Đề tổng hợp giả lập cho sản phẩm quản lý lịch chơi theo nhóm. Người mua là quản trị viên câu lạc bộ, người trực tiếp sử dụng là thành viên. Tập thị trường phục vụ được có 2.000 câu lạc bộ, trong đó đội bán hàng hiện tiếp cận được 500. Không tính mỗi thành viên thành một khách hàng trả phí riêng.

## Khám phá

| Mã | Vai trò | Trích đoạn |
|---|---|---|
| I01 | Quản trị nhóm mới | “Tôi tạo xong lịch mà không biết ai đã nhận lời mời.” |
| I02 | Thành viên | “Tôi mở liên kết trên điện thoại, đăng ký xong thì mất tên đội.” |
| I03 | Quản trị nhóm lâu năm | “Tôi chỉ cần biết đủ người hay chưa, không cần thêm tin nhắn.” |
| I04 | Người duyệt chi | “Tôi có thể thử một tháng nếu biết có bao nhiêu buổi bị hủy được tránh.” |

Vẽ hành trình từ tạo lịch đến buổi chơi đầu tiên. Nêu một Jobs to Be Done, bằng chứng trái chiều và câu hỏi chưa thể trả lời. Đối thủ trực tiếp thu 250.000 đồng mỗi nhóm mỗi tháng, phương án thay thế là bảng tính miễn phí. Thử gói 200.000 đồng với chi phí phục vụ biến đổi 60.000 đồng mỗi nhóm mỗi tháng, chi phí cố định 14 triệu đồng mỗi tháng. Giá trên là giả thuyết, chưa có đơn trả tiền.

## Chọn phạm vi và bàn giao

Có 10 ngày công. Khôi phục lời mời sau đăng ký cần 4 ngày, bảng trạng thái cần 3 ngày, nhắc tự động cần 4 ngày, ghi nhận sự kiện và kiểm thử bắt buộc cần 3 ngày. Soạn sơ đồ giả định theo rủi ro, chọn MVP, dựng nguyên mẫu và thử với người dùng mới. Định nghĩa liên kết hết hạn, người đã vào nhóm, từ chối, mở lại và gửi trùng. Gắn từng tiêu chí chấp nhận với sự kiện và ca thử. Giao Project Manager lịch, phụ thuộc và tiêu chí dừng trước đợt thử. Soạn thông báo mời dùng thử cho quản trị viên và hướng dẫn hỗ trợ khi không vào được nhóm.

## Hai nhóm đã đủ thời gian quan sát

Đợt thí điểm phân ngẫu nhiên theo câu lạc bộ, một bản ghi tổng hợp mỗi nhóm thử nghiệm. Mỗi câu lạc bộ chỉ thuộc một nhóm. Các cột mời, chấp nhận, tổ chức và quay lại là chuỗi lồng nhau, đếm câu lạc bộ riêng biệt. Quay lại nghĩa là tổ chức buổi thứ hai trong 30 ngày. Tỷ lệ cần trợ giúp tính trên toàn bộ số được phân nhóm.

```csv
arm,assigned,invited,accepted,held_session,held_again_30d,needed_help
current,200,140,100,80,48,4
pilot,200,160,132,100,60,12
```

Quy ước trước thử, cân nhắc mở rộng nếu tỷ lệ tổ chức buổi đầu trên toàn bộ nhóm tăng ít nhất 5 điểm phần trăm, tỷ lệ cần trợ giúp không vượt 4% và không có lỗi mất quyền truy cập. Chưa phát hiện mất quyền. Thử nghiệm chỉ đánh giá trải nghiệm, chưa xác nhận mức sẵn sàng trả tiền.

## Nộp và tự kiểm tra

- Nộp bản định vị, mô hình kinh doanh, kế hoạch thử giá, bản PRD, lộ trình, kế hoạch ra mắt và biên bản bàn giao. Có thể chọn khôi phục lời mời, bảng trạng thái và kiểm thử vừa đủ 10 ngày. Hoãn nhắc tự động để kiểm tra nguy cơ làm phiền.
- Lãi đóng góp là 140.000 đồng mỗi nhóm mỗi tháng, cần 100 nhóm trả tiền để bù chi phí cố định. Tương ứng 20% của 500 nhóm tiếp cận được. Cần đo trả tiền thật và duy trì thuê bao trước khi dự báo doanh thu.
- Tỷ lệ tổ chức buổi đầu tăng từ 40% lên 50%. Quay lại trên toàn bộ tập tăng từ 24% lên 30%, nhưng trên tập đã tổ chức buổi đầu đều là 60%. Không ghi kết luận cải thiện giữ chân có điều kiện.
- Tỷ lệ cần trợ giúp tăng từ 2% lên 6%, vượt ngưỡng. Giữ quy mô thử, phân loại ticket và thử lại sau khi sửa. Ghi rõ ai quyết định, ngày đánh giá và điều kiện quay lui. Bàn giao cách đo số buổi hủy tránh được, vì bảng hiện tại chưa đo trực tiếp lợi ích mà I04 quan tâm.
