# Bên trong trình biên dịch TypeScript

Khi bạn sửa một tham số, vì sao trình soạn thảo gạch chân một lời gọi ở tệp khác? Một thay đổi chỉ nằm trong thân hàm có khiến cả dự án phải kiểm tra lại? Để trả lời, bạn sẽ lần theo một dự án nhỏ từ lúc đọc mã nguồn đến lúc nhận chẩn đoán, JavaScript và tệp khai báo `.d.ts`.

Trên cùng một ví dụ, bạn quan sát scanner tách token, parser dựng cây cú pháp và binder liên kết các khai báo với ký hiệu. Sau đó bạn truy vấn kiểu tại từng vị trí, tìm nhánh kiểm tra phát sinh lỗi và xem emitter giữ lại những gì. Khi thay đổi một tệp, bạn so sánh lần biên dịch sạch với lần cập nhật tăng dần và kết quả từ Language Service.

Các bài dùng Compiler API bằng JavaScript sẽ ghi rõ môi trường TypeScript 6.0. Khi đối chiếu với trình biên dịch native 7.0, bạn kiểm tra lại mã nguồn và công cụ của đúng phiên bản. Cách làm này giúp phân biệt hành vi có thể kiểm chứng qua đầu ra với chi tiết triển khai có thể thay đổi.
