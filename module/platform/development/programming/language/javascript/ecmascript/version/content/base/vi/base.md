# Các phiên bản ECMAScript

Cùng một công việc có thể được viết rất khác trong mã JavaScript cũ và mã hiện đại. Học phần này theo dõi các phiên bản ECMAScript từ những ấn bản đầu đến ES2026, tập trung vào tính năng được thêm, hành vi được sửa và tác động khi chuyển đổi mã. Mỗi thay đổi được gắn với tên phiên bản, năm công bố, ví dụ trước và sau khi chuyển đổi và điều kiện tương thích. ES2026 được đối chiếu với [ECMA-262 ấn bản 17, công bố tháng 6/2026](https://262.ecma-international.org/17.0/).

Bạn sẽ so sánh các cách giải quyết cùng một bài toán qua từng giai đoạn, từ bước chuyển ES5 sang ES2015 tới những bổ sung theo năm sau đó. Chẳng hạn, khi thay chuỗi kiểm tra thuộc tính bằng optional chaining của ES2020, cần kiểm tra lại dữ liệu thiếu, giá trị null và tác dụng phụ của biểu thức. Với API mới, kết quả thử nghiệm trên môi trường đích giúp xác định cách dùng trực tiếp, chuyển đổi cú pháp hoặc bổ sung polyfill phù hợp.

Học phần dành cho người đã có nền tảng JavaScript và muốn đọc mã thuộc nhiều thế hệ hoặc nâng cấp dự án đang sử dụng. Kết quả thực hành là bảng đối chiếu phiên bản, ví dụ mã ở hai phiên bản và các kiểm thử xác nhận hành vi mong muốn. Những mục ESNext được ghi nhận theo trạng thái đã xác minh, kể cả tính năng đã hoàn tất nhưng đang chờ ấn bản sau, để không nhầm chúng với nội dung của một bản ECMAScript đã công bố.
