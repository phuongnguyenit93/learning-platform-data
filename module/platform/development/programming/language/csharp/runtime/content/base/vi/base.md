# Cơ chế thực thi và tối ưu bộ nhớ trong C# Runtime

Hiểu cách mã C# vận hành bên dưới lớp cú pháp giúp lập trình viên lý giải chính xác vì sao cùng một thuật toán có thể chênh lệch lớn về tốc độ và lượng bộ nhớ tiêu thụ. Chủ đề này đi dọc từ quá trình biên dịch sang mã trung gian (IL) và mã máy qua trình biên dịch JIT trên CLR, đến cách CLR bố trí dữ liệu trên stack/heap và điều phối bộ thu gom rác (Garbage Collector).

Thay vì tối ưu theo cảm tính, tư duy nền tảng của học phần là quan sát chi phí thực tế của từng thao tác trong runtime: khi nào một phép ép kiểu gây đóng hộp (boxing) lên heap, khi nào truyền tham trị sao chép dữ liệu thừa, và áp lực cấp phát ảnh hưởng ra sao đến chu kỳ thu gom rác. Từ đó, bạn có thể kiểm soát truy cập bộ nhớ an toàn bằng tham chiếu `ref`, kiểu chỉ nằm trên stack (`ref struct`), cùng các lát cắt bộ nhớ không cấp phát thêm như `Span<T>` và `Memory<T>`.

Nội dung phù hợp với lập trình viên C#/.NET đã quen xây dựng ứng dụng và muốn đào sâu hiệu năng runtime cũng như quản lý bộ nhớ bậc thấp. Sau khi hoàn thành, bạn sẽ đọc hiểu được hành vi cấp phát của mã C#, phát hiện và giảm thiểu chi phí boxing/sao chép, đồng thời áp dụng đúng `ref`, `Span<T>` và `Memory<T>` trong cả luồng xử lý đồng bộ lẫn bất đồng bộ.
