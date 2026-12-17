# TypeScript cốt lõi

TypeScript bổ sung hệ thống kiểu tĩnh lên trên JavaScript để biến những giả định ngầm về dữ liệu thành hợp đồng rõ ràng ngay trong mã nguồn. Thay vì chờ đến khi chương trình chạy mới phát hiện lỗi sai kiểu hay truy cập nhầm thuộc tính `undefined`, bạn có thể mô hình hóa trực tiếp cấu trúc dữ liệu và hành vi qua kiểu cơ bản, hàm, lớp, `interface`, kiểu hợp (union) và generic.

Tư duy trọng tâm của học phần là để hệ thống kiểu phục vụ thiết kế phần mềm một cách tự nhiên: tận dụng suy luận kiểu (type inference) để tránh viết chú thích thừa, đồng thời dùng phân tích luồng điều khiển (control flow narrowing) để thu hẹp kiểu chính xác qua từng nhánh điều kiện. Ví dụ, một hàm trả về `void` vẫn có thể bỏ sót một nhánh `switch` khi bật `strict`. Với một union có trường phân biệt, bạn có thể đặt `state satisfies never` ở nhánh `default` để trình biên dịch báo lỗi nếu còn trạng thái chưa xử lý.

Trước khi học, hãy thử đọc JSON, lọc một mảng đối tượng và xử lý một Promise bị từ chối. Nếu còn vướng, bạn có thể ôn các chương về hàm, mảng, đối tượng và Promise trong JavaScript cốt lõi. Sau khi hoàn thành, bạn sẽ nắm được:

- Mô hình hóa thực thể và hành vi bằng kiểu cơ bản, `interface`, `type alias`, hàm và `class`.
- Biểu diễn dữ liệu đa trạng thái bằng union types, discriminated union và thu hẹp kiểu an toàn theo luồng điều khiển.
- Kiểm soát tính tái sử dụng qua generic và các ràng buộc kiểu mà vẫn giữ kiểm tra tĩnh chặt chẽ.
- Cấu hình và khai thác bộ kiểm tra kiểu nghiêm ngặt để phát hiện lỗi sớm trước khi mã đi vào vận hành.
