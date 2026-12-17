# Nền tảng trình duyệt cho JavaScript

Trình duyệt web hiện đại cung cấp một hệ sinh thái API chuẩn hóa rất phong phú để xây dựng ứng dụng tương tác mà không nhất thiết phải phụ thuộc hoàn toàn vào lớp trừu tượng nặng nề. Học phần này giúp người học làm chủ các năng lực cốt lõi của JavaScript trên trình duyệt, từ thao tác DOM, xử lý sự kiện, biểu mẫu và Web Components đến giao tiếp mạng qua Fetch, lưu trữ cục bộ, hoạt động ngoại tuyến, xử lý đa luồng với Web Workers, đo hiệu năng tương tác và kiểm thử thực tế.

Bạn có thể đi theo một dự án xuyên suốt. Tạo biểu mẫu quản lý công việc, lấy dữ liệu bằng Fetch, lưu bản nháp vào IndexedDB rồi thử tải lại khi mất mạng. Sau khi kiểm tra đồng bộ và độ phản hồi, hãy chọn thêm Web Workers, WebAssembly hoặc đồ họa theo nhu cầu. Với tình huống tìm kiếm, phần Lập trình bất đồng bộ giải thích vì sao phản hồi cũ có thể đến sau, còn ở đây bạn sẽ kiểm tra nội dung thực sự hiển thị trên trang.

Tư duy nền tảng của học phần xoay quanh mô hình thực thi của trình duyệt: luồng chính vừa chạy JavaScript vừa chịu trách nhiệm dựng giao diện, nên mọi thao tác DOM quá dày, xử lý đồng bộ nặng hoặc chờ mạng thiếu kiểm soát đều ảnh hưởng trực tiếp tới trải nghiệm phản hồi. Khi hiểu rõ ranh giới giữa luồng giao diện, luồng nền Worker, bộ nhớ đệm ngoại tuyến và các chuẩn giao tiếp bất đồng bộ, bạn có thể đưa ra lựa chọn kỹ thuật chính xác dù làm việc bằng JavaScript thuần hay dùng chung với các thư viện giao diện hiện đại.

Học phần phù hợp với lập trình viên đã nắm vững cú pháp JavaScript cơ bản và muốn hiểu sâu cách trình duyệt vận hành ứng dụng web trong sản xuất. Hoàn thành học phần, bạn có thể:

- Thao tác DOM, điều phối sự kiện, xác thực biểu mẫu và đóng gói giao diện bằng Web Components chuẩn trình duyệt.
- Tích hợp API từ xa qua Fetch kèm xử lý lỗi, hủy yêu cầu, lưu dữ liệu cục bộ bằng Web Storage/IndexedDB và hỗ trợ ngoại tuyến với Service Worker.
- Tách tác vụ tính toán nặng sang Web Workers để giữ luồng chính phản hồi nhanh.
- Đo lường chỉ số hiệu năng tương tác thực tế và xây dựng kiểm thử tự động cho ứng dụng chạy trên trình duyệt.
