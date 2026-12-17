# Thư viện chuẩn Python cho tự động hóa và xử lý dữ liệu

Python nổi tiếng với triết lý tích hợp sẵn công cụ mạnh mẽ ngay trong bộ cài đặt chuẩn. Thay vì phải cài thêm hàng loạt gói bên ngoài cho những nhu cầu phổ biến, lập trình viên có thể tận dụng trực tiếp thư viện chuẩn để xử lý văn bản, thời gian, tệp tin, luồng dữ liệu, định dạng trao đổi cũng như điều phối dòng lệnh, nhật ký, tiến trình con và giao tiếp mạng trong các quy trình tự động hóa.

Tư duy cốt lõi của học phần là sử dụng đúng công cụ chuẩn cho từng bài toán hệ thống nhằm tạo ra mã nguồn gọn nhẹ, ít phụ thuộc và bền vững giữa các môi trường triển khai. Việc thay thế nối chuỗi đường dẫn thủ công bằng `pathlib`, dùng `datetime` kèm múi giờ `zoneinfo`, ghi nhận vận hành qua `logging` hay gọi lệnh ngoài an toàn bằng `subprocess` giúp kịch bản dễ bảo trì, ít lỗi ngầm và sẵn sàng chạy tự động lâu dài.

Học phần phù hợp với người đã nắm cú pháp Python cơ bản và muốn xây dựng công cụ dòng lệnh, kịch bản tự động hóa hoặc xử lý dữ liệu tin cậy. Sau khi hoàn thành, bạn có thể:

- Trích xuất, chuẩn hóa văn bản với `re` và xử lý ngày giờ đa múi giờ bằng `datetime` và `zoneinfo`.
- Thao tác tệp, đường dẫn, luồng nhập xuất và các định dạng trao đổi JSON, CSV an toàn.
- Thiết kế công cụ dòng lệnh chuẩn mực với `argparse` và cấu hình hệ thống ghi nhật ký `logging`.
- Điều phối tiến trình con qua `subprocess` và thực hiện giao tiếp mạng cơ bản bằng thư viện chuẩn.
