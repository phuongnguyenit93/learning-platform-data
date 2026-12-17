---
chapters:
  - "Điều hướng với go_router"
  - "Trạng thái với Riverpod"
  - "BLoC và Cubit"
  - "Dữ liệu ngoại tuyến với Drift"
  - "Firebase và Supabase"
  - "Dự án sổ tay đồng bộ"
lessons:
  - "Cấu hình Dio với thời hạn chờ, interceptor và CancelToken theo vòng đời màn hình"
  - "Cho ba yêu cầu cùng hết phiên chờ một lần làm mới rồi kiểm tra yêu cầu nào được gửi lại"
  - "Dùng json_serializable và build_runner tạo bộ chuyển đổi cho API ghi chú có trường tùy chọn"
  - "Mô hình hóa kết quả lưu thành công, xung đột hoặc chờ mạng bằng Freezed"
  - "Kiểm thử dữ liệu JSON cũ, giá trị enum mới và thời điểm có độ lệch múi giờ"
---

# Sổ tay đồng bộ trên Flutter

Tạo một kho dữ liệu giả có thể chủ động trả lỗi, đảo thứ tự phản hồi và lưu lịch sử lệnh. Dùng cùng hợp đồng cho hai cách quản lý trạng thái. Mỗi bài chỉ thay thành phần đang học.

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

## Kiểm chứng theo từng phần

- **go_router** — Kiểm tra khởi chạy lạnh, tải lại trang web và nút quay lại. Thử thêm mã sai định dạng và bản ghi đã xóa. Với bản ghi ngoài phạm vi, không tiết lộ tiêu đề hoặc nội dung.
- **Riverpod và BLoC** — Dùng repository giả trong ProviderContainer và bloc_test. Đối chiếu chuỗi trạng thái quan sát được với cùng lịch T1, T2. Tạo lỗi lưu rồi thử lại, thông báo thành công chỉ xuất hiện một lần.
- **Dio và mô hình JSON** — Thử ba yêu cầu đọc cùng hết phiên. Chỉ làm mới một lần, hủy một yêu cầu khi rời màn hình và chỉ phát lại hai yêu cầu còn hiệu lực nếu làm mới thành công. Kiểm tra JSON thiếu trường tùy chọn, trạng thái lạ và hai thời điểm tương đương `2026-04-02T07:00:00+07:00` và `2026-04-02T00:00:00Z`.
- **Drift** — Mô phỏng lỗi giữa lúc ghi nháp và ghi lệnh. Giao dịch phải hoàn tất cả hai thay đổi hoặc hoàn tác cả hai. Chạy tiếp ca nâng cấp và kiểm tra hàng chờ sau khi mở lại.
- **Firebase và Supabase** — Dùng môi trường thử riêng. Thử đọc, sửa và nhận cập nhật ghi chú của A bằng phiên B. Kiểm tra tại dịch vụ lưu trữ, kể cả khi bỏ qua giao diện. Hủy đăng ký cũ khi đổi phiên. Ghi số lần đọc theo cách tính riêng của mỗi dịch vụ.

Nộp bảng kết quả theo mốc cho điện thoại và web, lệnh chạy lại, sơ đồ luồng ghi và một quyết định chọn thư viện dựa trên số liệu thu được. Ẩn nội dung ghi chú và thông tin phiên trong nhật ký.
