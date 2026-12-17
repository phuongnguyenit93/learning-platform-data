Dự án C có biến toàn cục total được định nghĩa trong core.c và cần truy cập từ report.c; cách khai báo nào nên có trong header chung?
A. Đặt extern int total; trong header, định nghĩa ở core.c
B. Định nghĩa int total; trong header cho mọi tệp dùng
C. Khai báo static int total; trong header dùng chung
D. Khai báo const int total; trong header rồi sửa
Đáp án đúng: A

Một hàm helper chỉ được phép gọi trong đúng tệp parser.c để không lộ tên ở linker; nên khai báo hàm đó thế nào?
A. Đặt static trước khai báo và định nghĩa hàm
B. Đặt extern trước định nghĩa hàm trong parser.c
C. Đặt inline trước định nghĩa rồi bỏ static
D. Đưa prototype vào mọi header công khai
Đáp án đúng: A

Tệp types.h có khai báo struct dùng chung và được include theo nhiều nhánh header trong một translation unit; biện pháp nào tránh định nghĩa lặp?
A. Chỉ thêm extern trước mọi định nghĩa struct trong header
B. Chỉ thêm static trước khai báo struct trong header
C. Bọc nội dung bằng include guard #ifndef/#define/#endif
D. Chỉ đặt typedef trong từng tệp .c cần dùng
Đáp án đúng: C

Dự án có main.c và calc.c cần biên dịch thành đối tượng riêng trước khi liên kết; tùy chọn GCC nào tạo file .o?
A. Dùng gcc -E calc.c để tạo tệp đối tượng
B. Dùng gcc -c calc.c để tạo tệp đối tượng
C. Dùng gcc -S calc.c để liên kết chương trình
D. Dùng gcc -o calc.o để tự bỏ bước biên dịch
Đáp án đúng: B

Linker báo multiple definition of counter khi hai tệp .c cùng include state.h; nguyên nhân nào đáng nghi nhất?
A. state.h chỉ chứa extern int counter; ở phạm vi tệp
B. state.h chỉ chứa prototype hàm tăng counter
C. state.h chỉ chứa một typedef struct Counter
D. Header định nghĩa int counter; trong nhiều tệp .c
Đáp án đúng: D

Biên dịch từng tệp .c đều thành công nhưng linker báo undefined reference to calculate; tình huống nào giải thích phù hợp?
A. Có định nghĩa calculate trong object đã liên kết đúng
B. Có prototype nhưng thiếu hàm calculate khi liên kết
C. Có khai báo calculate trong header với đúng kiểu
D. Có lời gọi calculate hợp lệ trong source C
Đáp án đúng: B

Để khai báo hàm reset không nhận tham số theo cú pháp rõ ràng và tương thích C17, prototype nào nên dùng?
A. Khai báo void reset(void); để chỉ rõ không nhận tham số
B. Khai báo void reset(); và suy ra zero args ở C17
C. Khai báo void reset(...); để biểu diễn zero args
D. Khai báo void reset(NULL); để chặn mọi đối số
Đáp án đúng: A

Một tệp .c muốn include config.h nằm ngay trong dự án trước khi xét các đường tìm include hệ thống; cú pháp nào thể hiện ý định đó?
A. Dùng #include <config.h> để ưu tiên thư mục nguồn
B. Dùng #include "config.h" để ưu tiên header dự án
C. Dùng #import "config.h" theo cú pháp C17 chuẩn
D. Dùng #using "config.h" để ưu tiên header cục bộ
Đáp án đúng: B

Hàm sum(int values[], size_t n) được gọi với một mảng int; trong tham số hàm, values có kiểu tương đương nào?
A. Tham số values giữ nguyên kiểu mảng độ dài n
B. Tham số values trở thành con trỏ tới cả mảng
C. Tham số values là một struct chứa các int
D. Tham số values được điều chỉnh thành int *values
Đáp án đúng: D

Với int samples[8] khai báo ngay trong hàm, biểu thức nào cho số phần tử nếu chưa suy biến thành con trỏ?
A. Dùng sizeof samples khi số phần tử luôn là byte
B. Dùng strlen(samples) cho mọi mảng kiểu int
C. Dùng sizeof samples / sizeof samples[0] tại chỗ
D. Dùng sizeof &samples / sizeof samples[0]
Đáp án đúng: C

Một hàm nhận const double *data để tính trung bình, người gọi có mảng 100 giá trị; thông tin nào nên truyền thêm để không đọc vượt biên?
A. Truyền số phần tử dưới dạng size_t bên cạnh data
B. Để hàm tự tìm phần tử kết thúc bằng 0.0
C. Để hàm dùng sizeof(data) lấy độ dài thật
D. Để hàm duyệt tới khi gặp địa chỉ NULL
Đáp án đúng: A

Một hàm in size_t count bằng printf theo C17 trên các nền tảng 32 và 64 bit; định dạng nào phù hợp?
A. Sử dụng printf với %d cho mọi kích thước size_t
B. Sử dụng printf với %ld cho mọi kiến trúc
C. Sử dụng printf với %p để in số nguyên count
D. Sử dụng printf với định dạng %zu cho size_t
Đáp án đúng: D

Với khai báo const int *p = &x; trong C, điều gì bị cấm qua chính biểu thức con trỏ p?
A. Không thể cho p trỏ sang một địa chỉ khác
B. Không thể đọc giá trị đối tượng thông qua *p
C. Không thể tạo thêm con trỏ tới đối tượng x
D. Không được gán giá trị mới qua dereference *p
Đáp án đúng: D

Con trỏ int *p được đặt bằng NULL sau một nhánh tìm kiếm thất bại; bước kiểm tra nào cần thực hiện trước khi đọc *p?
A. Kiểm tra sizeof(p) khác 0 trước khi đọc
B. Kiểm tra *p != 0 trước khi xét null
C. Kiểm tra p != NULL rồi mới được đọc *p
D. Kiểm tra p + 1 != NULL trước khi đọc
Đáp án đúng: C

Với int a[4], một con trỏ p = a + 4 được tạo hợp lệ; thao tác nào với p là không hợp lệ?
A. So sánh p == a + 4 trong cùng mảng
B. Đọc *p vì nó là con trỏ one-past-end
C. Lấy p - a để được chênh lệch bằng 4
D. Giữ p làm điểm kết thúc khi duyệt mảng
Đáp án đúng: B

Hàm trả về con trỏ tới biến int local được khai báo tự động bên trong chính hàm; lỗi vòng đời nào xảy ra khi hàm kết thúc?
A. Địa chỉ trỏ tới biến đã hết thời gian sống
B. Biến local được tự chuyển sang vùng nhớ heap
C. Biến local có thời gian sống tới khi free()
D. Con trỏ được tự cấp phát lại trong hàm gọi
Đáp án đúng: A

Muốn cấp phát mảng n phần tử có kiểu giống *items và tránh cố định tên kiểu trong sizeof; biểu thức nào phù hợp?
A. Dùng malloc(n * sizeof items) để cấp đủ mọi phần tử
B. Dùng malloc(n * sizeof *items) sau khi kiểm tràn
C. Dùng malloc(sizeof n * items) để cấp vùng mảng
D. Dùng malloc(n) vì mỗi phần tử luôn một byte
Đáp án đúng: B

Giá trị n lấy từ dữ liệu ngoài, code sắp gọi malloc(n * sizeof *items); kiểm tra nào ngăn phép nhân kích thước bị tràn?
A. Kiểm n <= SIZE_MAX / sizeof *items trước khi nhân
B. Chỉ kiểm tra n != 0 rồi thực hiện phép nhân
C. Chỉ kiểm tra sizeof *items > 0 trước khi nhân
D. Chỉ gọi malloc hai lần để xác nhận địa chỉ
Đáp án đúng: A

Hàm cần vùng nhớ cho 50 phần tử int và mọi byte ban đầu bằng zero; lời gọi thư viện nào phù hợp?
A. Dùng calloc(50, sizeof(int)) rồi kiểm NULL
B. Dùng malloc(50) rồi coi mọi int đã bằng zero
C. Dùng realloc(NULL, 50) để mặc định zero toàn bộ
D. Dùng free(NULL) trước malloc để zero mọi byte
Đáp án đúng: A

Muốn mở rộng buffer bằng realloc, nhưng thất bại không được làm mất con trỏ vùng nhớ cũ; cách gán nào an toàn hơn?
A. Gán thẳng buffer = realloc(buffer, size) trước kiểm
B. Gán kết quả realloc vào con trỏ tạm trước
C. Gọi free(buffer) trước realloc để tránh lỗi
D. Dùng memset(buffer, 0) trước realloc rồi gán
Đáp án đúng: B

Sau khi gọi free(buffer), một nhánh khác còn định đọc buffer[0]; nhận định nào đúng theo quy tắc vòng đời C?
A. Có thể đọc nếu buffer[0] từng được khởi tạo
B. Có thể đọc nếu không cấp phát thêm vùng nhớ
C. Có thể đọc nếu kích thước buffer ban đầu đủ lớn
D. Không đọc buffer[0] sau khi free(buffer)
Đáp án đúng: D

API read_blob trả char * do thư viện cấp phát cho bên gọi sử dụng; hợp đồng giao diện nào cần được ghi rõ?
A. Nêu tên biến con trỏ trong source của thư viện
B. Nêu số lần hàm được gọi trong một vòng lặp
C. Nêu thứ tự đặt các tệp header trong dự án
D. Nêu chủ sở hữu và cách giải phóng vùng nhớ
Đáp án đúng: D

Struct Person có char *name và int age; gán b = a bằng toán tử struct assignment, điều gì xảy ra với name?
A. Trường name chỉ được sao chép địa chỉ con trỏ
B. Mọi byte của chuỗi name được cấp phát bản sao
C. Trường name được tự đặt NULL để tránh trùng
D. Tên chuỗi được chuyển quyền sở hữu từ a sang b
Đáp án đúng: A

Một chương trình fwrite trực tiếp toàn bộ struct vào tệp rồi đọc lại trên hệ thống có alignment và endian khác; rủi ro nào cần xem xét?
A. Struct luôn có cùng layout và endian giữa mọi máy
B. fwrite tự chuyển padding sang một chuẩn chung
C. Padding và biểu diễn dữ liệu phụ thuộc nền tảng
D. Đọc lại bằng fread sẽ tự sửa thứ tự byte
Đáp án đúng: C

Với struct Point *p hợp lệ, biểu thức nào đọc trực tiếp trường x của đối tượng mà p đang trỏ tới?
A. Dùng toán tử p->x để đọc trường x của struct
B. Dùng p.x để truy cập trường x qua con trỏ
C. Dùng *p.x để truy cập trường x qua con trỏ
D. Dùng &p.x để truy cập trường x qua con trỏ
Đáp án đúng: A

Cần chuyển 10 byte trong cùng buffer từ offset 0 sang offset 2 và hai vùng có thể chồng lên nhau; hàm nào đúng?
A. Dùng memcpy vì vùng trùng luôn được hỗ trợ
B. Dùng memmove khi hai vùng có thể chồng lên nhau
C. Dùng strcpy vì dữ liệu chắc chắn dài 10 byte
D. Dùng strcmp vì cần so sánh trước khi chuyển
Đáp án đúng: B

Dữ liệu đầu vào là một buffer nhị phân chứa byte 0 ở giữa, nhưng code gọi strlen để xác định độ dài buffer; vấn đề nào xuất hiện?
A. strlen luôn trả về số byte đã cấp phát bằng malloc
B. strlen đọc theo độ dài buffer từ con trỏ khi gọi
C. strlen dừng ở NUL đầu và không biết kích thước
D. strlen trả độ dài gồm cả phần sau mọi byte NUL
Đáp án đúng: C

Hàm snprintf ghi chuỗi vào char buf[16] và trả về 25; cần hiểu giá trị trả về thế nào khi n > 0 và không lỗi?
A. Trả số ký tự muốn ghi, cho thấy kết quả bị cắt
B. Có 25 byte chắc chắn đã được lưu đầy đủ vào buf
C. Có 25 ký tự sau NUL trong vùng nhớ đích
D. Có 25 byte còn trống trong vùng nhớ đích
Đáp án đúng: A

Chương trình đọc một dòng từ stdin vào char line[64] bằng fgets; khi nhập dòng ngắn kết thúc newline, điều gì thường đúng?
A. fgets bỏ newline và không thêm NUL vào chuỗi
B. fgets chỉ đọc tới dấu cách đầu tiên rồi dừng
C. fgets trả chiều dài dòng dưới dạng số nguyên
D. fgets giữ newline đủ chỗ và kết thúc NUL
Đáp án đúng: D

Code dùng scanf("%d", &age) rồi tiếp tục xử lý age; bước nào quan trọng để tránh dùng giá trị chưa được gán khi nhập sai?
A. Kiểm tra age khác 0 ngay sau scanf
B. Kiểm tra feof(stdout) trước khi đọc age
C. Kiểm scanf trả về 1 trước khi dùng age
D. Kiểm tra sizeof(age) là một số dương
Đáp án đúng: C

Muốn đọc một số nguyên từ chuỗi người dùng nhập, phân biệt sai cú pháp và ngoài phạm vi long; cách làm nào phù hợp?
A. Dùng atoi, xem giá trị 0 là mọi lỗi
B. Dùng strlen rồi ép chuỗi trực tiếp sang long
C. Dùng sscanf mà không kiểm số trường chuyển
D. Dùng strtol, kiểm endptr và errno khi ERANGE
Đáp án đúng: D

Hàm fopen("data.txt", "r") có thể không mở được tệp do quyền truy cập; phản ứng nào phù hợp?
A. Cứ gọi fread trên con trỏ trả về mà không kiểm tra
B. Coi fopen luôn tạo tệp mới nếu chưa tồn tại
C. Kiểm NULL sau fopen và báo lỗi qua perror
D. Chỉ dùng feof ngay cả khi không có FILE hợp lệ
Đáp án đúng: C

Một vòng lặp dùng fread(buf, 1, sizeof buf, fp) và nhận ít byte hơn yêu cầu; nên phân biệt kết thúc tệp với lỗi I/O bằng gì?
A. Dùng sizeof(fp) để biết còn bao nhiêu byte
B. Dùng strlen(buf) để phân biệt tệp và lỗi
C. Xét feof(fp) và ferror(fp) sau fread
D. Dùng errno mà không kiểm trạng thái luồng
Đáp án đúng: C

Khi fwrite gửi mảng 100 phần tử vào tệp, chức năng trả về gì cần kiểm soát để phát hiện ghi không đủ?
A. Chỉ so sánh sizeof(FILE) với 100 sau khi ghi
B. So sánh số phần tử fwrite ghi với số yêu cầu
C. Chỉ xem ftell có lớn hơn 0 sau khi mở tệp
D. Chỉ dùng feof để xác nhận mọi byte được ghi
Đáp án đúng: B

Trong C17, phép cộng hai số int có dấu gây tràn phạm vi kiểu int; kết luận nào đúng về hành vi chương trình?
A. Signed integer overflow luôn quay vòng modulo 2^N
B. Signed integer overflow luôn phát exception chuẩn
C. Signed integer overflow luôn bão hòa tại INT_MAX
D. Signed integer overflow là undefined behavior
Đáp án đúng: D

Một biến int result khai báo tự động mà chưa khởi tạo được đọc trước khi gán; cách xử lý nào phù hợp?
A. Coi result luôn tự động nhận giá trị zero
B. Coi result luôn tự động nhận giá trị âm một
C. Khởi tạo hoặc gán result trước mọi lần đọc
D. Coi result có cùng giá trị với lần gọi hàm trước
Đáp án đúng: C

Cần dùng kiểu boolean trong mã phải biên dịch ở cả C17 và C23; cách viết nào bảo đảm tương thích C17?
A. Bỏ mọi include vì bool đã là keyword trong C17
B. Dùng nullptr thay false trong mọi biểu thức C17
C. Dùng constexpr bool mà không kiểm mức chuẩn
D. Include <stdbool.h> và dùng bool, true, false
Đáp án đúng: D

Một đoạn mã dùng hằng con trỏ null nullptr được biên dịch thành công theo C23 nhưng lỗi cú pháp ở build C17 nghiêm ngặt; nguyên nhân nào đúng?
A. nullptr đã là keyword bắt buộc có từ chuẩn C17
B. nullptr chỉ có giá trị trong mọi macro của C17
C. nullptr là hằng null pointer chuẩn từ C23
D. nullptr là alias chuẩn của malloc trong C17
Đáp án đúng: C

Một dự án muốn thay macro suy ra kiểu bằng typeof trong mã nguồn C23; khi phải hỗ trợ C17 nghiêm ngặt, rủi ro nào cần kiểm tra?
A. typeof được bảo đảm có trong mọi compiler chuẩn C17
B. C23 chuẩn hóa typeof, còn C17 không bắt buộc
C. typeof chỉ hoạt động khi link thư viện C23 riêng
D. typeof tự thay cho mọi biểu thức sizeof ở C17
Đáp án đúng: B

Một file C sử dụng số nguyên nhị phân 0b1010 trong C23, còn bản build C17 nghiêm ngặt báo token không hợp lệ; kết luận nào đúng?
A. Tiền tố 0b là cú pháp chuẩn có từ C17
B. Tiền tố 0b là cú pháp số nguyên chuẩn từ C23
C. Tiền tố 0b chỉ hợp lệ cho chuỗi ký tự
D. Tiền tố 0b buộc dùng kiểu unsigned long long
Đáp án đúng: B
