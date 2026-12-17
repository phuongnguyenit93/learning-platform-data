# Quản lý bộ nhớ và quyền sở hữu trong C++

Khác với các ngôn ngữ dùng bộ thu gom rác tự động, C++ giao trực tiếp cho lập trình viên quyền kiểm soát thời điểm cấp phát và thu hồi bộ nhớ cũng như các tài nguyên hệ thống khác. Mô-đun này xây dựng tư duy cốt lõi về vòng đời đối tượng và mô hình quyền sở hữu (ownership) trong C++ hiện đại, giúp chương trình vừa đạt hiệu năng cao vừa tránh được rò rỉ bộ nhớ, giải phóng kép hay truy cập vùng nhớ không còn hợp lệ.

Trọng tâm của phương pháp quản lý hiện đại là nguyên lý RAII (Resource Acquisition Is Initialization): mọi tài nguyên đều phải thuộc sở hữu của một đối tượng cụ thể và được tự động giải phóng trong hàm hủy khi đối tượng rời khỏi phạm vi. Trên nền tảng đó, bạn sẽ làm chủ ngữ nghĩa di chuyển (`std::move`, tham chiếu rvalue) để chuyển giao tài nguyên không tốn kém sao chép, đồng thời lựa chọn chính xác giữa `std::unique_ptr`, `std::shared_ptr`, `std::weak_ptr` và các tham chiếu không sở hữu.

Mô-đun phù hợp với lập trình viên đã biết cú pháp C++ cơ bản (hàm, lớp, con trỏ, tham chiếu) và muốn chuyển từ thao tác `new`/`delete` thủ công sang thiết kế tài nguyên an toàn, dễ bảo trì. Sau khi hoàn thành, bạn có thể:

- Phân tích chính xác thời điểm khởi tạo, di chuyển và hủy đối tượng trên stack, heap và trong cấu trúc dữ liệu.
- Thiết kế lớp tuân thủ RAII và biểu diễn rõ ràng quyền sở hữu độc quyền, chia sẻ hoặc chỉ quan sát.
- Nhận diện và dùng công cụ kiểm tra động (như AddressSanitizer, LeakSanitizer) để khoanh vùng rò rỉ bộ nhớ và tham chiếu treo.
