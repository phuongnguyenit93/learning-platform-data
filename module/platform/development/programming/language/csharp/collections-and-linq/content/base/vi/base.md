# Tập hợp dữ liệu và LINQ trong C#

Xử lý dữ liệu hiệu quả trong C# bắt đầu từ hai quyết định song hành: chọn đúng cấu trúc tập hợp (collection) để lưu trữ và thiết kế truy vấn LINQ chính xác để khai thác dữ liệu đó. Từ `List<T>`, `Dictionary<TKey, TValue>`, `HashSet<T>` cho đến các phép lọc, kết nối, nhóm và tổng hợp của LINQ, sự kết hợp hợp lý giúp mã nguồn vừa ngắn gọn theo phong cách khai báo vừa đạt hiệu năng ổn định.

Điểm cốt lõi của học phần là hiểu rõ chuyện gì thực sự diễn ra bên dưới mỗi chuỗi truy vấn. Thay vì coi LINQ như hộp đen, bạn sẽ phân biệt tường minh giữa `IEnumerable<T>` chạy trong bộ nhớ qua delegate với `IQueryable<T>` xây dựng cây biểu thức cho nguồn dữ liệu từ xa, nắm chắc ranh giới giữa thực thi trì hoãn và thực thi tức thì, cũng như kiểm soát số lần duyệt và chi phí tạo kết quả trung gian.

Học phần dành cho lập trình viên C# đã quen cú pháp cơ bản và muốn viết mã xử lý dữ liệu sạch, an toàn và tối ưu hơn trong ứng dụng thực tế. Sau khi hoàn thành, bạn sẽ đạt được:

- Lựa chọn đúng kiểu tập hợp và giao diện trừu tượng phù hợp với đặc thù truy cập và độ phức tạp thuật toán.
- Xây dựng thành thạo truy vấn LINQ để lọc, biến đổi, sắp xếp, kết nối, phân nhóm và tổng hợp dữ liệu.
- Phân biệt rạch ròi `IEnumerable<T>` với `IQueryable<T>` để tránh kéo dư dữ liệu hoặc lỗi dịch truy vấn.
- Kiểm soát thời điểm thực thi, ngăn duyệt lặp nhiều lần và tối ưu chi phí cấp phát bộ nhớ khi xử lý tập dữ liệu lớn.
