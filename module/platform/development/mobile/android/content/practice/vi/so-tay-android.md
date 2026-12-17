---
chapters:
  - "Sổ tay ngoại tuyến"
  - "Hàng đợi đồng bộ"
  - "WorkManager"
  - "Kiểm thử dữ liệu"
  - "Hoàn thiện sổ tay"
lessons:
  - "Lưu bản nháp bền vững để không phụ thuộc bộ nhớ tiến trình"
  - "Kiểm tra bản nháp khi xoay màn hình rồi mở lại sổ tay"
  - "Loại phản hồi tìm kiếm cũ khi truy vấn trước trả về sau truy vấn mới"
  - "Dùng SavedStateHandle cho mã ghi chú và bộ lọc cần phục hồi"
  - "Khai báo khóa màn hình Navigation 3 bằng NavKey và @Serializable để lưu ngăn xếp"
  - "Khôi phục ngăn xếp bằng rememberNavBackStack và kiểm tra lại quyền mở ghi chú"
  - "Mở ghi chú từ liên kết sâu và xác minh tham số nhận vào"
  - "Mở liên kết qua bước đăng nhập và hủy đích chờ khi người dùng đổi tài khoản"
  - "Kiểm tra liên kết tới ghi chú không tồn tại hoặc không có quyền đọc"
  - "Hủy tải tìm kiếm cũ và kiểm tra mã truy vấn trước khi nhận kết quả"
  - "Đảo thứ tự trả kết quả của hai truy vấn và kiểm tra danh sách đang hiển thị"
  - "Thiết kế entity và khóa chính gồm accountId với noteId"
  - "Tạo DAO cho thao tác thêm, sửa, xóa và tìm ghi chú"
  - "Lưu ghi chú và lệnh chờ trong cùng một giao dịch Room"
  - "Thiết kế lưu bản nháp và thời điểm lưu phù hợp thao tác nhập"
  - "Kiểm thử DAO theo khóa ghép khi hai tài khoản A và B cùng có ghi chú N01"
  - "Di chuyển bản nháp và hàng đợi lệnh cùng dữ liệu chính"
  - "Nâng cấp Room khi A và B cùng có N01 và tài khoản A còn lệnh R1 chưa gửi"
  - "Kết hợp Paging với bộ lọc và truy vấn tìm kiếm"
  - "Chặn phản hồi phiên A cập nhật màn hình tài khoản B"
  - "Xử lý lệnh của A còn chờ khi người dùng chuyển sang B"
  - "Không gắn lệnh chờ của A với token tài khoản B"
  - "Chọn thời điểm yêu cầu xác thực lại khi phiên hết hạn hoặc người dùng đổi tài khoản"
  - "Xác thực lại bằng BiometricPrompt trước khi mở ghi chú riêng và xử lý khi người dùng hủy"
  - "Kiểm tra hàng đợi khi tác vụ nền dừng sau R1 rồi tiếp tục với R3"
  - "Mở cùng một App Link hai lần qua bước đăng nhập rồi nhấn Back để kiểm tra bộ lọc"
  - "Kiểm tra xoay màn hình khác với kiểm tra hệ thống hủy tiến trình"
  - "Xác minh mở lại sổ tay vẫn có bản nháp và trạng thái chưa đồng bộ"
---

# Kiểm chứng sổ tay Android

Dựng bản thử với Compose, Room và máy chủ giả. Mỗi bài chọn các ca liên quan. Dùng máy ảo hoặc thiết bị thử, ghi lại API level và cấu hình. Xóa dữ liệu giữa các ca độc lập, giữ nguyên dữ liệu trong suốt một ca khôi phục hoặc nâng cấp.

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

**Ca dừng giữa hai lệnh độc lập.** Từ dữ liệu gốc, xếp R1 cho N01 và R3 đổi N02 thành “Họp chiều” trên phiên bản 1 của A. Dừng tác vụ sau khi máy chủ áp dụng R1 nhưng máy khách chưa ghi xác nhận. Cho chạy lại tới khi hết hàng chờ. N01 lên 4 và N02 lên 2, mỗi lệnh có đúng một lần ghi. Không dùng ca này làm trạng thái đầu cho ca xung đột.

**Ca R1 bị dùng sai.** Từ mốc 2, gửi lại nguyên R1 với cùng dữ liệu. Máy chủ trả về phiên bản 4. Giữ mã R1 nhưng đổi nội dung thành “Một bản khác”. Máy chủ giả phải từ chối và giữ “Tuần mới” ở phiên bản 4. Lưu riêng số yêu cầu và số lần thực sự thay đổi dữ liệu.

## Thực hiện trên Android

| Phần | Thao tác và điều kiện đạt |
|---|---|
| Room và DAO | Đặt khóa ghép theo tài khoản và mã ghi chú. Thử cả bảng từ khóa qua DAO. So sánh với kết quả lọc Kotlin khi từ khóa có chữ “Ọ” viết hoa. Kiểm tra riêng N02 và N03 để phát hiện việc gộp nhầm theo tiêu đề. |
| Ghi cục bộ | Ở mốc 1, cho lần ghi lệnh thất bại sau khi đã sửa bản nháp trong cùng giao dịch. Mở lại Room và đối chiếu với dữ liệu trước giao dịch. Không được xuất hiện bản sửa thiếu lệnh. Bỏ lỗi rồi thử lại, kiểm tra có đúng một R1. |
| Điều hướng | Dùng khóa màn hình có thể tuần tự hóa, chỉ lưu định danh cần thiết. Thử xoay thiết bị riêng với tình huống hệ thống tạo lại tiến trình. Phục hồi danh sách, bộ lọc và ghi chú theo đúng phiên. Kiểm tra nút Back sau khi liên kết được nhận hai lần. |
| Xác thực lại | Đánh dấu N01 của A là ghi chú riêng. Thử BiometricPrompt khi người dùng hủy, khi không có phương thức phù hợp và khi đã đổi sang B trước lúc nhận kết quả. Không mở nội dung của A cho B. Chỉ cho phép phương thức dự phòng đã được cấu hình trong bản thử. |
| Tìm kiếm | Dùng nguồn giả điều khiển được thứ tự phản hồi và kiểm tra danh sách hiển thị bằng Compose UI test. Không dùng khoảng chờ cố định để ép T2 về trước. |
| Đồng bộ nền | Trong kiểm thử WorkManager, dùng TestDriver để đáp ứng điều kiện mạng. Cho máy chủ giả ngắt kết nối sau khi áp dụng R1, rồi chạy lại với hàng chờ cũ. Đối chiếu kết quả của ca R1 và R3. Kiểm tra riêng trường hợp hệ thống trì hoãn tác vụ trên thiết bị. |
| Nâng cấp | Chạy kiểm thử migration từ bản có dữ liệu sang bản mới. Cài đè ứng dụng thử trên thiết bị, kiểm tra bản nháp và lệnh chờ trước khi cho phép đồng bộ. |

Không đặt tiêu chí dựa vào giờ chạy chính xác của tác vụ nền. Khi ứng dụng bị người dùng buộc dừng, thử mở lại thủ công và kiểm tra dữ liệu lưu bền.

Nộp kết quả DAO, ảnh màn hình sau khi phục hồi, số lần áp dụng từng lệnh trên máy chủ giả và số lệnh còn chờ. Dùng dữ liệu giả, loại thông tin xác thực khỏi nhật ký. Đồ án cuối cần có bằng chứng từ bản thử trên thiết bị ngoài kết quả kiểm thử tự động.
