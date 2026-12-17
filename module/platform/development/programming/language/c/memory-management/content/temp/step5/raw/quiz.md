Một hàm C trả về địa chỉ của mảng char cục bộ rồi bên gọi dùng địa chỉ đó sau khi hàm kết thúc. Thay đổi nào bảo đảm vùng dữ liệu còn sống khi được sử dụng?
A. Trả lại địa chỉ mảng vì nội dung còn trong vùng stack
B. Ép địa chỉ sang void* trước khi trả cho bên gọi
C. Cấp vùng nhớ có thời gian sống phù hợp với bên gọi
D. Giữ biến trong thanh ghi để kéo dài vòng đời của mảng
Đáp án đúng: C

Một hàm tạo chuỗi bằng malloc và trả char* cho thư viện khác. Quy tắc nào trong hợp đồng API giúp tránh rò rỉ và giải phóng nhầm?
A. Chỉ nêu rằng bên nhận không được sửa nội dung chuỗi
B. Nêu rõ bên nhận sở hữu và chịu trách nhiệm giải phóng
C. Chỉ công bố số byte đã cấp phát cho chuỗi kết quả
D. Nêu rằng con trỏ chỉ dùng được đến lần gọi hàm kế
Đáp án đúng: B

Một mảng động cần tăng kích thước bằng realloc, nhưng chương trình phải giữ dữ liệu cũ khi cấp phát thất bại. Cách nào an toàn?
A. Gán thẳng kết quả realloc vào con trỏ đang sở hữu
B. Giải phóng con trỏ cũ trước khi gọi realloc lần nữa
C. Đánh dấu thành công nếu realloc trả về con trỏ NULL
D. Lưu vào con trỏ tạm và chỉ đổi chủ khi thành công
Đáp án đúng: D

Một chương trình cấp phát mảng int bằng malloc rồi đọc các phần tử như thể tất cả đã bằng không. Nhận định nào đúng?
A. malloc bảo đảm mọi phần tử int mới nhận giá trị 0
B. Mỗi phần tử phải được khởi tạo trước khi đọc
C. Các phần tử tự lấy giá trị khởi tạo từ biến cùng kiểu
D. Đọc phần tử chưa gán luôn trả về một giá trị xác định
Đáp án đúng: B

Một API nhận số phần tử n không tin cậy rồi gọi malloc(n * sizeof(T)). Kiểm tra nào cần thực hiện trước phép nhân?
A. Chỉ kiểm tra con trỏ trả về sau khi gọi malloc
B. Chỉ so sánh n với tổng bộ nhớ vật lý của máy
C. Ép số phần tử sang int rồi mới nhân kích thước
D. Bảo đảm n không vượt SIZE_MAX chia sizeof(T)
Đáp án đúng: D

Con trỏ p đang trỏ ngay sau phần tử cuối của một mảng C hợp lệ. Hành vi nào được phép với p?
A. Đọc giá trị *p vì vẫn nằm trong vùng kề mảng
B. Ghi một phần tử mới vào *p để mở rộng mảng
C. Tăng p thêm một phần tử trước khi dùng phép so sánh
D. Dùng p làm mốc kết thúc, không giải tham chiếu
Đáp án đúng: D

Một hàm trả con trỏ đến một đoạn bên trong buffer do bên gọi cấp, không tạo bản sao dữ liệu. Hợp đồng nào phù hợp?
A. Con trỏ mượn chỉ hợp lệ khi buffer nguồn còn sống
B. Bên nhận phải free con trỏ con sau khi dùng xong
C. Bên nhận được realloc con trỏ con để tăng dung lượng
D. Con trỏ vẫn dùng được sau khi buffer nguồn được free
Đáp án đúng: A

Hai đối tượng struct chứa char* được sao chép bằng phép gán struct, rồi hàm hủy của mỗi đối tượng đều free trường đó. Nguy cơ nào tồn tại?
A. Phép gán struct luôn tạo bản sao riêng của mọi buffer
B. Phép gán struct xóa nội dung vùng nhớ do đối tượng trỏ tới
C. Hai đối tượng giữ cùng địa chỉ và có thể double free
D. Việc free ở đối tượng thứ hai chỉ tự động bỏ qua con trỏ
Đáp án đúng: C

Một hàm dọn dẹp gọi free(p) sau khi p được đặt bằng NULL ở nhánh chưa cấp phát. Kết quả theo C chuẩn là gì?
A. free(NULL) hợp lệ và không thực hiện giải phóng gì
B. free(NULL) gây lỗi vì NULL không phải con trỏ từ malloc
C. free(NULL) buộc runtime cấp một vùng nhớ trước khi hủy
D. free(NULL) chỉ hợp lệ nếu trước đó p từng khác NULL
Đáp án đúng: A

Một hàm khai báo tham số int values[] rồi muốn suy số phần tử bằng sizeof(values) / sizeof(values[0]). Vấn đề ở đâu?
A. sizeof(values[0]) luôn trả về kích thước con trỏ
B. sizeof(values) chỉ hợp lệ nếu dữ liệu được cấp bằng calloc
C. Tham số là con trỏ, phải truyền riêng số phần tử
D. Biểu thức chỉ đúng khi mảng có ít hơn hai phần tử
Đáp án đúng: C

Chương trình cần dịch dữ liệu sang phải một byte ngay trong cùng buffer, nên vùng nguồn và vùng đích chồng nhau. Nên chọn cách nào?
A. Gọi memcpy vì nó luôn xử lý chồng lấn an toàn
B. Dùng vòng lặp tăng dần để ghi đè từ đầu vùng đích
C. Dùng memmove vì nó hỗ trợ vùng nguồn và đích chồng lấn
D. Dùng strcpy vì nó sao chép luôn cả byte kết thúc chuỗi
Đáp án đúng: C

Một hàm sao chép tối đa n byte bằng strncpy(dst, src, n), trong đó src có thể dài ít nhất n byte. Lưu ý nào đúng?
A. strncpy luôn thêm byte kết thúc bất kể độ dài src
B. Đích có thể thiếu byte NUL khi nguồn dài từ n byte
C. strncpy sẽ tự cấp phát thêm chỗ nếu src quá dài
D. strncpy luôn chép nhiều nhất n-1 byte và thêm NUL
Đáp án đúng: B

Một hàm tạo đối tượng đã cấp phát thành công hai buffer, nhưng lần cấp phát thứ ba thất bại. Cách thoát lỗi nào bảo toàn sở hữu?
A. Chỉ giải phóng buffer thứ ba vì nó gây ra lỗi
B. Trả đối tượng dở dang như thể đã khởi tạo xong
C. Bỏ qua lỗi rồi để bên gọi dọn dẹp các buffer đã cấp
D. Giải phóng các buffer đã sở hữu trước khi báo thất bại
Đáp án đúng: D

Một API nhận const char* trỏ tới chuỗi người dùng và giữ địa chỉ sau khi hàm kết thúc. Nhận định nào về const là đúng?
A. const ngăn sửa qua con trỏ nhưng không quyết định ownership
B. const buộc vùng nhớ tồn tại đến khi toàn bộ chương trình thoát
C. const chuyển trách nhiệm giải phóng sang hàm được gọi
D. const tự tạo bản sao chuỗi để tránh con trỏ treo
Đáp án đúng: A

Một hàm muốn cấp chỗ cho chuỗi gồm n ký tự và ký tự kết thúc NUL, trong khi n do bên ngoài gửi tới. Kiểm tra nào phù hợp?
A. Cấp đúng n byte rồi dùng byte cuối để chứa NUL
B. Kiểm tra n+1 không tràn rồi cấp ít nhất n+1 byte
C. Cấp n byte vì strlen không tính ký tự NUL
D. Cấp n+sizeof(char*) byte để có chỗ chứa NUL
Đáp án đúng: B

Một chương trình có con trỏ T* items và muốn cấp một mảng gồm n phần tử T. Biểu thức nào ít bị lỗi khi kiểu T thay đổi?
A. malloc(n * sizeof(items)) với kiểm tra kết quả
B. malloc(n * sizeof(char*)) với kiểm tra kết quả
C. malloc(n * sizeof(*items)) sau khi kiểm tra tràn
D. malloc(n + sizeof(*items)) sau khi kiểm tra tràn
Đáp án đúng: C

API dùng memcpy(dst, src, count) để ghi vào buffer đích có capacity phần tử kiểu byte. Điều kiện biên nào quan trọng?
A. Cần bảo đảm count không vượt capacity của buffer đích
B. Chỉ cần src không bằng NULL, bất kể count bao nhiêu
C. Chỉ cần dst và src có cùng địa chỉ cơ sở
D. Có thể ghi quá capacity nếu ngay sau buffer là vùng rảnh
Đáp án đúng: A

Một mảng động chứa các con trỏ tới phần tử bên trong chính vùng cấp phát, sau realloc thành công các con trỏ này có thể lỗi. Cách xử lý nào phù hợp?
A. Giữ mọi con trỏ nội bộ vì realloc không đổi địa chỉ
B. Chỉ cập nhật con trỏ gốc và tiếp tục dùng alias cũ
C. Giữ alias nếu realloc trả về đúng địa chỉ ban đầu
D. Lưu offset hợp lệ rồi tạo lại con trỏ từ vùng mới
Đáp án đúng: D

Một thư viện cấp phát T bằng malloc, trong đó T chỉ yêu cầu căn chỉnh cơ bản theo chuẩn C. Khẳng định nào đúng?
A. malloc trả vùng nhớ đủ căn chỉnh cho kiểu yêu cầu cơ bản
B. malloc luôn trả địa chỉ căn chỉnh theo kích thước một trang
C. malloc chỉ bảo đảm căn chỉnh phù hợp cho kiểu char
D. malloc tự hỗ trợ mọi kiểu có yêu cầu căn chỉnh mở rộng
Đáp án đúng: A

Một chương trình ghi nguyên struct C chứa các trường số ra file để máy khác đọc, nhưng dữ liệu bị lệch trên nền tảng khác. Cách nào bảo đảm định dạng hơn?
A. Ghi sizeof(struct) byte ở mọi nền tảng mà không đổi
B. Sắp xếp tên trường theo bảng chữ cái trước khi ghi
C. Mã hóa từng trường theo kích thước và byte order quy định
D. Ép struct thành char* để loại bỏ mọi padding tự động
Đáp án đúng: C

Một kiểu struct có flexible array member data[] ở cuối, cần lưu n phần tử liền kề với phần đầu. Cách cấp phát nào đúng?
A. Cấp sizeof(con trỏ struct) cộng n lần kích thước data
B. Cấp sizeof(struct) rồi coi phần data đã chứa n phần tử
C. Cấp sizeof(struct) cộng n*sizeof(data[0]) sau kiểm tra tràn
D. Cấp n*sizeof(struct) vì mỗi phần tử data là một struct
Đáp án đúng: C

Một thư viện cần lấy offset của trường payload trong struct để làm việc với bố cục trong bộ nhớ. Cách nào tránh giả định sai về padding?
A. Cộng thủ công kích thước các trường đứng trước payload
B. Dùng offsetof với kiểu struct và tên trường payload
C. Lấy số thứ tự trường trong khai báo rồi nhân sizeof(int)
D. Giả định compiler luôn đặt các trường sát nhau
Đáp án đúng: B

Sau free(p), cùng biến p có thể bị mã phía sau giải tham chiếu nhầm, trong khi các alias khác cũng tồn tại. Biện pháp nào giảm rủi ro?
A. Chỉ ép p sang void* trước khi thực hiện free
B. Giữ p không đổi để dễ kiểm tra vùng vừa được giải phóng
C. Gọi free(p) lần nữa để chắc chắn vùng đã được thu hồi
D. Đặt p bằng NULL và ngừng dùng các alias cũ
Đáp án đúng: D

Một hàm thu nhỏ mảng bằng realloc và nhận được kết quả thành công. Mã phía sau nên sử dụng con trỏ nào?
A. Dùng cả địa chỉ cũ và mới vì hai địa chỉ cùng sở hữu buffer
B. Dùng địa chỉ cũ vì chỉ tăng kích thước mới có thể di chuyển
C. Dùng con trỏ trả về từ realloc làm địa chỉ mới hợp lệ
D. Dùng địa chỉ cũ nếu dữ liệu vẫn có vẻ đọc được
Đáp án đúng: C

Một hàm xây chuỗi có đúng n byte dữ liệu không chứa NUL và cần tạo chuỗi C độc lập. Cách cấp phát nào đáp ứng?
A. Cấp n+1 byte, chép n byte rồi thêm NUL ở cuối
B. Cấp n byte, chép n byte rồi cho strlen tự nhận dạng
C. Cấp n byte và dùng malloc để tự thêm NUL
D. Cấp n+1 byte nhưng chỉ chép n-1 byte dữ liệu
Đáp án đúng: A

Một hàm clone cấu hình cần tạo bản sao còn hợp lệ sau khi cấu hình gốc và chuỗi được giải phóng. Cách nào đúng?
A. Sao chép struct bằng phép gán rồi giữ cùng con trỏ chuỗi
B. Trả con trỏ tới cấu hình gốc và chỉ thay dấu const
C. Ghi đè chuỗi gốc để dùng chung vùng nhớ tĩnh
D. Cấp và sao chép riêng chuỗi do bản cấu hình mới sở hữu
Đáp án đúng: D

Một API kiểu int make_buffer(size_t n, char** out) có thể thất bại giữa quá trình cấp phát. Hợp đồng nào giúp bên gọi dọn dẹp an toàn?
A. Quy định *out là NULL khi thất bại và chỉ trả buffer khi xong
B. Trả con trỏ nửa khởi tạo và vẫn báo mã thành công
C. Giữ nguyên *out khi thất bại dù chưa có vùng nhớ hợp lệ
D. Cho bên gọi free mọi địa chỉ bất kỳ mà *out từng nhận
Đáp án đúng: A

Một hàm dùng snprintf(dst, capacity, ...) để tạo chuỗi; kết quả trả về n là số ký tự cần có, không tính NUL, nếu không có lỗi. Điều kiện nào nhận diện chuỗi bị cắt?
A. Chỉ cần n bằng capacity-1 là chuỗi bị cắt
B. Kiểm tra n âm hoặc n từ capacity trở lên
C. Chỉ cần dst khác NULL là chuỗi đã đủ chỗ
D. Kiểm tra n nhỏ hơn capacity thì chuỗi bị cắt
Đáp án đúng: B

Một API cho phép n=0 nhưng dùng malloc(0) rồi xem kết quả NULL là chắc chắn hết bộ nhớ. Cách nào xử lý đúng trường hợp biên?
A. Coi malloc(0) luôn trả một con trỏ có thể đọc một byte
B. Coi malloc(0) luôn trả NULL và ghi nhận lỗi hết bộ nhớ
C. Gọi free trên địa chỉ 1 để kiểm tra bộ cấp phát
D. Xử lý n=0 theo hợp đồng riêng, không suy ra lỗi cấp phát
Đáp án đúng: D

Một hàm đăng ký callback bất đồng bộ giữ địa chỉ của struct cục bộ làm tham số context, callback chạy sau khi hàm trả về. Cách nào giữ context hợp lệ?
A. Sao chép context vào vùng nhớ tồn tại đến lúc callback xong
B. Thêm const vào struct để kéo dài vòng đời tự động
C. Ép địa chỉ local struct sang void* trước khi đăng ký
D. Giữ địa chỉ local struct và bỏ kiểm tra lỗi khi callback
Đáp án đúng: A

Một hàm nhận con trỏ q = p + 5, trong đó p là địa chỉ gốc do malloc trả về. Khi không cần vùng nhớ nữa, cần giải phóng thế nào?
A. Gọi free(q) vì q trỏ vào cùng vùng đã cấp phát
B. Gọi free(p) với địa chỉ gốc từ bộ cấp phát
C. Gọi free(q - 1) để trừ phần metadata của allocator
D. Gọi free(q) rồi free(p) để trả đủ toàn bộ vùng nhớ
Đáp án đúng: B

Hai module giữ con trỏ đến cùng buffer và cả hai đều tự gọi free trong hàm hủy, khiến đôi lúc double free. Thiết kế nào xử lý tận gốc?
A. Sao chép địa chỉ con trỏ vào hai biến volatile khác nhau
B. Cho hai module giải phóng lần lượt để tránh chạy đồng thời
C. Quy định một chủ sở hữu chịu trách nhiệm giải phóng buffer
D. Chỉ kiểm tra con trỏ khác NULL trước mỗi lệnh free
Đáp án đúng: C

Hai con trỏ p và q trỏ vào hai mảng động cấp phát độc lập. Phép trừ p - q có ý nghĩa nào theo chuẩn C?
A. Luôn trả về số byte cách nhau trong không gian địa chỉ
B. Phép trừ chỉ xác định khi thuộc cùng một đối tượng mảng
C. Luôn bằng không vì hai con trỏ đều cấp phát bằng malloc
D. Trả số phần tử của mảng được cấp phát sớm hơn
Đáp án đúng: B

Một ma trận n hàng, m cột cần nằm trong một khối nhớ liên tục để truyền và giải phóng một lần. Cách cấp phát nào đáp ứng?
A. Cấp n*m phần tử liên tục sau kiểm tra tràn kích thước
B. Cấp n con trỏ rồi malloc độc lập từng hàng của ma trận
C. Cấp m con trỏ rồi malloc độc lập từng cột của ma trận
D. Cấp n*m địa chỉ con trỏ thay cho dữ liệu phần tử
Đáp án đúng: A

Một chương trình cần xem các byte biểu diễn đối tượng C để tạo checksum, không muốn vi phạm quy tắc truy cập kiểu. Cách nào phù hợp?
A. Ép địa chỉ đối tượng thành con trỏ tới struct bất kỳ
B. Quan sát object representation qua con trỏ unsigned char
C. Đọc mọi byte qua con trỏ tới một kiểu số thực bất kỳ
D. Đọc vùng nhớ bắt đầu ngay sau đối tượng để lấy padding
Đáp án đúng: B

Một hàm trả con trỏ đến một vùng nhớ, nhưng trong một nhánh nó trỏ vào mảng tự động nằm trên stack. Điều gì cần thay đổi trước khi trả?
A. Chỉ gắn const cho con trỏ để bảo vệ dữ liệu mảng
B. Đổi kiểu trả về sang void* để hợp thức hóa thời gian sống
C. Gọi free trên mảng stack trước khi trả địa chỉ của nó
D. Đảm bảo dữ liệu nằm trong vùng nhớ còn sống sau khi trả
Đáp án đúng: D

Hàm destroy cần xử lý một struct đã khởi tạo một phần với các trường con trỏ ban đầu đều NULL. Quy tắc dọn dẹp nào phù hợp?
A. Chỉ được free toàn bộ struct khi mọi trường đều cấp phát
B. Phải free từng con trỏ bất kể nó trỏ vào stack hay heap
C. Chỉ free trường cuối vì nó phản ánh tiến độ khởi tạo
D. Giải phóng từng trường đã sở hữu, chấp nhận trường NULL
Đáp án đúng: D

Một hàm trả con trỏ đến compound literal khai báo bên trong thân hàm rồi bên gọi giữ lâu dài. Nguy cơ nào đúng?
A. Compound literal trong hàm luôn tồn tại đến cuối chương trình
B. Compound literal trong hàm tự chuyển thành vùng cấp phát động
C. Đối tượng có thời gian sống tự động trong phạm vi khối
D. Địa chỉ compound literal luôn bị thay đổi ở mỗi phép đọc
Đáp án đúng: C

Một thư viện nhận dữ liệu nhị phân có thể chứa byte 0 và trả một con trỏ kèm thông tin chiều dài. Hợp đồng nào phù hợp?
A. Dùng cặp con trỏ và số byte, không suy độ dài từ strlen
B. Bảo đảm dữ liệu nhị phân không có byte 0 trước khi gọi
C. Chỉ trả con trỏ, cho bên nhận dùng strlen để tính độ dài
D. Chèn NUL ở cuối rồi coi dữ liệu trước NUL là toàn bộ payload
Đáp án đúng: A

Một đội phát triển cần phát hiện thao tác đọc vượt biên và sử dụng bộ nhớ sau free khi chạy test C. Phương án nào phù hợp nhất?
A. Chỉ bật cảnh báo compiler rồi bỏ qua kiểm thử runtime
B. Chạy bộ test có AddressSanitizer và các ca lỗi bộ nhớ
C. Chỉ thêm volatile vào những con trỏ được giải phóng
D. Chỉ so sánh tổng số lần gọi malloc và free sau khi chạy
Đáp án đúng: B
