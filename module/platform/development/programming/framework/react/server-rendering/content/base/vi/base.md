# Kết xuất phía máy chủ trong React

Kết xuất phía máy chủ (Server Rendering) giúp ứng dụng React tạo nội dung giao diện ngay trên server thay vì chờ trình duyệt tải toàn bộ JavaScript mới bắt đầu dựng DOM. Khi kết hợp với streaming, `<Suspense>` và hydration có chọn lọc, người dùng nhìn thấy khung giao diện sớm hơn trong khi trình duyệt từng bước tiếp quản tương tác mà không làm nghẽn trải nghiệm.

Tư duy cốt lõi của chủ đề này là thiết kế ranh giới rõ ràng giữa phần chạy trên máy chủ và phần chạy ở trình duyệt: giữ việc truy vấn dữ liệu, xử lý logic nhạy cảm và các phụ thuộc nặng trong Server Components; chỉ đẩy những thành phần cần trạng thái, hiệu ứng hoặc lắng nghe sự kiện sang Client Components qua chỉ thị `'use client'`; đồng thời xử lý các thao tác cập nhật dữ liệu an toàn từ giao diện bằng Server Functions (`'use server'`).

Chủ đề phù hợp với lập trình viên đã nắm vững React cơ bản (component, props, state, hooks) và muốn hiểu sâu bản chất vận hành đằng sau các framework React full-stack. Sau khi hoàn thành, bạn có thể thiết kế luồng SSR với streaming và Suspense, chẩn đoán lỗi lệch hydration, phân chia hợp lý Server/Client Components và tổ chức cập nhật dữ liệu qua Server Functions một cách an toàn, tối ưu hiệu năng.
