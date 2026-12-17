# Đồng thời & Song song trong Python

Xử lý đồng thời và song song trong Python đòi hỏi phải hiểu đúng bản chất tác vụ và cơ chế vận hành của trình thông dịch trước khi viết mã. Việc chọn sai giữa luồng (`threading`), tiến trình (`multiprocessing`) hay lập trình bất đồng bộ (`asyncio`) không chỉ làm mất hiệu năng mà còn gây ra lỗi tranh chấp dữ liệu, tắc nghẽn tài nguyên hoặc treo ứng dụng khó chẩn đoán.

Module bao quát từ tư duy phân loại tác vụ I/O-bound và CPU-bound dưới tác động của GIL đến thực hành đồng bộ dữ liệu, điều phối hàng đợi producer-consumer, giới hạn mức độ đồng thời, xử lý timeout và hủy tác vụ an toàn. Bên cạnh triển khai chức năng, người học còn nắm cách đo đạc thời gian thực, thông lượng và chi phí điều phối để chứng minh hiệu quả thay vì tối ưu theo cảm tính.

Module phù hợp với:
- Lập trình viên Python đã nắm vững cú pháp nền tảng, hàm và xử lý ngoại lệ, cần xây dựng dịch vụ mạng, crawler hoặc pipeline dữ liệu hiệu năng cao.
- Kỹ sư phần mềm muốn làm chủ `asyncio`, hàng đợi có kiểm soát tải (backpressure), hủy tác vụ sạch sẽ và đa tiến trình an toàn trong môi trường sản xuất.
