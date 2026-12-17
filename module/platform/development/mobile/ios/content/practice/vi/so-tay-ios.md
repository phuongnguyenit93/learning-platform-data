---
chapters:
  - "Đồng bộ ngoại tuyến"
  - "Lệnh R1 gửi lại"
  - "Xung đột phiên bản"
  - "Chuyển tài khoản"
  - "Tìm kiếm bất đồng bộ"
  - "Tác vụ nền"
  - "Kiểm chứng sổ tay"
lessons:
  - "Định nghĩa hai tài khoản A và B có cùng mã ghi chú N01"
  - "Chọn phiên bản iOS và iPadOS tối thiểu cho ứng dụng dùng SwiftData và Observation"
  - "So sánh bố cục, cửa sổ và bàn phím của iPhone và iPad trên Simulator và thiết bị thật"
  - "Kiểm tra khả năng hỗ trợ API bằng #available và chọn phương án dự phòng cho iOS cũ"
  - "Tạo khóa ghi chú kết hợp mã tài khoản và mã ghi chú"
  - "Kiểm tra Hashable và Identifiable để tránh nhầm N01 giữa A và B"
  - "Khôi phục màn hình bằng định danh thay vì giữ đối tượng view"
  - "Quản lý bản nháp khi hai cửa sổ cùng mở một ghi chú trên iPad"
  - "Lưu bản nháp trong lúc chỉnh sửa và khi scene rời trạng thái hoạt động"
  - "Chọn mức Data Protection cho tệp đính kèm và thử đồng bộ khi thiết bị khóa"
  - "Tránh ghi đè bản nháp đang sửa khi mô hình nhận cập nhật từ mạng"
  - "Mô hình hóa đường dẫn bằng định danh nhẹ có phạm vi tài khoản"
  - "Dùng @SceneStorage để khôi phục mã ghi chú và bộ lọc riêng cho từng cửa sổ"
  - "Cấu hình Universal Links và kiểm tra associated domains"
  - "Xác minh quyền và chỉ mở N01 một lần khi nhận lại Universal Link sau đăng nhập"
  - "Lưu bản nháp theo tài khoản, ghi chú và phiên chỉnh sửa"
  - "Khôi phục bản nháp sau khi đóng và mở lại ứng dụng"
  - "Từ chối phản hồi trả về cho phiên hoặc tài khoản đã thay đổi"
  - "Lọc và sắp xếp ghi chú bằng @Query và FetchDescriptor"
  - "Ràng buộc định danh để A và B có thể cùng sở hữu N01"
  - "Hiển thị dữ liệu đã lưu khi thiết bị hoàn toàn mất mạng"
  - "Phân biệt tự động lưu với gọi ModelContext.save() và xử lý lỗi ghi dữ liệu"
  - "Chọn mức truy cập dữ liệu Keychain theo nhu cầu khóa thiết bị"
  - "Nâng cấp bản nháp và thao tác chờ cùng với dữ liệu ghi chú"
  - "Kiểm tra quá trình nâng cấp trên bản sao kho dữ liệu của phiên bản đã phát hành"
  - "Phục hồi khi chuyển đổi lược đồ thất bại mà vẫn giữ kho dữ liệu gốc"
  - "Dùng kho SwiftData tạm cho kiểm thử tích hợp"
  - "Kiểm tra khôi phục dữ liệu sau khi kết thúc và khởi động lại app"
  - "Chuẩn bị hướng dẫn thử cho mất mạng, R1 và chuyển tài khoản"
  - "Thử cập nhật từ build cũ để xác nhận migration trên thiết bị"
  - "Tạo hai tài khoản A và B có cùng mã N01 rồi kiểm tra nội dung từng tài khoản"
  - "Kiểm tra phản hồi tìm kiếm cũ sau khi đóng màn hình và chuyển tài khoản"
  - "Khôi phục bản nháp sau khi kết thúc app mà không tạo ghi chú trùng"
  - "Đối chiếu R1 đã đưa N01 từ phiên bản 3 lên 4 khi phản hồi bị mất"
  - "Gửi lại R1 trên bản thử sau khi mở lại ứng dụng và đối chiếu nhật ký chỉ có một lần ghi"
  - "Giải quyết xung đột khi R2 dựa trên phiên bản 4 và máy chủ đã có phiên bản 5"
  - "Chuyển từ A sang B khi A còn lệnh chờ và kiểm tra N01 của B không đổi"
  - "Nâng cấp kho dữ liệu cũ rồi đối chiếu ghi chú, bản nháp và hàng đợi theo tài khoản"
---

# Kiểm chứng sổ tay iOS

Dựng bản thử bằng SwiftUI, SwiftData và máy chủ giả. Mỗi bài chọn các ca liên quan. Ghi phiên bản iOS hoặc iPadOS, loại thiết bị và cấu hình bản dựng. Khởi tạo lại kho thử giữa các ca độc lập. Giữ kho cũ khi kiểm tra mở lại và nâng cấp.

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

## Thực hiện trên iOS và iPadOS

| Phần | Thao tác và điều kiện đạt |
|---|---|
| Khả năng hỗ trợ | Kiểm tra phiên bản hệ điều hành tối thiểu cho SwiftData và Observation ở cấu hình dự án. Thử bố cục danh sách, chi tiết và bàn phím trên iPhone rồi mở hai cửa sổ trên iPad nếu cấu hình cho phép. |
| Khôi phục giao diện | Mở N01 ở cửa sổ thứ nhất và N03 ở cửa sổ thứ hai. Giữ lựa chọn và bộ lọc nhỏ theo từng scene bằng SceneStorage. Khi hệ thống khôi phục cửa sổ, xác nhận lại phiên trước khi tải ghi chú. Nếu không còn lựa chọn hợp lệ, về danh sách của phiên hiện tại. |
| Bản nháp | Lưu trong khi chỉnh sửa và khi scene rời trạng thái hoạt động. Mở lại ứng dụng sau khi kết thúc tiến trình. Kiểm tra bản nháp từ SwiftData ngay cả khi hệ thống không phục hồi cửa sổ cũ. |
| Giao dịch SwiftData | Dùng ModelContext riêng cho ca thử, kiểm soát tự động lưu và ghi bản sửa cùng lệnh chờ trong một giao dịch. Giả lập lỗi trước khi hoàn tất, xử lý lỗi rồi mở lại kho từ context mới. Kiểm tra cả bản sửa và lệnh đều chưa được ghi. Chạy lại thành công, kiểm tra cả hai cùng tồn tại. |
| Liên kết và tìm kiếm | Thử liên kết hai lần qua bước đăng nhập rồi kiểm tra số màn hình trên NavigationStack. Chạy bảng tìm kiếm qua SwiftData. Dùng nguồn phản hồi giả để đảo thứ tự T1 và T2, sau đó lặp lại khi đã chuyển tài khoản. |
| Tệp được bảo vệ | Gắn tệp mẫu vào bản sửa và chọn mức Data Protection yêu cầu thiết bị mở khóa để đọc. Trên thiết bị thử có mật mã, khóa máy trước khi đọc tệp. Nếu tệp chưa sẵn sàng, giữ lệnh chờ và thử lại sau khi mở khóa. Kiểm tra riêng quyền đọc token từ Keychain. |
| Tác vụ nền | Đăng ký bộ xử lý theo định danh trước khi gửi yêu cầu. Cho bộ thử phát tín hiệu hết thời gian ngay sau R1. Hủy phần việc còn lại, giữ tiến độ và báo hoàn tất đúng một lần cho tác vụ đã nhận. Khi được chạy lại, đối chiếu trạng thái cuối với ca R1 và R3. |
| Nâng cấp | Mở bản sao kho cũ và kiểm tra dữ liệu sau chuyển đổi. Thử cài đè bản mới, không gỡ bản trước. Đối chiếu năm khóa, bản nháp và R1 trước khi kết nối mạng. |

Phân biệt một yêu cầu đã xếp lịch với một lần hệ thống thực sự giao tác vụ. Nếu tác vụ bị hoãn, thử đồng bộ khi trở lại ứng dụng. Không đặt thời hạn giả định cho hệ điều hành.

Nộp bảng trạng thái từng cửa sổ, kết quả đọc lại từ kho, số yêu cầu, số lần ghi trên máy chủ giả và số lệnh còn chờ. Che thông tin phiên. Với đồ án cuối, ghi rõ kết quả nào đến từ bản thử trên thiết bị và kết quả nào từ bộ mô phỏng.
