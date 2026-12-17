---
chapters:
  - "Sổ tay trên Android và iOS"
  - "Kotlin Multiplatform thực hành"
lessons:
  - "So sánh WorkManager với BGTaskScheduler khi đồng bộ sổ tay đang bị hoãn vì điều kiện thiết bị"
  - "Thử dừng tác vụ giữa hai bản ghi và xác minh lần chạy sau tiếp tục mà không nhân đôi thay đổi"
  - "Thu thập bằng chứng khôi phục sổ tay trên Android và iOS theo cùng ma trận gián đoạn"
  - "Bảo vệ lựa chọn native hay đa nền tảng bằng kết quả đo và phản hồi khi đánh giá dự án"
---

# Đối chiếu khôi phục sổ tay trên Android và iOS

Cài cùng hành vi trên hai bản native, chạy cùng một bộ ca và ghi kết quả từng nền tảng. Tách dữ liệu cần lưu bền khỏi trạng thái chỉ cần cho màn hình hiện tại.

## Dữ liệu đầu vào

Chỉ dùng tài khoản giả lập. Khóa của một ghi chú gồm cả `account` và `id`. Cột `rev` là phiên bản máy chủ. Mỗi ca độc lập bắt đầu từ cùng dữ liệu sau, trừ khi đề bài yêu cầu tiếp tục.

```csv
account,id,title,archived,rev
A,N01,Kế hoạch tuần,false,3
A,N02,Họp nhóm,false,1
A,N03,Họp nhóm,false,2
A,N04,Kế hoạch cũ,true,6
B,N01,Sổ riêng,false,8
```

Khi tìm, bỏ khoảng trắng ở hai đầu từ khóa, so khớp chuỗi con không phân biệt hoa thường, giữ dấu tiếng Việt và sắp theo mã. Chỉ lấy ghi chú chưa lưu trữ của tài khoản hiện tại.

| Tài khoản | Từ khóa | Danh sách mã mong đợi |
|---|---|---|
| A | toàn khoảng trắng | N01, N02, N03 |
| A | `  HỌP  ` | N02, N03 |
| A | `kế` | N01 |
| A | `sổ` | rỗng |
| B | `sổ` | N01 của B |

Gửi truy vấn T1 tìm `kế`, sau đó gửi T2 tìm `họp`. Chủ động hoàn tất T2 trước rồi mới trả T1. Kết quả cuối của A vẫn là N02 và N03. Lặp lại khi đóng màn hình hoặc đổi sang B trước lúc nhận T1. Phản hồi cũ không được thay đổi giao diện mới.

## Kịch bản đồng bộ

Mở `/notes/N01?q=k%E1%BA%BF` khi chưa có phiên. Đăng nhập A, xác minh quyền đọc, mở N01 đúng một lần dù nhận liên kết hai lần. Quay lại danh sách phải thấy bộ lọc `kế`. Nếu người dùng hủy đăng nhập, giữ màn hình công khai. Khi đổi tài khoản, xóa đích chờ của phiên cũ.

| Mốc | Hành động | Trạng thái phải quan sát được |
|---|---|---|
| 1 | A sửa N01 thành “Tuần mới” khi mất mạng, lưu bản nháp và lệnh R1 dựa trên phiên bản 3 rồi đóng ứng dụng | Mở lại khi vẫn ngoại tuyến thấy “Tuần mới” và đúng một lệnh chờ R1 |
| 2 | Máy chủ áp dụng R1, phản hồi bị mất. Khởi động lại rồi gửi chính R1 một lần nữa | Máy chủ trả lại kết quả đã ghi của R1, phiên bản vẫn là 4. Khi nhận xác nhận, máy khách xóa R1 khỏi hàng chờ |
| 3 | A sửa tiếp thành “Bản nháp A” với R2 dựa trên phiên bản 4. Thiết bị khác đã lưu “Bản nhóm” ở phiên bản 5 | Phát hiện xung đột. Giữ bản nháp và bản máy chủ để người dùng chọn, chưa ghi phiên bản 6 |
| 4 | Chuyển sang B trong lúc R2 chưa xử lý xong, cho phản hồi của A đến muộn | B chỉ thấy “Sổ riêng” phiên bản 8. R2 thuộc về A và không thể gửi bằng phiên B. Quay lại A vẫn giải quyết được xung đột |

Máy chủ giả ghi kết quả theo cặp tài khoản và mã lệnh. Khi gửi lại cùng nội dung, tra kết quả đã ghi trước khi so phiên bản gốc. Nếu dùng lại mã lệnh cho nội dung khác, từ chối lệnh và giữ nguyên dữ liệu.

**Thử nâng cấp riêng.** Ở phiên bản ứng dụng 1, lưu năm dòng gốc cùng bản nháp và R1 ở mốc 1. Ở phiên bản 2, thêm cột `last_synced_at` có thể để trống. Sau nâng cấp vẫn có năm khóa, một bản nháp, một lệnh chờ và chưa có thời điểm đồng bộ cho các dòng cũ. Nối mạng và làm lại mốc 2.

## Ma trận gián đoạn

| Tình huống | Android | iOS | Tiêu chí |
|---|---|---|---|
| Đổi bố cục và chuyển ra nền rồi trở lại | Compose, ViewModel, StateFlow | SwiftUI, tác vụ theo vòng đời view | Đúng ghi chú, không nhân đôi lượt đăng ký |
| Hệ thống phục hồi phiên giao diện | SavedStateHandle giữ mã và bộ lọc | SceneStorage giữ đường dẫn nhỏ cho từng scene | Tra lại dữ liệu sau khi xác nhận phiên. Hai cửa sổ độc lập không lấy nhầm lựa chọn |
| Người dùng đóng ứng dụng rồi mở lại | Đọc bản nháp từ Room | Đọc bản nháp từ SwiftData | Bản nháp và lệnh chờ còn nguyên kể cả khi mở ở màn hình danh sách |
| Tác vụ nền bị hoãn hoặc dừng | WorkManager | BGTaskScheduler | Khi có cơ hội chạy lại, xử lý tiếp các lệnh chưa xác nhận. Không đặt hạn bắt buộc hệ điều hành phải đánh thức ứng dụng |

**Ca dừng giữa hai lệnh độc lập.** Từ dữ liệu gốc, xếp R1 cho N01 và R3 đổi N02 thành “Họp chiều” trên phiên bản 1 của A. Dừng tác vụ sau khi máy chủ áp dụng R1 nhưng máy khách chưa ghi xác nhận. Cho chạy lại tới khi hết hàng chờ. N01 lên 4 và N02 lên 2, mỗi lệnh có đúng một lần ghi. Không dùng ca này làm trạng thái đầu cho ca xung đột.

## Phần dùng chung bằng Kotlin Multiplatform

Đưa quy tắc xử lý kết quả vào commonMain. Viết commonTest cho lệnh mới hợp lệ, lệnh đã xác nhận, mất mạng và xung đột phiên bản. Kiểm tra cùng các kết quả đó sau khi chuyển sang Swift. Giữ việc lập lịch và lưu cục bộ ở mỗi nền tảng. Thử cung cấp tên nền tảng bằng expect/actual và bằng một interface được truyền vào.

Nộp bảng có phiên bản hệ điều hành, cách tạo gián đoạn, mã ghi chú, phiên bản trước và sau, lệnh chờ và bằng chứng chạy lại. Phân biệt kết quả mô phỏng với số đo trên thiết bị. So sánh thời gian sửa một quy tắc ở hai bản riêng và ở bản có mã dùng chung.
