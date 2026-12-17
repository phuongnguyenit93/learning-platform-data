# Cách Python thực thi chương trình

Khi một dịch vụ Python chậm dần hoặc giữ ngày càng nhiều bộ nhớ, bạn cần biết thời gian và tài nguyên đang được dùng ở đâu. Module này dành cho người đã viết ứng dụng Python và muốn tìm nguyên nhân bằng số liệu. Bạn sẽ theo dõi cách CPython biên dịch mã nguồn, thực thi bytecode, quản lý tham chiếu và điều phối luồng.

Bạn sẽ dùng profiler và tracemalloc để tìm đoạn mã tốn thời gian, quan sát vòng đời đối tượng và đo lại sau khi sửa. Với một phép tính cụ thể, bạn sẽ so sánh chi phí gọi qua ranh giới ngôn ngữ với phần thời gian tiết kiệm được khi chuyển sang C hoặc C++.

Bài thực hành về free-threading giúp bạn kiểm tra trạng thái GIL, phát hiện tranh chấp dữ liệu và đo thông lượng để quyết định có nên chuyển đổi. Hai bài tự chọn giúp bạn đánh giá thêm khả năng tương thích và tăng tốc. Bạn có thể đối chiếu hành vi trên CPython và PyPy hoặc tạo phần mở rộng Rust bằng PyO3 và maturin. Mỗi thử nghiệm cần có kết quả tham chiếu bằng Python, dữ liệu đo và điều kiện để người khác chạy lại.
