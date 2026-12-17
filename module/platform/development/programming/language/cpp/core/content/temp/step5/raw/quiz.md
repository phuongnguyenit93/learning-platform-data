Một dự án có hai tệp .cpp cùng dùng hàm tính thuế; nên tổ chức khai báo và định nghĩa thế nào để biên dịch riêng rồi liên kết?
A. Chỉ khai báo hàm trong main mà không có header chung
B. Định nghĩa hàm thường trong header ở mọi nơi include
C. Khai báo hàm trong header và định nghĩa ở một tệp .cpp
D. Đặt cùng một định nghĩa hàm ở cả hai tệp .cpp
Đáp án đúng: C

Header khai báo biến đếm toàn cục và được include bởi nhiều tệp .cpp, gây lỗi multiple definition; cần sửa thế nào?
A. Dùng extern ở header, định nghĩa biến tại một tệp .cpp
B. Dùng static trong header để mọi tệp chia sẻ một biến
C. Dùng auto trong header để liên kết tự gộp định nghĩa
D. Dùng volatile trong header để ngăn định nghĩa trùng
Đáp án đúng: A

Một lời gọi hàm đã qua bước biên dịch nhưng linker báo undefined reference; hướng kiểm tra nào trực tiếp nhất?
A. Bỏ include guard để compiler thấy lại khai báo hàm
B. Kiểm tra object chứa định nghĩa có được liên kết
C. Thêm dấu ngoặc quanh lời gọi để đổi overload
D. Đổi mọi biến cục bộ trong hàm gọi thành static
Đáp án đúng: B

Cùng một header được include nhiều lần trong một translation unit, gây khai báo lại kiểu dữ liệu; biện pháp nào phù hợp?
A. Dùng namespace ẩn để bỏ qua lần include sau
B. Dùng extern cho mọi kiểu dữ liệu khai báo trong header
C. Dùng static cho từng câu lệnh include của header
D. Dùng include guard hoặc #pragma once cho header
Đáp án đúng: D

Một hàm trợ giúp chỉ dùng trong một tệp .cpp, không nên công khai symbol cho các tệp khác; nên chọn gì?
A. Đánh dấu hàm extern rồi include ở các tệp khác
B. Đặt hàm trong unnamed namespace của tệp nguồn
C. Định nghĩa hàm trong header mà không có inline
D. Đặt hàm trong namespace có tên ở public header
Đáp án đúng: B

Một hàm ngắn được định nghĩa trong header và include bởi nhiều tệp .cpp; làm sao tránh vi phạm quy tắc một định nghĩa?
A. Định nghĩa hàm inline trong header theo đúng quy tắc ODR
B. Thêm static vào mọi lời gọi hàm ở các tệp nguồn
C. Chỉ thay include bằng forward declaration ở main
D. Thêm extern vào định nghĩa hàm thường trong header
Đáp án đúng: A

Một dự án C++ có nhiều source và thư viện ngoài; thao tác nào thường thuộc giai đoạn liên kết, không phải biên dịch từng tệp?
A. Kiểm tra cú pháp từng biểu thức trong file nguồn C++
B. Ghép object file và phân giải các symbol tham chiếu
C. Phân tích template và tạo mã tại translation unit
D. Mở rộng các chỉ thị #include thành nội dung header
Đáp án đúng: B

Hai thư viện có cùng tên lớp Logger và gây mơ hồ trong mã sử dụng; cơ chế ngôn ngữ nào phù hợp để phân biệt?
A. Khai báo lại cả hai lớp trong một anonymous namespace
B. Gắn từ khóa mutable vào các đối tượng Logger
C. Đặt Logger vào các namespace riêng rồi dùng tên đầy đủ
D. Đổi mọi biến dùng lớp thành con trỏ void không kiểu
Đáp án đúng: C

Một vòng lặp dùng int i so sánh với vector.size() và xuất hiện cảnh báo signed/unsigned; cách xử lý nào phù hợp?
A. Ép size() sang signed char để tránh cảnh báo kiểu
B. Dùng toán tử bitwise thay cho phép so sánh dấu
C. Dùng kiểu chỉ số tương thích với size_t và kiểm giới hạn
D. Đổi i sang float để nhận mọi giá trị số lượng
Đáp án đúng: C

Biểu thức int x{3.5} trong C++ gặp lỗi biên dịch, trong khi cách khởi tạo khác có thể cho phép chuyển kiểu; nguyên nhân gì?
A. Kiểu int luôn lưu được mọi giá trị của kiểu double
B. Brace initialization từ chối phép chuyển số bị thu hẹp
C. Brace initialization tự đổi mọi số thực thành số nguyên
D. Dấu ngoặc nhọn chỉ được sử dụng khi khởi tạo mảng
Đáp án đúng: B

Với hai biến int a=5 và b=2, phép tính a/b được gán vào double rồi hiển thị 2.0; nguyên nhân nào đúng?
A. Phép chia số nguyên được thực hiện trước khi gán sang double
B. Biến double bắt buộc làm tròn mọi kết quả chia thành số nguyên
C. Toán tử chia của C++ luôn bỏ phần thập phân của số thực
D. Kiểu int tự động chuyển thành double trong mọi phép chia
Đáp án đúng: A

Một enum class trạng thái không truyền trực tiếp được vào hàm nhận int; nguyên tắc nào giải thích điều này?
A. Enum class luôn lưu chuỗi thay vì giá trị số nguyên
B. Enum class không có chuyển đổi ngầm định sang kiểu số nguyên
C. Enum class chỉ tồn tại khi được định nghĩa trong class
D. Enum class tự biến đổi thành kiểu bool trong lời gọi
Đáp án đúng: B

Một hàm chỉ đọc đối tượng cấu hình lớn và không cần giữ bản sao; chữ ký tham số nào thường hợp lý?
A. Nhận Config* rồi sửa mọi trường để chứng minh sở hữu
B. Nhận Config&& và chuyển quyền sở hữu trong mọi lời gọi
C. Nhận const Config& để đọc đối tượng mà không tạo bản sao
D. Nhận Config theo giá trị rồi bỏ bản sao khi hàm kết thúc
Đáp án đúng: C

Khi truyền temporary vào một hàm nhận T&& thông thường, kiểu tham số này chủ yếu diễn đạt điều gì?
A. Một lvalue reference có thể liên kết với mọi biến const
B. Một giá trị được copy ngầm sang mọi lời gọi hàm
C. Một con trỏ thô sẽ tự giải phóng đối tượng tạm khi thoát
D. Một rvalue reference có thể liên kết với đối tượng tạm
Đáp án đúng: D

Một lớp có hai overload f(int) và f(const char*); lời gọi f(nullptr) chọn overload nào theo quy tắc phù hợp?
A. Chọn f(int) vì nullptr có giá trị số nguyên bằng không
B. Chọn f(const char*) vì nullptr là giá trị con trỏ null
C. Không chọn được overload vì nullptr là chuỗi ký tự rỗng
D. Gọi cả hai overload do nullptr khớp hai kiểu tham số
Đáp án đúng: B

Khai báo auto value = expression khi expression có kiểu tham chiếu const tới một đối tượng; auto thường suy diễn thế nào?
A. Giữ nguyên mọi tham chiếu và const của nguồn biểu thức
B. Luôn suy diễn thành con trỏ tới kiểu của nguồn biểu thức
C. Bỏ tham chiếu và top-level const để suy ra kiểu giá trị
D. Chuyển kiểu sang std::optional khi gặp const reference
Đáp án đúng: C

Một chương trình dereference con trỏ null khi nhận dữ liệu không hợp lệ; mô tả nào đúng về hành vi C++?
A. Đó là hành vi không xác định, cần kiểm con trỏ trước
B. Nó luôn trả về giá trị 0 và tiếp tục vòng lặp chính
C. Nó luôn ném std::runtime_error và được catch an toàn
D. Nó luôn sinh lỗi biên dịch ngay cả khi chạy đường khác
Đáp án đúng: A

Một con trỏ được tăng tới vị trí ngay sau phần tử cuối của mảng hợp lệ; thao tác nào được phép tiếp theo?
A. Có thể tăng thêm tùy ý và vẫn nằm trong cùng mảng
B. Có thể dereference one-past để nhận phần tử mặc định
C. Có thể ghi vào one-past nếu mảng được cấp trên stack
D. Có thể so sánh one-past trong mảng, nhưng không dereference
Đáp án đúng: D

Một biến tham chiếu int& ref được gắn với x, sau đó nhóm muốn gắn lại ref với y bằng phép gán; kết quả thực sự là gì?
A. Phép gán sửa giá trị của x, không thay đích tham chiếu ref
B. Phép gán khiến cả x và y thành cùng một đối tượng
C. Phép gán tạo tham chiếu mới tên ref trỏ trực tiếp tới y
D. Phép gán đổi đích tham chiếu từ x sang y như con trỏ
Đáp án đúng: A

Một hàm trả const std::string& trỏ tới biến std::string cục bộ đã hết scope; vấn đề nào phát sinh khi caller đọc kết quả?
A. Tham chiếu bị treo vì đối tượng cục bộ đã hết lifetime
B. Đối tượng tự kéo dài lifetime vô hạn nhờ const reference
C. Caller luôn được tham chiếu tới chuỗi rỗng hợp lệ
D. Trình biên dịch tự đặt bản sao chuỗi lên heap khi return
Đáp án đúng: A

Với khai báo const int* p, điều gì được bảo đảm khi chỉ dùng p và không có cast ép bỏ const?
A. Có thể sửa cả giá trị int lẫn địa chỉ thông qua p
B. Có thể sửa int qua p nhưng không thể đổi địa chỉ được giữ
C. Không thể sửa int và cũng không thể thay địa chỉ của p
D. Không sửa *p qua p, nhưng có thể gán lại địa chỉ p
Đáp án đúng: D

Với khai báo int* const p trỏ tới một biến hợp lệ, điều nào mô tả đúng ràng buộc const?
A. Không thể sửa *p và cũng không thể gán lại địa chỉ p
B. Không thể sửa *p, nhưng có thể gán p sang địa chỉ khác
C. Có thể sửa *p, nhưng không thể gán lại địa chỉ p
D. Có thể đổi cả địa chỉ p và giá trị *p theo mọi cách
Đáp án đúng: C

Một hàm nhận int data[] nhưng sizeof(data) chỉ cho kích thước con trỏ trên nền tảng đang chạy; vì sao?
A. Mọi mảng int trong C++ đều được lưu trong heap liên tục
B. sizeof luôn trả số phần tử thay vì kích thước theo byte
C. Hàm tự suy ra độ dài mảng từ giá trị của phần tử đầu
D. Tham số mảng của hàm được điều chỉnh thành con trỏ
Đáp án đúng: D

Khi viết hàm xử lý vector<int> mà không muốn sao chép hay sửa nội dung, tham số nào thể hiện đúng ý định?
A. Nhận std::vector<int> theo giá trị để đọc không copy
B. Nhận std::vector<int>&& để lấy dữ liệu mà không copy
C. Nhận std::vector<int>& để cho phép sửa mọi phần tử
D. Nhận const std::vector<int>& để đọc mà không copy
Đáp án đúng: D

Hai hàm cùng tên f(int) và f(double) được gọi với literal 3.5; overload nào là khớp trực tiếp hơn?
A. Cả hai được gọi theo thứ tự đã khai báo trong header
B. f(int) vì mọi literal số không hậu tố đều là int
C. f(double) vì literal 3.5 có kiểu double trong C++
D. Không có overload hợp lệ nếu không dùng static_cast
Đáp án đúng: C

Một API khai báo hàm với default argument nhưng bản định nghĩa .cpp lặp lại giá trị mặc định trong cùng scope; điều gì cần chỉnh?
A. Chỉ khai báo default argument một lần ở cùng scope
B. Xóa tên hàm ở định nghĩa để compiler chọn mặc định
C. Đặt mặc định cả ở khai báo và định nghĩa để đồng bộ
D. Thay mặc định bằng biến toàn cục extern trong header
Đáp án đúng: A

Một lambda được trả về từ hàm nhưng capture biến cục bộ bằng tham chiếu và được gọi sau khi hàm kết thúc; nguy cơ gì?
A. Lambda luôn từ chối biên dịch nếu có capture reference
B. Lambda tự sao chép giá trị cục bộ vào heap khi trả về
C. Compiler tự kéo dài lifetime của biến vì lambda còn sống
D. Lambda giữ tham chiếu treo tới biến cục bộ đã hết lifetime
Đáp án đúng: D

Một hàm đệ quy duyệt cây sâu hàng triệu nút, gây lỗi stack ở production; bước thiết kế nào hợp lý?
A. Tăng số lần gọi đệ quy để rút ngắn mỗi lời gọi con
B. Dùng thuật toán lặp với ngăn xếp dữ liệu tự quản lý
C. Thêm const vào tham số để bỏ việc dùng call stack
D. Thay mọi biến cục bộ bằng volatile để giảm stack frame
Đáp án đúng: B

Mặc định của thành viên trong class và struct nếu không ghi public/private là gì?
A. Class mặc định private, còn struct mặc định public
B. Cả class và struct mặc định thành public
C. Class mặc định public, struct mặc định private
D. Cả class và struct mặc định thành protected
Đáp án đúng: A

Một lớp có trường const và trường tham chiếu không có giá trị khởi tạo mặc định; cần khởi tạo chúng thế nào?
A. Đợi setter đầu tiên để gán cả trường const và reference
B. Dùng destructor để đặt giá trị cho trường sau khi tạo
C. Dùng member initializer list trong constructor của lớp
D. Gán lần đầu vào từng trường trong thân constructor
Đáp án đúng: C

Một constructor liệt kê khởi tạo field b trước field a nhưng class khai báo a trước b; C++ khởi tạo theo thứ tự nào?
A. Theo thứ tự sắp xếp tên trường theo bảng chữ cái
B. Theo thứ tự các biểu thức xuất hiện ở initializer list
C. Khởi tạo theo thứ tự khai báo các trường trong class
D. Theo thứ tự truy cập trường khi constructor chạy
Đáp án đúng: C

Lớp Meter có constructor nhận một int và không muốn cho phép tự chuyển int sang Meter khi gọi hàm; dùng gì?
A. Đánh dấu constructor chuyển đổi là static
B. Đánh dấu constructor chuyển đổi là virtual
C. Đánh dấu constructor chuyển đổi là mutable
D. Đánh dấu constructor nhận int bằng từ khóa explicit
Đáp án đúng: D

Một đối tượng FileHandle giữ tài nguyên hệ điều hành; khi thoát scope do return hoặc exception, cơ chế nào thích hợp giải phóng tự động?
A. Chuyển mọi handle sang biến toàn cục để giữ đến cuối
B. Dùng destructor theo RAII để đóng handle lúc đối tượng hết scope
C. Chỉ đóng handle ở cuối hàm sau mọi lệnh return và throw
D. Dùng constructor gọi close trước khi bắt đầu thao tác
Đáp án đúng: B

Một lớp chủ yếu chứa std::string và std::vector, không tự sở hữu tài nguyên thô; nên ưu tiên chính sách special member nào?
A. Xóa mọi move constructor để buộc sao chép từng trường
B. Tự gọi free cho vùng nhớ của std::vector trong destructor
C. Rule of zero, để kiểu thành viên tự quản lý tài nguyên
D. Tự viết destructor và copy constructor cho mọi thành viên
Đáp án đúng: C

Một lớp sở hữu char* được cấp phát bằng new[] và copy mặc định làm hai đối tượng giữ cùng bộ đệm; rủi ro nào chính?
A. Sao chép nông gây double delete hoặc use-after-free
B. Sao chép mặc định tự tạo vùng nhớ riêng bằng deep copy
C. Toán tử new[] tự tăng bộ đếm sở hữu khi copy pointer
D. Copy constructor mặc định vô hiệu hóa mọi thao tác delete
Đáp án đúng: A

Một std::unique_ptr<T> cần chuyển quyền sở hữu sang thành phần khác; hành động nào phù hợp?
A. Gọi get() rồi để hai unique_ptr nhận cùng địa chỉ T
B. Gán copy trực tiếp để cả hai unique_ptr cùng quản lý T
C. Gọi release() và để T tự được delete lúc hết scope
D. Dùng std::move để chuyển quyền sở hữu unique_ptr sang nơi khác
Đáp án đúng: D

Hai đối tượng giữ shared_ptr tới nhau và không được hủy khi các reference ngoài đã mất; nên xử lý thế nào?
A. Đổi shared_ptr thành con trỏ thô và bỏ quy tắc sở hữu
B. Đổi một chiều sở hữu thành weak_ptr để cắt chu kỳ
C. Dùng thêm shared_ptr ở cả hai chiều để giảm reference
D. Dùng reset trên một bản sao khác để mọi con trỏ tự hủy
Đáp án đúng: B

Một Derived override phương thức virtual của Base; khi gọi qua Base* thực sự trỏ tới Derived, C++ chọn triển khai nào?
A. Gọi cả Base và Derived để giữ đúng thứ tự kế thừa
B. Luôn gọi triển khai Base vì kiểu tĩnh của con trỏ là Base
C. Không gọi được phương thức virtual thông qua Base*
D. Dynamic dispatch chọn triển khai Derived của virtual
Đáp án đúng: D

Một Base có phương thức virtual và Derived giữ tài nguyên; khi delete Derived qua Base*, cần cấu hình gì để hủy đầy đủ?
A. Khai báo destructor của Base là virtual
B. Khai báo constructor của Base là virtual
C. Khai báo mọi phương thức Base thành final
D. Khai báo destructor của Derived là static
Đáp án đúng: A

Một Derived dự định override hàm virtual nhưng gõ nhầm chữ ký, làm tạo overload thay vì override; công cụ ngôn ngữ nào bắt lỗi?
A. Dùng mutable tại khai báo phương thức Derived
B. Dùng friend tại khai báo phương thức Derived
C. Dùng explicit tại khai báo phương thức Derived
D. Dùng override để compiler kiểm tra chữ ký phương thức
Đáp án đúng: D

Lớp Shape có phương thức virtual draw() = 0 và không định nghĩa đủ các hàm thuần ảo; có thể tạo trực tiếp đối tượng kiểu Shape không?
A. Có, nếu dùng toán tử new thay cho biến tự động
B. Có, mọi lớp có constructor đều tạo được object trực tiếp
C. Không, mọi lớp có hàm virtual đều không thể tạo object
D. Không, Shape là lớp trừu tượng do có hàm pure virtual
Đáp án đúng: D

Một đối tượng Derived được gán theo giá trị cho biến Base, làm mất các trường riêng của Derived; hiện tượng nào xảy ra?
A. Object slicing giữ phần Base, bỏ phần riêng Derived
B. Reference collapsing làm biến Base thành con trỏ Derived
C. Dynamic dispatch giúp biến Base giữ nguyên toàn bộ Derived
D. Move semantics tự cắt bỏ thành viên Base của Derived
Đáp án đúng: A

Một Derived muốn truy cập trực tiếp trường protected của Base, còn mã không thuộc lớp không thể truy cập trường đó; quy tắc nào đúng?
A. Protected làm trường chỉ truy cập được trong file định nghĩa
B. Protected cho phép truy cập như public trong mọi namespace
C. Protected cho lớp dẫn xuất truy cập theo quy tắc của C++
D. Protected khiến tất cả hàm ngoài class truy cập qua object
Đáp án đúng: C

Một Base là lớp đa hình, có Base* trỏ đến một đối tượng chưa biết có phải Derived hay không; kiểm tra cast an toàn thế nào?
A. Dùng dynamic_cast<Derived*> và kiểm tra kết quả null
B. Dùng static_cast<Derived*> và tin luôn đúng kiểu thực
C. Dùng reinterpret_cast<Derived*> và kiểm tra sizeof
D. Dùng const_cast<Derived*> để hỏi runtime về kiểu
Đáp án đúng: A

Một catch nhận std::exception theo giá trị khi lỗi thực tế là lớp dẫn xuất và làm mất thông tin kiểu; nên sửa thế nào?
A. Bắt std::exception&& để bắt mọi đối tượng còn sống
B. Bắt const std::exception& để tránh object slicing
C. Bắt std::exception* vì throw luôn tạo con trỏ heap
D. Bắt std::exception theo giá trị rồi dùng static_cast
Đáp án đúng: B

Một hàm ném std::runtime_error và caller muốn bắt nhóm lỗi thuộc std::exception; cách nào hợp lệ?
A. Catch const std::error_code& vì throw tự chuyển thành mã
B. Catch const std::bad_alloc& vì mọi lỗi đều là thiếu nhớ
C. Bắt const std::exception& do runtime_error kế thừa
D. Catch const std::string& vì runtime_error giữ một chuỗi
Đáp án đúng: C

Một exception xảy ra sau khi hai object cục bộ quản lý tài nguyên đã khởi tạo thành công; điều gì bảo đảm cleanup khi stack unwind?
A. Mọi local object được giữ lại cho đến khi chương trình thoát
B. Destructor của các object đã tạo chạy khi unwind
C. Mọi vùng nhớ heap đều tự được free dù không có owner
D. Compiler bỏ qua mọi destructor vì exception đang lan truyền
Đáp án đúng: B

Một hàm được khai báo noexcept nhưng exception thoát ra khỏi hàm đó; chuyện gì xảy ra theo ngữ nghĩa C++?
A. Hàm tự đổi exception thành error code kiểu int trả về
B. std::terminate được gọi nếu exception thoát khỏi noexcept
C. Exception luôn được catch bởi constructor của đối tượng gọi
D. C++ tự bỏ noexcept rồi tiếp tục unwind qua caller
Đáp án đúng: B
