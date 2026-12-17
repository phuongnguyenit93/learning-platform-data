# Đồng thời và song song trong C++

Trong phát triển phần mềm hiện đại, lập trình đồng thời (*concurrency*) giúp tổ chức nhiều luồng công việc đan xen hợp lý, còn xử lý song song (*parallelism*) tận dụng nhiều nhân CPU để tăng thông lượng tính toán. Module này trang bị bức tranh toàn diện để thiết kế, điều phối và kiểm soát công việc đa luồng trong C++ thông qua luồng (`std::thread`, `std::jthread`), khóa loại trừ tương hỗ (`mutex`), biến điều kiện (`condition_variable`), cơ chế tác vụ bất đồng bộ (`future`, `promise`, `async`), thuật toán song song và các phép toán nguyên tử (`std::atomic`).

Thay vì chỉ dừng ở mức gọi API hoặc đặt khóa theo cảm tính, tư duy cốt lõi của module xoay quanh mô hình bộ nhớ C++ (*memory model*). Bằng cách nắm vững khái niệm vị trí bộ nhớ, quan hệ *happens-before* và các mức *memory order*, người học có thể lý giải chính xác vì sao xảy ra tranh chấp dữ liệu (*data race*), phân tích điều kiện dẫn đến bế tắc (*deadlock*), đồng thời hiểu chi phí thực tế của đồng bộ hóa như tranh chấp khóa hay hiện tượng *false sharing* trên bộ nhớ đệm.

Module phù hợp với lập trình viên C++ đã vững cú pháp cơ bản, quản lý vòng đời đối tượng theo RAII và muốn xây dựng hệ thống đa luồng tin cậy, hiệu năng cao. Sau khi hoàn thành, bạn có thể:

- Tổ chức luồng và tác vụ bất đồng bộ rõ ràng, an toàn khi có ngoại lệ và kết thúc vòng đời đúng cách.
- Áp dụng mô hình bộ nhớ để phát hiện tranh chấp dữ liệu, loại bỏ bế tắc và suy luận tính khả kiến giữa các luồng.
- Đánh giá chi phí đồng bộ để lựa chọn hợp lý giữa khóa, điều phối sự kiện, phép toán nguyên tử hoặc giảm chia sẻ trạng thái.
