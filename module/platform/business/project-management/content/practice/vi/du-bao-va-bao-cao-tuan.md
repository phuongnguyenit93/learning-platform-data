---
chapters:
  - "AI hỗ trợ điều phối dự án"
lessons:
  - "Ước lượng ba điểm cho công việc tích hợp khi thời gian phản hồi của đối tác chưa chắc chắn"
  - "Tính công suất còn lại sau lịch nghỉ, trực hỗ trợ và phần thời gian chia cho dự án khác"
  - "Tách thời gian chờ khỏi thời gian thực hiện bằng lịch sử chuyển trạng thái của từng đầu việc"
  - "Đo thông lượng từng tuần và tuổi các việc đang mở để phát hiện hàng chờ kiểm thử tăng"
  - "Tính kỳ vọng mức dịch vụ SLE từ thời gian chu kỳ và so với tuổi của việc chưa đóng"
  - "Lấy mẫu lại thông lượng lịch sử để dự báo khoảng ngày hoàn thành cho 30 việc còn lại"
  - "Kiểm tra độ nhạy của dự báo khi bổ sung phạm vi hoặc thay đổi cơ cấu đội"
  - "Đối chiếu dự báo với kết quả cuối kỳ và giải thích sai số do giả định, phạm vi hay dữ liệu"
  - "Cấu hình bảng Jira có trạng thái chờ kiểm thử, quy tắc chuyển việc và giới hạn việc đang làm"
  - "Đọc Control Chart của Jira sau khi chọn trạng thái bắt đầu và kết thúc chu kỳ"
---

# Dự báo hàng chờ kiểm thử và duyệt báo cáo tuần

Đây là phần diễn tập điều phối của dự án nhận thưởng M01. Lấy cuối tuần 8 làm mốc dự báo. Phạm vi cơ sở còn 30 việc, bao gồm cả việc đã bắt đầu. Dữ liệu ước lượng, trạng thái và biên bản đều là giả lập.

## Công suất tuần tới

Một gói tích hợp có thời lượng lạc quan 2 ngày, khả dĩ nhất 5 ngày và bi quan 14 ngày làm việc. Tính kỳ vọng PERT theo trọng số 1, 4, 1. Nhóm có 4 người, mỗi người làm 5 ngày. Trừ 2 ngày-người nghỉ phép, 3 ngày-người trực và 25% thời gian cả tuần của 2 người dành cho dự án khác. Các khoản này không chồng nhau. Giải thích vì sao chưa thể suy ra số việc sẽ hoàn thành từ công suất còn lại.

## Lịch sử chuyển trạng thái

Mẫu dưới đây chỉ gồm sáu việc của tuần 8. Mỗi dòng ghi thời điểm bắt đầu một trạng thái. Dùng số giờ làm việc tích lũy, mốc 0 là đầu tuần, mốc 40 là cuối tuần. Hết giờ 40 mới chốt báo cáo. Giờ 42 thuộc tuần kế tiếp.

```csv
issue,work_hour,status
J01,0,doing
J01,8,waiting_qa
J01,12,testing
J01,16,done
J02,2,doing
J02,10,waiting_qa
J02,20,testing
J02,26,done
J03,4,doing
J03,14,waiting_qa
J04,12,doing
J04,23,waiting_qa
J05,22,doing
J05,32,waiting_qa
J06,30,doing
J02,42,doing
```

1. Dựng bảng Jira theo bốn trạng thái trên. Chỉ chuyển sang chờ kiểm thử khi có bản dựng và ca thử. Chỉ đóng khi có kết quả đạt. Quy ước hàng chờ tối đa hai việc. Tại giờ 24 và 40, đo số việc đang làm từ lúc bắt đầu đến trước lúc đóng, đếm riêng hàng chờ.
2. Dùng Control Chart với phạm vi gồm doing, waiting_qa và testing. Đối chiếu chu kỳ từng việc đã đóng với phép tính trên giờ làm việc. Nếu công cụ dùng giờ lịch, ghi lại cấu hình trước khi so sánh. Đo lại khi loại thời gian chờ. Tính tuổi của việc mở từ lúc bắt đầu và thời gian chờ hiện tại từ lúc vào hàng.
3. Lưu ảnh chụp tại giờ 40 và bản cập nhật sau giờ 42. Mẫu không chứa toàn bộ việc đóng của tuần. Dùng bảng tổng bên dưới khi dự báo.

## Kỳ vọng cho một việc

Mười việc cùng loại đã đóng trước tuần 8 có thời gian chu kỳ tính theo giờ làm việc như dưới đây. Quy ước chọn phân vị theo thứ hạng làm tròn lên. Lấy hạng nhỏ nhất đạt ít nhất 85% mẫu sau khi sắp xếp. Ghi rõ đơn vị thời gian và mốc bắt đầu, kết thúc trước khi so với dữ liệu Jira.

```csv
issue,cycle_hours
H01,24
H02,12
H03,10
H04,16
H05,28
H06,20
H07,18
H08,14
H09,32
H10,40
```

Mốc thứ 9 là 32 giờ. Đặt kỳ vọng có ít nhất 85% việc hoàn thành trong 32 giờ làm việc kể từ lúc vào doing. Có 9/10 việc lịch sử đạt. Tại giờ 40, J03 đã mở 36 giờ, vượt mốc 4 giờ dù mới chờ kiểm thử 26 giờ. Ưu tiên gỡ chặn trước khi kéo thêm việc. Đây là tín hiệu cần xem xét. Dự báo thời gian hoàn thành 30 việc bên dưới dùng thông lượng theo tuần.

## Thông lượng và độ nhạy

Mỗi dòng là số việc riêng biệt hoàn thành trong tuần theo ảnh chụp cuối tuần. Tuần 5 gián đoạn vì mất môi trường kiểm thử. Dùng cả tám tuần làm kịch bản cơ sở. Các việc dự báo có quy mô tương tự trước đây và đội giữ nguyên cách làm.

```csv
week,completed
1,5
2,6
3,4
4,6
5,2
6,5
7,7
8,5
```

Lấy mẫu có hoàn lại từ tám quan sát, mỗi tuần tương lai lấy một lần độc lập. Một giá trị lặp lại được giữ đủ số lần. P50 và P85 là số tuần nhỏ nhất để xác suất hoàn thành đạt ít nhất 50% và 85%. Hãy dự báo cho 30 việc, thử thêm sáu việc và thử riêng giả định đã loại được nguyên nhân gián đoạn tuần 5.

Có thể tính chính xác phân phối của phép lấy mẫu này bằng cách đếm số chuỗi thông lượng, tránh phụ thuộc vào hạt giống ngẫu nhiên. Bắt đầu với một chuỗi có tổng bằng 0. Ở mỗi tuần, cộng từng quan sát vào mỗi tổng cũ, gom số chuỗi có cùng tổng và chặn tổng tại mục tiêu. Chia số chuỗi đã đạt mục tiêu cho tổng số chuỗi đến tuần đó. Dừng khi đã có cả hai mốc.

Khi đổi người kiểm thử, ghi rõ năng lực nào mất đi và dữ liệu nào cần thu lại. Nếu cuối tuần 8 phát hiện thêm việc cần làm, nêu cách tránh đếm hai lần việc đã có trong phạm vi. Đến cuối tuần 16, nhóm thực tế mới hoàn tất đủ 30 việc gốc, không thêm phạm vi. Hai tuần sau khi dự báo có gián đoạn môi trường. Đánh giá sai số so với dự báo cũ trước khi cập nhật mô hình.

## Biên bản để kiểm tra bản nháp AI

| Mã | Nguồn đã lược bỏ thông tin riêng |
|---|---|
| BB01 | Trưởng nhóm kiểm thử nhận việc xác minh môi trường trước 12 giờ thứ Hai tuần 9. |
| BB02 | Đại diện vận hành sẽ xác nhận kịch bản phục hồi. Chưa chốt ngày giao. |
| BB03 | Nhà tài trợ yêu cầu phân tích thêm sáu việc, chưa phê duyệt tăng phạm vi. |
| CP08 | Bảng đã đối soát ở giờ 40 ghi chi phí thực tế lũy kế 450 triệu đồng trên ngân sách 900 triệu đồng. |

Bản nháp do AI tạo ghi “Đại diện vận hành sẽ sửa môi trường trước trưa thứ Hai. Cả hai việc đều đã có hạn. Phạm vi đã tăng thành 36 việc. Tuần 8 chỉ đóng bốn việc vì J02 đã mở lại. Dự án đã hoàn thành 50%.”

Lập bảng sửa lỗi có mã nguồn, người phụ trách, hạn được xác nhận và điều còn phải hỏi. Chỉ đưa dữ liệu đã được phép sử dụng vào công cụ, bỏ danh tính cá nhân, thông tin liên lạc và điều khoản hợp đồng. Soạn báo cáo tại giờ 40 kèm phụ lục sự kiện sau chốt. Mỗi lần hàng chờ vượt hai việc chỉ tạo một cảnh báo cho trưởng nhóm kiểm thử, cập nhật cảnh báo đó cho tới khi hàng chờ trở về ngưỡng. Lưu bản nháp, phần chỉnh sửa và phê duyệt của Project Manager trước khi công bố.

## Kết quả tự đối chiếu

- Kỳ vọng PERT là 6 ngày làm việc. Công suất còn 12,5 ngày-người. Thời lượng phụ thuộc đối tác và công sức khả dụng là hai đại lượng khác nhau.
- Giờ 24 có 4 việc đang làm, 2 việc chờ. Giờ 40 có 4 việc đang làm, 3 việc chờ. Cảnh báo bắt đầu ở giờ 32. J01 và J02 có chu kỳ 16 và 24 giờ, trong đó chờ 4 và 10 giờ. Bỏ phần chờ còn 12 và 14 giờ.
- Giờ 40, tuổi J03–J06 lần lượt là 36, 28, 18 và 10 giờ. Ba việc chờ đã chờ 26, 17 và 8 giờ. J02 mở lại ở giờ 42 cần được đánh giá lại khối lượng cho lần dự báo kế tiếp.
- Với 30 việc, xác suất xong sau 6 và 7 tuần lần lượt xấp xỉ 57,87% và 92,17%. P50 rơi vào cuối tuần 14, P85 vào cuối tuần 15. Với 36 việc, cả hai mốc rơi vào cuối tuần 16. Nếu bỏ tuần 5 và giữ 30 việc, cả hai mốc rơi vào cuối tuần 14. Không loại tuần thấp chỉ để làm đẹp dự báo.
- Thực tế 8 tuần, muộn 2 tuần so với P50 và 1 tuần so với P85. Kiểm tra lại giả định các tuần độc lập nếu gián đoạn kéo dài. Một lần vượt P85 chưa đủ để đánh giá độ tin cậy dài hạn.
- Giữ 5 việc đóng ở báo cáo tuần 8. BB01 giao việc xác minh cho trưởng nhóm kiểm thử. BB02 còn thiếu hạn và BB03 chưa đổi phạm vi. Tỷ lệ chi ngân sách 50% không cho biết tỷ lệ hoàn thành công việc.
