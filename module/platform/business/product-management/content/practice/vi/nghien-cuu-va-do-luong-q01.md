---
chapters:
  - "Công cụ quản lý sản phẩm"
  - "AI hỗ trợ Product Manager"
---

# Từ phỏng vấn đến quyết định sửa luồng nhận Q01

Hành Trình Sao thử cách hiển thị trạng thái sau khi mất phản hồi. Trong mùa M01, mỗi tài khoản đủ điều kiện chỉ nhận Q01 một lần, trị giá 100 vàng. Dữ liệu dưới đây là giả lập. Mẫu năm tài khoản dùng để thử cách đo, độc lập với hai đợt thử nghiệm ra mắt.

## Hồ sơ nghiên cứu

| Mã | Hoàn cảnh | Nguyên văn hoặc bằng chứng |
|---|---|---|
| PV01 | Kết nối bị ngắt | “Tôi thấy nút vẫn sáng nên tưởng mình chưa nhận được.” |
| PV02 | Vừa thắng trận | “Tôi muốn xem số vàng đã cộng trước khi thoát màn.” |
| PV03 | Chơi các trận liên tiếp | “Tôi muốn vào trận kế tiếp ngay, đừng bắt tôi đóng thêm một hộp thoại.” |
| PV04 | Mở lại ứng dụng sau khi mất mạng | “Tôi cần chỗ xem lại lần nhận gần nhất.” |
| PV05 | Dùng trình đọc màn hình | “Tôi nghe thấy chữ đang chờ, sau đó chẳng nghe gì nữa.” |
| GD01 | Dữ liệu thử của P01 | Hai yêu cầu cho cùng Q01 trỏ tới một bút toán cộng 100 vàng. |

Không có khóa nối người trả lời phỏng vấn với P01. Chỉ các câu đã ẩn danh và mã PV được phép dùng để thử công cụ AI. Người rà soát giữ GD01 để kiểm tra riêng. Loại bỏ tên, địa chỉ liên hệ, bản ghi âm và mã tài khoản khi soạn đầu vào.

Bản tóm tắt AI cần kiểm tra ghi “Cả năm người đều muốn xem hộp thoại bắt buộc. PV02 nói ‘Tôi bị trừ mất vàng’. GD01 xác nhận đã cộng hai lần cho người trả lời PV01. Có thể bỏ thông báo âm thanh.” Bản PRD do AI đề xuất chỉ ghi “Khi thành công thì hiện hộp thoại, mục tiêu là phản hồi nhanh hơn.”

1. Lập bảng Notion có mã, hoàn cảnh, câu gốc và nhận định riêng. Trên Miro, nhóm theo nhu cầu, giữ PV03 cạnh PV02 và đánh dấu PV05 để kiểm tra khả năng tiếp cận. Yêu cầu bản tóm tắt mới dẫn mã cho từng ý. Đánh dấu câu không có nguồn và dữ kiện vượt quá phạm vi mẫu.
2. Tạo ý tưởng về trạng thái nhận thưởng trong Jira Product Discovery, gắn các bằng chứng và liên kết một việc triển khai trên Jira. Thử mô tả cùng việc đó trong Linear ở bản mô phỏng khác. Chọn một nơi duy nhất quản lý trạng thái giao việc. Ghi người duyệt, phiên bản PRD và lý do thay đổi trong Confluence.
3. Dùng Figma thử hai luồng, xác nhận ngay trong màn chơi và tra cứu lại sau gián đoạn. Ghi hành động đầu tiên của người thử khi phản hồi bị mất. Viết điều kiện chấp nhận cho nhấn lại, thoát ứng dụng và thông báo trạng thái bằng trình đọc màn hình. Kiểm thử thực tế phần đọc trạng thái trên bản ứng dụng.
4. So sánh A hiển thị ngay và B mở lịch sử theo công thức phạm vi tiếp cận × tác động × độ tin cậy / công sức. A có các giá trị 800, 2, 0,75 và 4 tuần-người. B có 500, 2, 0,8 và 4 tuần-người. Thử lại khi A cần 8 tuần-người hoặc độ tin cậy của A còn 0,4. Đây là giả định để thử độ nhạy. Ghi riêng yêu cầu bắt buộc về cấp thưởng đúng và khả năng tiếp cận.

## Kiểm tra phép đo trước khi công bố

Giờ địa phương UTC+7. Mỗi tài khoản được phân nhóm và đủ điều kiện ngay tại sự kiện eligible. Mỗi dòng là một sự kiện, dữ liệu đầy đủ đến hết ngày 13/04. Xác nhận hợp lệ phải xuất hiện sau khi đủ điều kiện và cách mốc đó tối đa 60 giây. Không bắt buộc có sự kiện nhấn trong chỉ số chính vì ứng dụng có thể hiển thị lại kết quả cũ.

```csv
account,event,local_time
U01,eligible,2027-04-12 09:00:00
U01,tap,2027-04-12 09:00:05
U01,confirmed,2027-04-12 09:00:30
U01,confirmed,2027-04-12 09:00:35
U02,eligible,2027-04-12 09:02:00
U02,tap,2027-04-12 09:02:50
U02,confirmed,2027-04-12 09:03:01
U03,eligible,2027-04-12 09:04:00
U03,confirmed,2027-04-12 09:05:00
U04,confirmed,2027-04-12 09:05:59
U04,eligible,2027-04-12 09:06:00
U05,eligible,2027-04-12 23:59:30
U05,tap,2027-04-12 23:59:40
U05,confirmed,2027-04-13 00:00:10
U01,app_open,2027-04-13 08:30:00
U02,app_open,2027-04-13 09:00:00
U05,app_open,2027-04-13 10:00:00
U05,app_open,2027-04-13 10:05:00
```

Dựng phễu Amplitude theo thứ tự eligible → confirmed, cho phép sự kiện xen giữa. Kiểm tra riêng biên 60 giây bằng dữ liệu gốc nếu cách tính của công cụ khác quy ước đề bài. Dùng Mixpanel đối chiếu tập tài khoản chuyển đổi với người có app_open vào ngày lịch ngay sau ngày đủ điều kiện. Ghi rõ sự kiện gốc để xác định ngày, múi giờ và đơn vị đếm. Thử đổi sang cửa sổ từ 24 đến dưới 48 giờ rồi xác định phần dữ liệu còn thiếu.

## Mốc đối chiếu và hồ sơ duyệt

- Không có phát biểu bị trừ vàng, bằng chứng cộng hai lần hay căn cứ liên kết PV01 với GD01. Nhu cầu xem số vàng có thể được đáp ứng theo nhiều cách. Thử quy trình thông báo trạng thái cho PV05 dù chỉ có một ý kiến nhắc tới.
- A đạt 300, B đạt 200. Hai lần thay đổi độc lập làm A còn 150 và 160. Nêu dữ liệu cần thu thêm trước khi quyết định.
- U01, U03 và U05 đạt, tức 3/5. U01 chỉ tính một lần, U02 quá hạn một giây, U04 sai thứ tự. Nếu chèn bước tap bắt buộc, chỉ còn U01 và U05. U05 hoàn tất qua nửa đêm.
- Trong nhóm đạt, U01 và U05 mở lại vào ngày lịch kế tiếp, tức 2/3. Nếu lấy cả nhóm đủ điều kiện, kết quả là 3/5. Chưa thể chốt cửa sổ 24–48 giờ cho mọi tài khoản với dữ liệu chỉ đến hết 13/04.
- Bàn giao bảng đối chiếu từng nhận định với mã nguồn, bản PRD có chỉ số đo được và các luồng ngoại lệ, nhật ký phần AI đề xuất và phần con người sửa. Product Manager duyệt phạm vi và người phụ trách phân tích xác nhận phép đo trước khi chuyển cho đội phát triển.
