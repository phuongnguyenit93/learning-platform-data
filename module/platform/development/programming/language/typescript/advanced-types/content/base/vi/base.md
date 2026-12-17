# Kiểu nâng cao trong TypeScript (TypeScript Advanced Types)

Kiểu nâng cao trong TypeScript tập trung vào tư duy lập trình ở tầng kiểu (type-level programming) để biểu diễn chính xác các ràng buộc dữ liệu và hợp đồng API ngay tại thời điểm biên dịch. Thay vì viết trùng lặp nhiều định nghĩa kiểu thủ công, người học tận dụng các phép biến đổi kiểu kết hợp với suy luận tự động để mã nguồn vừa chặt chẽ vừa dễ mở rộng.

Phạm vi của module đi từ các toán tử suy dẫn (`keyof`, `typeof`, indexed access) và generic có ràng buộc đến những công cụ biểu diễn mạnh như kiểu ánh xạ (mapped types), kiểu có điều kiện (conditional types), từ khóa `infer` và kiểu chuỗi mẫu (template literal types). Bên cạnh kỹ thuật xây dựng kiểu, module còn chú trọng cách thiết kế API dễ dùng cho người gọi, viết kiểm thử cấp độ kiểu để phòng ngừa hồi quy và đánh giá tác động của kiểu phức tạp đến tốc độ kiểm tra kiểu của trình biên dịch.

Module phù hợp với lập trình viên đã quen với TypeScript cơ bản (interface, union, narrowing và generic đơn giản) và đang thiết kế thư viện, SDK hoặc kiến trúc frontend/backend quy mô lớn. Sau khi hoàn thành, bạn có thể tạo ra các API an toàn kiểu cao, tự tin đọc và viết các utility type phức tạp, kiểm chứng chính xác hành vi biến đổi kiểu và giữ cho quá trình biên dịch của dự án luôn nhanh và ổn định.
