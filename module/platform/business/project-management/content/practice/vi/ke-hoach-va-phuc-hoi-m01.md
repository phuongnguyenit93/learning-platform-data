---
chapters:
  - "Biểu mẫu dự án"
  - "Dự án phần mềm"
  - "Dự án thuê ngoài và triển khai"
  - "Phục hồi dự án trễ"
lessons:
  - "Tính CPI và SPI tại ngày chốt với PV 500 triệu, EV 400 triệu và AC 450 triệu đồng"
  - "So sánh EAC của ngân sách 900 triệu khi phần vượt chi chỉ xảy ra một lần hoặc tiếp diễn"
---

# Kế hoạch giao hệ thống nhận thưởng mùa M01

Bối cảnh giả lập của Hành Trình Sao. Ngày mở mùa đã công bố. Phạm vi bắt buộc gồm kiểm tra quyền Q01 theo tài khoản, cấp đúng 100 vàng một lần, hiển thị trạng thái, đối soát và phục hồi sau mất phản hồi. Hoạt ảnh ăn mừng và bộ lọc lịch sử có thể chuyển sang đợt tiếp theo nếu được duyệt.

## Trách nhiệm và cam kết

Nhà tài trợ phê duyệt thay đổi ngày ra mắt và ngân sách. Product Manager xác nhận giá trị cùng phạm vi tối thiểu. Project Manager tổng hợp tác động và điều phối triển khai. Đối tác cung cấp dịch vụ ghi nhận quyền thưởng. Nhóm ứng dụng phụ trách giao diện, nhóm dữ liệu đối soát và đại diện vận hành ký nghiệm thu. Bộ phận hỗ trợ cần kịch bản xử lý khi người chơi cho rằng bị mất thưởng.

Chấm hai hồ sơ đối tác theo thang 1–5, điểm cao tốt hơn. Trọng số lần lượt là chất lượng 50%, tiến độ 30%, chi phí 20%. A đạt (5, 4, 2), B đạt (4, 3, 5). Thử lại với trọng số (30%, 20%, 50%). Tình huống tiếp theo giả định đã chọn A theo trọng số ban đầu.

## Lịch đã duyệt

Đếm ngày làm việc từ mốc 0. Các việc nối tiếp bắt đầu ngay khi đủ điều kiện. Hai việc A và B chạy song song với nguồn lực riêng. Không có ngày nghỉ bất thường. Mốc hoàn thành muộn nhất là cuối ngày làm việc thứ 20.

| Mã | Công việc | Cần xong trước | Thời lượng (ngày làm việc) |
|---|---|---|---:|
| A | Đối tác bàn giao dịch vụ và bản ghi kiểm thử | Không | 7 |
| B | Hoàn thiện giao diện và dữ liệu thử nội bộ | Không | 10 |
| C | Tích hợp và kiểm tra sổ giao dịch | A, B | 5 |
| D | UAT và diễn tập quay lui | C | 3 |
| E | Phát hành và xác nhận bàn giao | D | 2 |

Đối tác thông báo A cần thêm hai tuần, tương đương 10 ngày làm việc. Không được bỏ UAT. Nhóm đề xuất tách A thành phần bắt buộc sẵn sàng ngày 10 và phần tùy chọn sẵn sàng ngày 17. Nếu tách, đối tác phải chứng minh phần bắt buộc chạy độc lập. Phần tùy chọn cần một đợt tích hợp và nghiệm thu riêng. Chưa có xác nhận của đối tác và chưa có phê duyệt thay đổi.

## Cập nhật cuối tuần phục hồi đầu tiên

Chỉ mở phần này sau khi nộp phương án ở mốc ban đầu. Nhà tài trợ duyệt tách phạm vi ngày 5 với điều kiện phần bắt buộc vượt kiểm thử độc lập. Đến cuối ngày 10, B đã xong, đối tác giao 3/4 giao diện, ca kiểm tra cuối bị mở lại vì bản dựng thiếu trạng thái yêu cầu đang chờ. Đối tác xác nhận chậm thêm 2 ngày làm việc và đội nội bộ cần một ngày kiểm tra độc lập ngay sau khi nhận đủ. Chỉ khởi động C sau khi kiểm tra đạt. Không rút ngắn C, D hay E. Phí kiểm tra ngoài kế hoạch 12 triệu đồng chưa nằm trong AC ở bảng tài chính riêng.

Tính lại ngày có thể bắt đầu tích hợp và ngày kết thúc sớm nhất. Chuẩn bị thông báo khi dự báo trễ trên 1 ngày hoặc phụ phí vượt 10 triệu đồng. Ai có quyền quyết định? Ghi phần đã thay đổi so với đường cơ sở và giữ phiên bản cũ. Nếu ngày 12 đối tác vẫn chưa giao, đưa ra thời điểm kiểm tra kế tiếp thay vì tự đánh dấu hoàn tất.

Khi đủ điều kiện vào cuối ngày 13, C làm từ ngày 14 đến 18, D từ ngày 19 đến 21 và E từ ngày 22 đến 23. Trễ 3 ngày so với mốc 20, cả hai điều kiện báo cáo đều bị vượt. Chưa thể hứa giữ ngày cũ. Xin nhà tài trợ duyệt lại ngày và phí, giữ nguyên yêu cầu UAT.

## Chi phí tại ngày báo cáo

Đơn vị triệu đồng. Tổng ngân sách được duyệt BAC = 900. Tại cùng ngày chốt, giá trị kế hoạch PV = 500, giá trị đạt được EV = 400 và chi phí thực tế AC = 450. Ước tính chi phí hoàn thành theo hai giả định. Ở phương án thứ nhất phần việc còn lại thực hiện đúng đơn giá dự toán. Ở phương án thứ hai hiệu suất chi phí hiện tại tiếp diễn. Không dùng SPI để đổi thẳng sang ngày trễ.

## Dữ liệu nghiệm thu

| Ca | Dữ kiện | Điều kiện đạt |
|---|---|---|
| U01 | P01 dùng một vé trong hai vé để hoàn thành T01, có sẵn 50 vàng | Còn một vé và 150 vàng sau Q01 |
| U02 | Phản hồi lần nhận bị mất, P01 yêu cầu lại | Hiển thị đúng kết quả, vẫn 150 vàng và một bút toán thưởng |
| U03 | Hai yêu cầu mua khác mã, cùng giá 100 vàng, gửi đồng thời sau U02 | Một yêu cầu thành công, số dư cuối 50 vàng |
| U04 | Thử quay lại giao diện cũ sau khi đã ghi thưởng | Giữ nguyên giao dịch và trạng thái quyền nhận |

Lần nghiệm thu đầu U02 có hai bút toán thưởng. Dừng nghiệm thu phiên bản này. Yêu cầu biên bản lỗi, mã bản sửa, kết quả chạy lại trên dữ liệu đặt lại và bằng chứng của cả bốn ca trước khi đề nghị ký. Đây là lỗi giả lập ở bản thử, tách biệt với kết quả mùa chính thức.

## Đầu ra và mốc đối chiếu

- Nộp điều lệ, WBS, RACI, sổ rủi ro và phụ thuộc, kế hoạch gốc, báo cáo một trang và yêu cầu thay đổi. Giữ riêng phương án đang chờ duyệt và kế hoạch đã duyệt.
- Hồ sơ A và B lần lượt đạt 4,1 và 3,9. Khi đổi trọng số, A đạt 3,3 và B đạt 4,3.
- Đường găng ban đầu là B → C → D → E. A có ba ngày dự trữ. Nếu giữ nguyên phạm vi, kết thúc ngày 27, trễ bảy ngày làm việc. Tách bàn giao chỉ giữ được ngày 20 nếu phần bắt buộc thực sự sẵn sàng ngày 10 và các giả định khác giữ nguyên.
- CPI xấp xỉ 0,889 và SPI bằng 0,8. Hai dự báo EAC lần lượt là 950 và 1.012,5 triệu đồng. Ghi rõ cơ sở lựa chọn trước khi xin điều chỉnh ngân sách.
- Bàn giao kèm danh sách phần hoãn, người chịu trách nhiệm, lịch kiểm tra sau phát hành và điều kiện phải quay lui.
