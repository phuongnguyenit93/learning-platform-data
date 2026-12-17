Câu 1. Trong bộ công cụ Rust, rustup chủ yếu đảm nhiệm công việc nào?
A. Biên dịch trực tiếp mã nguồn Rust thành binary.
B. Định dạng toàn bộ tệp Rust theo quy tắc chuẩn.
C. Quản lý các toolchain Rust cài trên máy.
D. Quản lý dependency và lệnh build của từng crate.
Đáp án đúng: C

Câu 2. Lệnh cargo check hữu ích nhất trong vòng lặp phát triển vì đặc điểm nào?
A. Xây binary phát hành với tối ưu hóa mức cao.
B. Chạy tất cả test rồi xuất báo cáo độ bao phủ.
C. Tự cập nhật thư viện từ registry trước khi chạy.
D. Kiểm tra kiểu mà không tạo binary hoàn chỉnh.
Đáp án đúng: D

Câu 3. Muốn khai báo dự án dùng Rust Edition 2024, bạn đặt cấu hình ở đâu?
A. Trường edition trong phần package của Cargo.toml.
B. Thuộc tính edition tại tệp Cargo.lock của dự án.
C. Cờ edition trong tệp cấu hình rustfmt.toml.
D. Biến RUST_EDITION trong tệp src/main.rs của crate.
Đáp án đúng: A

Câu 4. Hai crate phụ thuộc nhau dùng các Rust Edition khác nhau có thể hoạt động thế nào?
A. Mỗi crate được biên dịch theo edition nó khai báo.
B. Crate gốc buộc mọi dependency dùng cùng edition.
C. Cargo tự chuyển toàn bộ dependency sang edition mới.
D. Chương trình chỉ liên kết các crate cùng edition.
Đáp án đúng: A

Câu 5. Lệnh nào thường dùng để định dạng mã nguồn của crate theo rustfmt?
A. cargo doc áp dụng chuẩn trình bày mã Rust.
B. cargo fmt áp dụng chuẩn trình bày mã Rust.
C. cargo fix áp dụng chuẩn trình bày mã Rust.
D. cargo check áp dụng chuẩn trình bày mã Rust.
Đáp án đúng: B

Câu 6. Trong Rust Edition 2024, khối khai báo hàm ngoại qua FFI dùng cú pháp nào?
A. Khai báo const extern cho toàn bộ khối FFI.
B. Khai báo async extern cho toàn bộ khối FFI.
C. Khai báo static extern cho toàn bộ khối FFI.
D. Dùng unsafe extern cho toàn bộ khối FFI.
Đáp án đúng: D

Câu 7. Với let x = 5 trong Rust, vì sao gán lại x = 7 không hợp lệ?
A. Binding let chỉ có thể chứa giá trị được copy.
B. Rust không cho gán lại biến đã suy luận kiểu dữ liệu.
C. Binding x không mutable nếu thiếu từ khóa mut.
D. Giá trị kiểu số nguyên mặc định là một hằng số.
Đáp án đúng: C

Câu 8. Điểm quan trọng của shadowing qua let x = ... lần nữa là gì?
A. Tạo binding mới, có thể mang kiểu khác binding cũ.
B. Thay quyền sở hữu của binding cũ cho mọi closure.
C. Thay đổi giá trị tại binding cũ mà giữ nguyên kiểu.
D. Biến binding cũ thành mutable trong cùng một scope.
Đáp án đúng: A

Câu 9. Cách truy cập phần tử đầu tiên của tuple (10, "hi") là gì?
A. Dùng cú pháp [0] để lấy phần tử vị trí đầu.
B. Dùng phương thức get(0) cho mọi kiểu tuple.
C. Dùng hậu tố .0 để lấy phần tử vị trí đầu.
D. Dùng hậu tố .1 để lấy phần tử vị trí đầu.
Đáp án đúng: C

Câu 10. Trong Rust, kiểu đơn vị () dùng để biểu diễn điều gì trong kết quả trả về của hàm?
A. Một kiểu never cho hàm không bao giờ trả về.
B. Một container trống có thể thêm phần tử sau.
C. Một giá trị duy nhất khi không có dữ liệu kết quả.
D. Một giá trị null có thể so sánh với None.
Đáp án đúng: C

Câu 11. Trong Rust, vì sao kiểu usize thường được sử dụng cho chỉ số phần tử và kích thước container?
A. Chỉ số và kích thước phụ thuộc kiến trúc máy.
B. Số thực chính xác tới kích thước con trỏ.
C. Số nguyên có dấu luôn rộng đúng 64 bit.
D. Mã ký tự Unicode lưu bằng một byte cố định.
Đáp án đúng: A

Câu 12. Kiểu char của Rust đại diện cho phần tử Unicode theo mô hình nào?
A. Một cụm ký tự hiển thị gồm nhiều code point.
B. Một giá trị vô hướng Unicode hợp lệ.
C. Một chuỗi Unicode có độ dài đúng một byte.
D. Một byte mã hóa bất kỳ trong UTF-8.
Đáp án đúng: B

Câu 13. Khi so sánh String và &str, đặc điểm nào đúng với String?
A. String là tập hợp char có thể truy cập bằng index.
B. String sở hữu bộ đệm văn bản có thể mở rộng.
C. String chỉ là view mượn từ bộ đệm ở nơi khác.
D. String bắt buộc là literal lưu ở vùng tĩnh.
Đáp án đúng: B

Câu 14. Vì sao không thể truy cập ký tự thứ hai của String bằng s[1]?
A. UTF-8 có độ dài biến thiên nên không index như thế.
B. Rust cấm mọi phép đọc chuỗi thông qua slice.
C. Mọi String được lưu dưới dạng danh sách char.
D. Rust chỉ hỗ trợ cú pháp index cho kiểu tuple.
Đáp án đúng: A

Câu 15. Sau khi gán let b = a với a là String, trạng thái sử dụng a ra sao?
A. a tiếp tục sở hữu dữ liệu, b chỉ là bản mượn.
B. Hai biến cùng sở hữu một buffer và tự giải phóng.
C. Rust ngầm clone toàn bộ ký tự từ a sang b.
D. Sở hữu chuyển sang b, a không còn dùng được.
Đáp án đúng: D

Câu 16. Khi gán một biến i32 cho biến i32 khác, thao tác thường có đặc điểm nào?
A. Giá trị được copy nên biến nguồn vẫn dùng được.
B. Hai biến cùng quản lý một cấp phát trên heap.
C. Quyền sở hữu bị move và biến nguồn mất hiệu lực.
D. Biến đích tự mượn bất biến từ biến nguồn.
Đáp án đúng: A

Câu 17. Khi gọi s.clone() với String, kết quả khác việc move thông thường ra sao?
A. Chỉ tạo một tham chiếu mượn tới buffer hiện tại.
B. Sao chép nội dung thành dữ liệu sở hữu mới.
C. Chuyển quyền sở hữu mà không tạo bản dữ liệu mới.
D. Tạo hai chủ sở hữu cùng giải phóng một bộ đệm.
Đáp án đúng: B

Câu 18. Nếu hàm nhận tham số kiểu String theo giá trị, gọi hàm với biến s thường có hệ quả gì?
A. Hàm chỉ nhận pointer thô và bỏ qua lifetime.
B. Rust tự tạo một bản clone của s khi truyền vào.
C. Quyền sở hữu s được move vào tham số của hàm.
D. Tham số chỉ mượn s và không thay quyền sở hữu.
Đáp án đúng: C

Câu 19. Khi muốn caller tiếp tục sở hữu String sau khi helper xử lý, cách thiết kế nào hợp lý?
A. Nhận String theo giá trị rồi không trả dữ liệu ra.
B. Nhận Box<String> rồi hủy box ngay trong helper.
C. Nhận String bằng move và gọi drop trong helper.
D. Nhận &str nếu helper không cần sở hữu dữ liệu.
Đáp án đúng: D

Câu 20. Tham số kiểu &T trong hàm Rust chủ yếu cho phép hành vi nào?
A. Chuyển quyền sở hữu hoàn toàn sang hàm nhận.
B. Chỉnh sửa giá trị qua tham chiếu mượn độc quyền.
C. Giải phóng giá trị được trỏ tới khi hàm thoát.
D. Đọc giá trị qua tham chiếu mượn bất biến.
Đáp án đúng: D

Câu 21. Tham số &mut T yêu cầu điều kiện nào khi một hàm mượn dữ liệu từ caller trong Rust?
A. Tự biến toàn bộ biến nguồn thành giá trị Copy.
B. Giữ quyền sở hữu vĩnh viễn sau khi hàm kết thúc.
C. Cần quyền truy cập mutable độc quyền trong lúc mượn.
D. Cho phép vô số tham chiếu mutable hoạt động đồng thời.
Đáp án đúng: C

Câu 22. Khi một &mut T đang còn được dùng, vì sao không thể đồng thời dùng &T tới cùng dữ liệu?
A. Quy tắc mượn ngăn đọc và sửa chồng lấn.
B. Kiểu T bị chuyển thành kiểu chỉ ghi sau khi mượn.
C. &T chỉ được phép tồn tại khi T nằm trên heap.
D. Rust không cho tạo bất kỳ tham chiếu nào tới struct.
Đáp án đúng: A

Câu 23. Một hàm nhận &str thay cho &String thường thuận tiện vì lý do nào?
A. Chỉ chấp nhận String sở hữu đầy đủ bộ đệm.
B. Dùng được cho string slice và String qua coercion.
C. Cho phép trực tiếp thay đổi ký tự của chuỗi nguồn.
D. Tự động chuyển tham chiếu thành String sở hữu.
Đáp án đúng: B

Câu 24. Về lifetime annotation trong hàm trả tham chiếu, phát biểu nào đúng?
A. Mô tả quan hệ thời gian sống, không kéo dài dữ liệu.
B. Tạo tham chiếu mới sở hữu dữ liệu độc lập với input.
C. Tắt kiểm tra borrow khi lifetime đã được khai báo.
D. Ép compiler giữ dữ liệu nguồn tồn tại tới cuối chương trình.
Đáp án đúng: A

Câu 25. Một hàm trả &str tham chiếu tới String cục bộ được tạo trong hàm sẽ gặp vấn đề gì?
A. Trả tham chiếu buộc runtime tự clone dữ liệu.
B. String cục bộ được chuyển thành static tự động.
C. Rust tự kéo dài stack frame đến cuối caller.
D. Tham chiếu trỏ tới vùng dữ liệu đã bị hủy.
Đáp án đúng: D

Câu 26. Trong struct lưu tham chiếu tới dữ liệu bên ngoài, lifetime parameter dùng để làm gì?
A. Cho phép hủy nguồn trước khi struct được sử dụng.
B. Bảo đảm struct tự sở hữu mọi dữ liệu được tham chiếu.
C. Chuyển tham chiếu thành con trỏ thô không kiểm tra.
D. Ràng buộc thời gian sống của tham chiếu và struct.
Đáp án đúng: D

Câu 27. Với &str tạo từ string literal, lifetime phổ biến của dữ liệu nguồn là gì?
A. Literal có thể tồn tại suốt chương trình.
B. Dữ liệu literal chỉ tồn tại khi có String sở hữu.
C. Dữ liệu literal bị giải phóng sau lần mượn đầu.
D. Dữ liệu literal chỉ sống đến cuối câu lệnh hiện tại.
Đáp án đúng: A

Câu 28. Khi một giá trị sở hữu ra khỏi scope bình thường, Rust xử lý việc dọn dẹp ra sao?
A. Luôn chuyển tài nguyên về scope chứa nó trước.
B. Gọi Drop và giải phóng tài nguyên khi cần.
C. Chỉ hủy giá trị khi có lời gọi free trực tiếp.
D. Giữ mọi bộ nhớ tới khi garbage collector chạy.
Đáp án đúng: B

Câu 29. Khi muốn lưu một giá trị với quyền sở hữu đơn trên heap, kiểu nào thường phù hợp?
A. Cell<T> luôn lưu mọi giá trị trên heap.
B. Option<T> luôn cấp phát giá trị trên heap.
C. Box<T> sở hữu giá trị được cấp phát trên heap.
D. &T sở hữu giá trị được cấp phát trên heap.
Đáp án đúng: C

Câu 30. Enum có variant chứa dữ liệu hữu ích nhất khi mô hình hóa điều gì?
A. Các object chỉ kế thừa từ một lớp cơ sở.
B. Một danh sách giá trị chỉ thêm được ở thời gian chạy.
C. Nhiều field luôn tồn tại cùng lúc trong mọi trạng thái.
D. Các trạng thái loại trừ nhau với payload tương ứng.
Đáp án đúng: D

Câu 31. Với match trên enum không có wildcard, Rust yêu cầu điều gì?
A. Chỉ cần nhánh cho variant được tạo đầu tiên.
B. Các variant còn lại tự chuyển về giá trị None.
C. Mọi variant có thể xảy ra được xử lý đầy đủ.
D. Các variant còn lại được bỏ qua mà không báo lỗi.
Đáp án đúng: C

Câu 32. Khi chỉ quan tâm Some(value) và không cần xử lý chi tiết None, cú pháp nào gọn nhất?
A. Dùng match mà bỏ hoàn toàn nhánh None.
B. Dùng if let Some(value) để khớp một mẫu.
C. Dùng as_ref để biến mọi Option thành Some.
D. Dùng unwrap rồi kiểm tra lại bằng câu lệnh if.
Đáp án đúng: B

Câu 33. Trong Rust, Option<T> được dùng để mô hình hóa dữ liệu có thể thiếu bằng cách nào?
A. Có thành công Ok(T) hoặc lỗi qua Err(E).
B. Có hai giá trị T đồng thời hoặc giá trị rỗng.
C. Có giá trị Some(T) hoặc vắng mặt qua None.
D. Có giá trị T hoặc lỗi panic khi truy cập.
Đáp án đúng: C

Câu 34. Khi áp dụng toán tử dấu hỏi cho Option trong hàm trả Option, hành vi với None là gì?
A. Kích hoạt panic rồi in traceback ra stderr.
B. Trả None sớm khỏi hàm đang thực thi.
C. Biến None thành Result::Err rồi tiếp tục.
D. Tạo giá trị mặc định T và chạy tiếp hàm.
Đáp án đúng: B

Câu 35. Trong Rust, Result<T,E> phù hợp nhất để mô hình hóa trạng thái thực thi nào?
A. Một bộ đệm bắt buộc khởi tạo ở heap.
B. Giá trị có Some(T) hoặc không có dữ liệu.
C. Một object có tất cả lỗi và dữ liệu cùng lúc.
D. Kết quả thành công Ok(T) hoặc lỗi Err(E).
Đáp án đúng: D

Câu 36. Trong hàm trả Result, toán tử dấu hỏi xử lý giá trị Err như thế nào?
A. Trả Err sớm, chuyển loại lỗi khi trait cho phép.
B. Bỏ qua lỗi và tiếp tục với giá trị mặc định T.
C. Tự ghi lỗi ra console rồi trả kết quả Ok.
D. Luôn panic tại đúng dòng xuất hiện dấu hỏi.
Đáp án đúng: A

Câu 37. Tại sao dùng unwrap trên Result hoặc Option cần cân nhắc khi xử lý input ngoài?
A. unwrap luôn im lặng bỏ qua dữ liệu thiếu và tiếp tục.
B. unwrap tự retry hàm tạo dữ liệu khi gặp lỗi.
C. Với Err hoặc None, unwrap có thể panic.
D. unwrap chỉ hoạt động trong code compile ở debug.
Đáp án đúng: C

Câu 38. Muốn biến lỗi kiểu E1 thành E2 trước khi trả Result, phương thức nào thường phù hợp?
A. unwrap_or chuyển đổi lỗi sang cùng kiểu E2.
B. flatten chuyển đổi E1 thành kiểu E2 bất kỳ.
C. map chuyển đổi nhánh lỗi mà giữ lại Err.
D. map_err đổi nhánh lỗi và giữ nguyên Ok.
Đáp án đúng: D

Câu 39. Vec<T> khác array [T; N] trong việc quản lý số phần tử ở thời điểm chạy như thế nào?
A. Vec chỉ được phép chứa các tham chiếu bất biến.
B. Vec có thể thay đổi độ dài lúc chạy.
C. Array luôn được cấp phát động trên heap.
D. Array luôn có kích thước thay đổi lúc chạy.
Đáp án đúng: B

Câu 40. Nếu đang giữ tham chiếu vào phần tử của Vec rồi muốn push làm thay đổi Vec, vì sao borrow checker có thể từ chối?
A. push cần mượn mutable khi mượn đọc còn dùng.
B. Mỗi phần tử trong Vec mặc định có lifetime static.
C. Rust tự copy Vec thành một container mới khi push.
D. push luôn chạy an toàn vì Vec không bao giờ cấp phát lại.
Đáp án đúng: A

Câu 41. Khi insert vào HashMap<String, i32> bằng một String đang sở hữu, điều gì thường xảy ra?
A. Key chỉ được lưu thành raw pointer không sở hữu.
B. String key bị move vào map theo lời gọi insert.
C. Map tự mượn key mà không gắn thời gian sống.
D. Map luôn clone key trước khi thực thi insert.
Đáp án đúng: B

Câu 42. Khi cần cập nhật bộ đếm trong HashMap dù key chưa tồn tại, API nào thường dùng?
A. keys kết hợp nth để thay giá trị bị thiếu.
B. get chỉ trả mutable reference cho mọi key thiếu.
C. remove kết hợp unwrap để tạo key mới mặc định.
D. entry cùng or_insert tạo value khi key thiếu.
Đáp án đúng: D

Câu 43. Sự khác biệt cơ bản giữa iter và iter_mut trên Vec<T> là gì?
A. iter mượn bất biến, iter_mut mượn mutable.
B. iter mượn mutable, iter_mut mượn bất biến.
C. iter move dữ liệu, iter_mut luôn clone dữ liệu.
D. iter chỉ xử lý index, iter_mut chỉ xử lý key.
Đáp án đúng: A

Câu 44. Khi gọi into_iter trên một Vec sở hữu, điều gì xảy ra theo mặc định?
A. Iterator tạo bản clone của mỗi phần tử trong Vec.
B. Iterator chỉ đọc các tham chiếu &T không sở hữu.
C. Iterator lấy quyền sở hữu các phần tử của Vec.
D. Iterator trả các chỉ số usize thay vì phần tử.
Đáp án đúng: C

Câu 45. Vì sao gọi map trên Iterator rồi không consume iterator có thể chưa chạy phép biến đổi?
A. map buộc chạy hết dữ liệu tại thời điểm tạo.
B. Adapter map thường lazy tới khi có consumer.
C. map không thể kết hợp với bất kỳ iterator khác.
D. Iterator chỉ được phép chạy trong câu lệnh for.
Đáp án đúng: B

Câu 46. Để thu các giá trị từ một Iterator thành Vec<T>, phương thức nào thường dùng?
A. collect với kiểu kết quả Vec<T> được chỉ định.
B. filter với kiểu kết quả Vec<T> được chỉ định.
C. enumerate với kiểu kết quả Vec<T> được chỉ định.
D. inspect với kiểu kết quả Vec<T> được chỉ định.
Đáp án đúng: A

Câu 47. Khi muốn duyệt Vec mà vẫn dùng nó sau vòng lặp, cách viết nào tránh move các phần tử?
A. Gọi vec.into_iter để giữ nguyên quyền sở hữu.
B. Gọi vec.drain để giữ nguyên toàn bộ phần tử.
C. Lặp qua vec để chuyển từng phần tử ra ngoài.
D. Lặp qua &vec để mượn các phần tử bất biến.
Đáp án đúng: D

Câu 48. Trong Rust, trait chủ yếu mô tả thành phần nào của một kiểu dữ liệu?
A. Một macro tự sinh đầy đủ logic quản lý sở hữu.
B. Một class cha chứa field có thể được kế thừa.
C. Trait mô tả hành vi mà các kiểu có thể triển khai.
D. Sơ đồ bộ nhớ bắt buộc giống nhau của mọi struct.
Đáp án đúng: C

Câu 49. Một hàm generic muốn gọi phương thức display của T có thể diễn tả yêu cầu bằng gì?
A. Khai báo T là Sized để tự có phương thức display.
B. Trait bound T: Display cho kiểu tham số tương ứng.
C. Khai báo T là Copy để tự có phương thức display.
D. Lifetime bound T: 'static cho mọi phương thức hiển thị.
Đáp án đúng: B

Câu 50. Khi thêm #[derive(Debug)] cho struct có field hỗ trợ Debug, tác dụng chính là gì?
A. Sinh triển khai Clone để nhân bản object khi move.
B. Sinh triển khai Display để dùng định dạng {}.
C. Sinh triển khai Default để tự điền mọi field.
D. Sinh triển khai Debug để dùng định dạng {:?}.
Đáp án đúng: D

Câu 51. Để loại bỏ trạng thái không hợp lệ giữa Loading, Ready(data), Failed(error), cách thiết kế nào phù hợp?
A. Dùng một vector chứa cả data lẫn error tạm thời.
B. Dùng enum với payload riêng cho từng trạng thái.
C. Dùng struct có mọi field là Option không ràng buộc.
D. Dùng ba bool độc lập biểu thị trạng thái hiện tại.
Đáp án đúng: B

Câu 52. Khi cần biên dịch và chạy các bài unit test của một crate, lệnh Cargo nào phù hợp?
A. cargo doc thực thi bộ kiểm thử của crate.
B. cargo check thực thi bộ kiểm thử của crate.
C. cargo test thực thi bộ kiểm thử của crate.
D. cargo fmt thực thi bộ kiểm thử của crate.
Đáp án đúng: C
