---
chapters:
  - "Biểu mẫu sản phẩm"
  - "Quyết định ra mắt"
lessons:
  - "Phân tích vì sao người chơi Hành Trình Sao nhấn nhận lại Q01 dù sổ giao dịch chỉ cấp 100 vàng một lần"
  - "Chọn bằng chứng bổ sung để phân biệt lỗi hiển thị với lỗi thực cấp tài sản trong mùa M01"
  - "Thống nhất với Project Manager phạm vi tối thiểu khi nhà cung cấp giao trễ và công bố tiêu chí ra mắt"
---

# Có nên mở rộng giao diện nhận thưởng Q01?

Hành Trình Sao chuẩn bị mùa M01. Người chơi hoàn thành trận, máy chủ đã cấp 100 vàng cho Q01 nhưng phản hồi bị mất. Trên giao diện cũ, người chơi có thể bấm lại mà chưa biết kết quả. Bản mới hiển thị trạng thái đang kiểm tra và cho phép lấy lại kết quả. Cùng một tài khoản chỉ nhận thưởng Q01 một lần trong mùa.

## Bằng chứng ban đầu

- PV01, phỏng vấn giả lập. “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.”
- PV02, phỏng vấn giả lập. “Tôi muốn xem số vàng đã cộng trước khi thoát màn.”
- GD01, sổ giao dịch thử. Hai yêu cầu của P01 trỏ cùng quyền Q01, chỉ có một bút toán cộng 100 vàng.
- DA01, thông báo dự án. Đối tác giao muộn 10 ngày làm việc. Nhóm có thể hoãn hoạt ảnh ăn mừng và bộ lọc lịch sử. Kiểm tra quyền nhận, hiển thị trạng thái và đối soát số dư phải có trước khi ra mắt.

Soạn bản mô tả vấn đề một trang, phạm vi PRD và tiêu chí nghiệm thu cho bốn trường hợp gồm thành công, mất phản hồi, nhấn lại và mở lại ứng dụng. Tách điều người chơi quan sát được khỏi kết luận về sổ giao dịch. Ghi rõ cách nối sự kiện trên giao diện với bằng chứng cấp thưởng mà vẫn phân biệt lần nhấn với quyền nhận.

## Hai đợt thử độc lập

Q01 đã hoàn thành trước khi người chơi chờ xác nhận. Ba việc hoàn thành nhiệm vụ, ghi sổ và nhìn thấy xác nhận có thời điểm khác nhau. Bảng này chỉ cho phép so sánh khả năng nhìn thấy xác nhận đúng hạn. Đếm tối đa một lần cho mỗi tài khoản, kể cả khi giao diện hiển thị lặp.

Thiết kế chia đều theo tài khoản. Mỗi tài khoản chỉ có một phiên đủ điều kiện. Chỉ số chính là tỷ lệ tài khoản nhìn thấy xác nhận nhận thưởng trong 60 giây kể từ lúc đủ điều kiện. Mẫu số gồm mọi tài khoản đã phân nhóm. Mức cải thiện tối thiểu có giá trị là 2 điểm phần trăm. Dừng mở rộng nếu tỷ lệ phiên bị văng vượt 1% hoặc phát hiện cấp trùng. Các ngưỡng này là quy ước của bài tập.

| Đợt | Nhóm | Được phân nhóm | Có bản ghi hiển thị | Xác nhận trong 60 giây | Phiên bị văng |
|---|---|---:|---:|---:|---:|
| A | Cũ | 6000 | 5900 | 4200 | 42 |
| A | Mới | 4000 | 3900 | 3200 | 28 |
| B | Cũ | 5000 | 4950 | 3500 | 30 |
| B | Mới | 5000 | 4940 | 3750 | 70 |

Đợt A kết thúc khi phát hiện bất thường. Đợt B dùng tập tài khoản khác, triển khai sau khi sửa cơ chế phân nhóm và xác minh lại nhật ký. Hai đợt đều không phát hiện cấp trùng. Đợt B đã đủ thời gian theo dõi theo kế hoạch.

## Hồ sơ cần bàn giao

1. Ghi cách kiểm tra sai lệch từ bước phân nhóm tới bước hiển thị. Giải thích vì sao chỉ dùng người có bản ghi hiển thị có thể làm sai kết luận.
2. Tính mức thay đổi tuyệt đối, khoảng tin cậy 95% xấp xỉ cho chênh lệch hai tỷ lệ độc lập và tỷ lệ phiên bị văng từng nhóm ở đợt B.
3. Gửi khuyến nghị cho nhóm dự án dưới dạng bản nháp. Nêu phạm vi có thể bàn giao, quyết định dùng giao diện nào và điều kiện mở lại thử nghiệm.

## Kết quả tự đối chiếu

Đợt A lệch 60/40 ngay tại phân nhóm dù thiết kế 50/50. Cần điều tra trước khi diễn giải tác động. Không gộp hai đợt. Đợt B tăng từ 70% lên 75%, chênh 5 điểm phần trăm với khoảng tin cậy xấp xỉ 3,25 đến 6,75 điểm. Phiên bị văng tăng từ 0,6% lên 1,4%, vượt ngưỡng. Dừng mở rộng và quay về giao diện ổn định trong khi xác minh nguyên nhân. Chỉ thử lại sau khi kiểm tra được bản sửa, luồng nhận lại và sổ thưởng.
