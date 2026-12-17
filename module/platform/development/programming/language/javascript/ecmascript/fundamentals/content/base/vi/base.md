# Nền tảng đặc tả ECMAScript

Vì sao `[NaN].includes(NaN)` trả về `true` còn `[NaN].indexOf(NaN)` trả về `-1`? Hai phương thức nhìn có vẻ giống nhau nhưng dẫn đến hai phép so sánh khác nhau trong ECMA-262. Từ một câu hỏi như vậy, bạn sẽ học cách tìm điều khoản, đọc ký pháp và lần theo từng bước cho đến khi giải thích được kết quả.

Bạn sẽ dùng các đoạn JavaScript ngắn để quan sát thứ tự đánh giá, chuyển kiểu và truy cập thuộc tính. Với mỗi ví dụ, bạn phân biệt quy tắc do ngôn ngữ xác định, hành vi của API quốc tế hóa trong ECMA-402 và phần môi trường thực thi được quyền quyết định.

Khi gặp kết quả bất ngờ, bạn có thể rút gọn ca thử, tìm bằng chứng trong Test262 và ghi lại điều kiện để người khác kiểm tra. Học phần ECMAScript Version dành riêng cho lịch sử và tính năng theo từng phiên bản.
