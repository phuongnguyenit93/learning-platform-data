# Mẫu JavaScript cho công việc thực tế

JavaScript Recipes là thư viện các mẫu JavaScript thuần để giải quyết những việc thường gặp khi xây dựng ứng dụng. Bạn có thể bắt đầu từ một nhu cầu cụ thể như làm sạch danh sách, định dạng ngày giờ, giới hạn số yêu cầu chạy cùng lúc, giữ bản nháp biểu mẫu hoặc xuất dữ liệu thành tệp. Học phần phù hợp với người đã biết hàm, mảng, đối tượng và Promise, muốn ghép kiến thức đó thành giải pháp có thể dùng lại.

Mỗi mẫu nêu rõ đầu vào, kết quả quan sát được, môi trường chạy, tình huống biên và cách kiểm chứng. Ví dụ dưới đây bỏ khoảng trắng ở hai đầu mỗi tên, loại mục rỗng và giữ lần xuất hiện đầu tiên của mỗi tên.

```javascript
const names = ["  Mai ", "Mai", "", "An"]
const cleaned = [...new Set(names.map(name => name.trim()).filter(Boolean))]

console.log(cleaned)
// ["Mai", "An"]
```

Kết quả này giữ nguyên chữ hoa, chữ thường của tên và không sửa mảng ban đầu. Với mảng rỗng, đầu ra cũng là mảng rỗng. Với mẫu tìm kiếm bất đồng bộ, bạn có thể cố tình cho phản hồi cũ đến muộn để kiểm tra kết quả đang hiển thị. Với biểu mẫu ngoại tuyến, bạn thử tải lại trang sau khi mất kết nối để kiểm tra bản nháp đã lưu. Khi điều chỉnh mẫu cho dự án, bạn kiểm tra lại giả định về dữ liệu, tác động phụ, khả năng hỗ trợ của môi trường và cách dọn tài nguyên.
