Một chuỗi C kết thúc bằng '\0' cần lấy độ dài không tính byte kết thúc; dùng hàm nào?
A. Dùng sizeof() trên con trỏ chuỗi.
B. Dùng strlen() trên chuỗi hợp lệ.
C. Dùng strspn() với tập ký tự trống.
D. Dùng memchr() với kích thước chưa biết.
Đáp án đúng: B

Bạn muốn so sánh thứ tự từ điển của hai chuỗi theo byte; hàm nào thích hợp?
A. Dùng strcmp() và xét dấu kết quả.
B. Dùng strlen() rồi so độ dài hai chuỗi.
C. Dùng memcmp() trên toàn vùng chưa rõ cỡ.
D. Dùng strstr() để thử thứ tự hai chuỗi.
Đáp án đúng: A

Một vùng nhớ nguồn và đích có thể chồng lấn khi dịch dữ liệu trong buffer; dùng hàm nào?
A. Dùng memcpy() với số byte cụ thể.
B. Dùng strcpy() mà không đo kích thước.
C. Dùng memmove() với số byte cụ thể.
D. Dùng strcat() để dời dữ liệu trong vùng.
Đáp án đúng: C

Hai buffer có byte 0 nằm giữa nhưng cần so sánh đúng n byte; chọn hàm nào?
A. Dùng strcmp() với độ dài n byte.
B. Dùng strcoll() với độ dài n byte.
C. Dùng strlen() với độ dài n byte.
D. Dùng memcmp() với độ dài n byte.
Đáp án đúng: D

Muốn tìm byte đầu tiên bằng giá trị x trong n byte của một mảng; dùng hàm nào?
A. Dùng strchr() giới hạn trong n byte.
B. Dùng strstr() giới hạn trong n byte.
C. Dùng strtok() giới hạn trong n byte.
D. Dùng memchr() giới hạn trong n byte.
Đáp án đúng: D

Bạn cần ghi cùng một giá trị byte lên toàn bộ buffer có độ dài n; dùng hàm nào?
A. Dùng memcpy() với số byte hợp lệ.
B. Dùng memmove() với số byte hợp lệ.
C. Dùng memset() với số byte hợp lệ.
D. Dùng memcmp() với số byte hợp lệ.
Đáp án đúng: C

Bạn dùng strncpy(dst, src, n) khi chuỗi src dài ít nhất n byte; điều gì cần lưu ý?
A. dst có thể không có byte kết thúc '\0'.
B. dst luôn được thêm '\0' ở cuối mảng.
C. dst tự tăng dung lượng đến hết src.
D. dst luôn trả độ dài chuỗi đã chép.
Đáp án đúng: A

Một chuỗi đích đủ chỗ và bạn muốn nối thêm chuỗi nguồn ở cuối; hàm nào phù hợp?
A. Dùng strcmp() với đích đã đủ chỗ.
B. Dùng strchr() với đích đã đủ chỗ.
C. Dùng strcat() với đích đã đủ chỗ.
D. Dùng strcoll() với đích đã đủ chỗ.
Đáp án đúng: C

Bạn gọi strncat(dst, src, n); n giới hạn đại lượng nào?
A. Dung lượng tổng của mảng chứa dst.
B. Số byte tối đa của mọi chuỗi trong dst.
C. Số byte còn lại sau ký tự kết thúc.
D. Số ký tự tối đa lấy từ chuỗi src.
Đáp án đúng: D

Một chuỗi cần tìm vị trí xuất hiện đầu tiên của ký tự ':'; hàm nào phù hợp?
A. Dùng strchr() trên chuỗi được kết thúc đúng.
B. Dùng strrchr() trên chuỗi được kết thúc đúng.
C. Dùng strstr() với mẫu là một vùng nhị phân.
D. Dùng strspn() với mẫu là một vùng nhị phân.
Đáp án đúng: A

Muốn tìm chuỗi con "abc" bên trong một chuỗi C khác; hàm nào phù hợp?
A. Dùng strchr() để tìm điểm bắt đầu chuỗi con.
B. Dùng strstr() để tìm điểm bắt đầu chuỗi con.
C. Dùng strcspn() để tìm điểm bắt đầu chuỗi con.
D. Dùng strncmp() để tìm điểm bắt đầu chuỗi con.
Đáp án đúng: B

Bạn cần tính độ dài tiền tố chỉ chứa các ký tự trong tập cho phép; hàm nào dùng được?
A. Dùng strcspn() với tập ký tự được chấp nhận.
B. Dùng strpbrk() với tập ký tự được chấp nhận.
C. Dùng strspn() với tập ký tự được chấp nhận.
D. Dùng strrchr() với tập ký tự được chấp nhận.
Đáp án đúng: C

Bạn muốn lấy độ dài tiền tố không chứa ký tự nào trong tập dấu phân cách; dùng hàm nào?
A. Dùng strspn() với tập ký tự loại trừ.
B. Dùng strncmp() với tập ký tự loại trừ.
C. Dùng strcoll() với tập ký tự loại trừ.
D. Dùng strcspn() với tập ký tự loại trừ.
Đáp án đúng: D

Khi dùng memcmp(a,b,n), hàm trả 0 biểu thị điều gì?
A. Hai con trỏ có cùng địa chỉ bộ nhớ.
B. Hai chuỗi có cùng độ dài strlen().
C. Hai vùng được cấp phát từ một malloc().
D. Hai vùng bằng nhau trong đúng n byte.
Đáp án đúng: D

Để có mô tả văn bản của một mã lỗi theo errno, hàm nào thường được dùng?
A. Dùng strerror() với mã lỗi cần mô tả.
B. Dùng strcoll() với mã lỗi cần mô tả.
C. Dùng strspn() với mã lỗi cần mô tả.
D. Dùng strxfrm() với mã lỗi cần mô tả.
Đáp án đúng: A

Bạn cần mở tệp nhị phân hiện có chỉ để đọc, không tạo mới; mode fopen nào phù hợp?
A. Dùng mode "wb" để đọc tệp nhị phân.
B. Dùng mode "ab" để đọc tệp nhị phân.
C. Dùng mode "w+" để đọc tệp nhị phân.
D. Dùng mode "rb" để đọc tệp nhị phân.
Đáp án đúng: D

Bạn muốn mở tệp để ghi và xóa nội dung cũ nếu tệp đã tồn tại; mode nào phù hợp?
A. Dùng mode "w" để mở và cắt ngắn tệp.
B. Dùng mode "a" để mở và cắt ngắn tệp.
C. Dùng mode "r" để mở và cắt ngắn tệp.
D. Dùng mode "r+" để mở và cắt ngắn tệp.
Đáp án đúng: A

Một chương trình cần ghi thêm vào cuối tệp mỗi lần mở; mode fopen nào phù hợp?
A. Dùng mode "w" để ghi nối vào cuối tệp.
B. Dùng mode "a" để ghi nối vào cuối tệp.
C. Dùng mode "r" để ghi nối vào cuối tệp.
D. Dùng mode "r+" để ghi nối vào cuối tệp.
Đáp án đúng: B

Bạn cần đọc và ghi một tệp sẵn có mà không cắt ngắn khi mở; mode nào phù hợp?
A. Dùng mode "w+" cho tệp đã tồn tại.
B. Dùng mode "a" cho tệp đã tồn tại.
C. Dùng mode "r+" cho tệp đã tồn tại.
D. Dùng mode "wb" cho tệp đã tồn tại.
Đáp án đúng: C

Nếu fopen() thất bại khi mở tệp, cần kiểm tra gì trước khi sử dụng FILE*?
A. Kiểm tra con trỏ trả về có bằng EOF không.
B. Kiểm tra con trỏ trả về có bằng NULL không.
C. Kiểm tra con trỏ trả về có bằng 0L không.
D. Kiểm tra con trỏ trả về có bằng -1L không.
Đáp án đúng: B

Bạn đọc từng byte từ FILE* bằng fgetc(); vì sao nên lưu kết quả trong int?
A. Vì FILE* luôn phát số nguyên lớn hơn 255.
B. Vì int tự động bỏ trạng thái lỗi của stream.
C. Vì cần phân biệt mọi byte với hằng EOF.
D. Vì char không thể lưu giá trị byte nào cả.
Đáp án đúng: C

Hàm fgetc() trả EOF; để phân biệt lỗi I/O với hết tệp, bạn kiểm tra gì?
A. Kiểm tra ftell() và fileno() trên stream.
B. Kiểm tra fopen() và fflush() trên stream.
C. Kiểm tra fgets() và fprintf() trên stream.
D. Kiểm tra feof() và ferror() trên stream.
Đáp án đúng: D

Bạn gọi feof() trước khi thử đọc đến cuối tệp; nhận định nào đúng?
A. Cờ EOF thường chỉ bật sau khi phép đọc không thành.
B. Cờ EOF luôn bật từ lúc mở tệp để đọc.
C. Cờ EOF luôn bật trước byte cuối của tệp.
D. Cờ EOF được cập nhật theo kích thước đĩa.
Đáp án đúng: A

fwrite(ptr, size, count, stream) trả kết quả nào cần so với count?
A. Số byte của buffer còn lại sau ghi.
B. Vị trí offset mới tính từ đầu stream.
C. Số phần tử đầy đủ đã ghi thành công.
D. Mã lỗi errno trực tiếp cho mọi lần ghi.
Đáp án đúng: C

Khi gọi fgets(buf,n,stream) với n dương và đọc được một dòng, giới hạn ký tự lưu là gì?
A. Tối đa n ký tự rồi có byte '\0'.
B. Tối đa n-1 ký tự rồi có byte '\0'.
C. Chính xác n ký tự và không có '\0'.
D. Không có giới hạn vì tự cấp phát thêm.
Đáp án đúng: B

Bạn dùng fputs() để ghi một chuỗi vào stream; có điều gì khác với puts()?
A. fputs() luôn tự thêm ký tự xuống dòng.
B. fputs() không tự thêm ký tự xuống dòng.
C. fputs() chỉ ghi chuỗi vào thiết bị console.
D. fputs() luôn cắt bỏ byte cuối của chuỗi.
Đáp án đúng: B

Muốn ghi số nguyên đã định dạng tới FILE* thay vì stdout; dùng hàm nào?
A. Dùng fprintf() với stream cần ghi.
B. Dùng sprintf() với stream cần ghi.
C. Dùng sscanf() với stream cần ghi.
D. Dùng snprintf() với stream cần ghi.
Đáp án đúng: A

Một buffer có kích thước n cần in chuỗi đã định dạng tránh vượt giới hạn; chọn gì?
A. Dùng sprintf() với dung lượng buffer n.
B. Dùng fprintf() với dung lượng buffer n.
C. Dùng fscanf() với dung lượng buffer n.
D. Dùng snprintf() với dung lượng buffer n.
Đáp án đúng: D

snprintf(buf,n,...) thành công nhưng kết quả trả về lớn hơn hoặc bằng n; điều đó nghĩa là gì?
A. Chuỗi đầu ra cần nhiều chỗ hơn để không bị cắt.
B. Đã ghi đúng n+1 byte vào buffer được cấp.
C. Đã xảy ra lỗi đọc dòng từ stdin của ứng dụng.
D. Chuỗi tự được cấp thêm dung lượng trên heap.
Đáp án đúng: A

Một scanf("%d%d",...) trả về 1; giải thích nào phù hợp khi không có EOF trước chuyển đổi?
A. Đã đọc chính xác một byte từ luồng nhập.
B. Chỉ một phép gán đầu vào đã thành công.
C. Đã đọc đủ hai số nhưng một số có giá trị 0.
D. Đã đến cuối tệp mà không gán biến nào.
Đáp án đúng: B

Muốn phân tích hai số từ chuỗi trong bộ nhớ thay vì FILE*; chọn hàm nào?
A. Dùng fscanf() để đọc dữ liệu từ chuỗi.
B. Dùng scanf() để đọc dữ liệu từ chuỗi.
C. Dùng fprintf() để đọc dữ liệu từ chuỗi.
D. Dùng sscanf() để đọc dữ liệu từ chuỗi.
Đáp án đúng: D

Một lỗi tệp cần in mô tả dựa trên errno kèm prefix do lập trình viên chọn; dùng gì?
A. Dùng perror() với tiền tố lỗi thích hợp.
B. Dùng puts() với tiền tố lỗi thích hợp.
C. Dùng ferror() với tiền tố lỗi thích hợp.
D. Dùng clearerr() với tiền tố lỗi thích hợp.
Đáp án đúng: A

Hàm fseek(stream, offset, SEEK_SET) với offset hợp lệ tính vị trí mới từ đâu?
A. Tính offset từ vị trí hiện tại.
B. Tính offset từ cuối tệp hoặc stream.
C. Tính offset từ lần ghi gần nhất.
D. Tính offset từ đầu tệp hoặc stream.
Đáp án đúng: D

Khi fseek() thành công, kết quả trả về của hàm là gì?
A. Con trỏ FILE* mới trỏ vào byte cần đọc.
B. Giá trị EOF được trả để báo thành công.
C. Giá trị 0 thể hiện đặt vị trí thành công.
D. Số byte thực sự đã đọc từ tệp nguồn.
Đáp án đúng: C

Bạn muốn đưa vị trí file về đầu và xóa trạng thái lỗi/EOF; dùng hàm nào?
A. Dùng clearerr() trên stream đã mở.
B. Dùng fflush() trên stream đã mở.
C. Dùng rewind() trên stream đã mở.
D. Dùng fread() trên stream đã mở.
Đáp án đúng: C

Một stream đầu ra có dữ liệu còn trong bộ đệm; hành động fflush(stream) nhằm điều gì?
A. Yêu cầu đóng stream và giải phóng FILE*.
B. Yêu cầu ghi dữ liệu đang đệm ra nơi nhận.
C. Yêu cầu tự xóa nội dung đã ghi trên đĩa.
D. Yêu cầu đổi chế độ tệp sang dạng nhị phân.
Đáp án đúng: B

Bạn gọi fclose(stream) và nhận EOF; nên hiểu thế nào?
A. Tệp đã được đóng thành công theo chuẩn.
B. Con trỏ stream đang ở đúng cuối tệp.
C. Đã ghi số phần tử ít hơn số yêu cầu.
D. Việc đóng hoặc flush có lỗi cần xử lý.
Đáp án đúng: D

Muốn xóa một tệp bằng giao diện chuẩn C khi có đường dẫn hợp lệ; dùng hàm nào?
A. Dùng remove() với tên tệp cần xóa.
B. Dùng rename() với tên tệp cần xóa.
C. Dùng rewind() với tên tệp cần xóa.
D. Dùng freopen() với tên tệp cần xóa.
Đáp án đúng: A

Bạn muốn cấp phát vùng nhớ heap cho n byte nhưng chưa cần đặt giá trị ban đầu; dùng gì?
A. Dùng calloc(n) rồi kiểm tra kết quả.
B. Dùng free(n) rồi kiểm tra kết quả.
C. Dùng malloc(n) rồi kiểm tra kết quả.
D. Dùng realloc(n) rồi kiểm tra kết quả.
Đáp án đúng: C

Sau malloc(128) thành công, nội dung 128 byte mới cấp phát được đảm bảo ra sao?
A. Mỗi byte được khởi tạo bằng giá trị zero.
B. Mỗi byte được khởi tạo bằng giá trị 255.
C. Mỗi byte được sao chép từ heap lần trước.
D. Giá trị ban đầu của các byte không xác định.
Đáp án đúng: D

Bạn muốn cấp phát m phần tử kích thước s và khởi tạo tất cả bit bằng 0; hàm nào phù hợp?
A. Dùng malloc(m,s) và kiểm tra NULL.
B. Dùng realloc(m,s) và kiểm tra NULL.
C. Dùng calloc(m,s) và kiểm tra NULL.
D. Dùng free(m,s) và kiểm tra NULL.
Đáp án đúng: C

Một realloc(ptr,new_size) trả NULL khi yêu cầu kích thước dương; vùng ptr ban đầu ra sao?
A. Đã được free và không thể truy cập nữa.
B. Đã được chuyển sang một vùng có n byte 0.
C. Vẫn hợp lệ, chưa bị giải phóng vì lần này lỗi.
D. Đã tự thay đổi độ dài nhưng không trả địa chỉ.
Đáp án đúng: C

Bạn thấy mã gọi free(NULL) trong nhánh dọn dẹp; chuẩn C quy định gì?
A. Lời gọi hợp lệ và không có tác dụng gì.
B. Lời gọi luôn phát sinh lỗi truy cập bộ nhớ.
C. Lời gọi sẽ giải phóng toàn bộ heap của app.
D. Lời gọi bắt buộc đặt errno thành EINVAL.
Đáp án đúng: A

Một chuỗi "123xyz" cần chuyển phần số nguyên đầu và xác định nơi dừng parse; dùng gì?
A. Dùng strtol() kèm con trỏ endptr.
B. Dùng atoi() kèm con trỏ endptr.
C. Dùng abs() kèm con trỏ endptr.
D. Dùng div() kèm con trỏ endptr.
Đáp án đúng: A

Muốn phát hiện giá trị quá lớn khi gọi strtol() trên chuỗi số; nên kiểm tra gì?
A. Chỉ kiểm tra độ dài chuỗi trước khi parse.
B. Kiểm tra errno bằng ERANGE cùng kết quả parse.
C. Chỉ kiểm tra đầu ra có khác số 0 hay không.
D. Chỉ kiểm tra kết quả so với RAND_MAX.
Đáp án đúng: B

Một chương trình dùng atoi() để parse số nhập từ user và cần phân biệt lỗi với số 0; hạn chế nào?
A. atoi() luôn đặt errno mỗi khi nhập số 0.
B. atoi() luôn trả endptr của phần còn lại.
C. atoi() tự bỏ qua mọi tràn số có kiểm soát.
D. atoi() không cung cấp cách báo lỗi tin cậy.
Đáp án đúng: D

Bạn cần sắp xếp một mảng các struct theo điểm số, dùng hàm chuẩn C nào?
A. Dùng qsort() và comparator phù hợp.
B. Dùng bsearch() và comparator phù hợp.
C. Dùng memcpy() và comparator phù hợp.
D. Dùng strcoll() và comparator phù hợp.
Đáp án đúng: A

Comparator cho qsort() trả số âm khi phần tử thứ nhất nhỏ hơn phần tử thứ hai; kết quả dương thể hiện gì?
A. Phần tử thứ nhất bằng phần tử thứ hai.
B. Phần tử thứ nhất đứng sau theo thứ tự chọn.
C. Phần tử thứ nhất luôn phải đổi sang NULL.
D. Thao tác sắp xếp đã hoàn thành thành công.
Đáp án đúng: B

Một mảng đã được sắp xếp theo cùng comparator, bạn muốn tìm khóa; dùng hàm nào?
A. Dùng qsort() trên dãy đã được sắp xếp.
B. Dùng strstr() trên dãy đã được sắp xếp.
C. Dùng memmove() trên dãy đã được sắp xếp.
D. Dùng bsearch() trên dãy đã được sắp xếp.
Đáp án đúng: D

Khi bsearch() không tìm thấy phần tử phù hợp, nó trả về gì?
A. Trả EOF nếu khóa cần tìm không tồn tại.
B. Trả -1 nếu khóa cần tìm không tồn tại.
C. Trả phần tử cuối nếu khóa cần tìm không có.
D. Trả NULL nếu khóa cần tìm không tồn tại.
Đáp án đúng: D

Một chương trình cần đăng ký hàm dọn dẹp chạy khi exit() kết thúc bình thường; dùng gì?
A. Dùng abort() để đăng ký hàm cleanup.
B. Dùng getenv() để đăng ký hàm cleanup.
C. Dùng atexit() để đăng ký hàm cleanup.
D. Dùng system() để đăng ký hàm cleanup.
Đáp án đúng: C

Bạn muốn kết thúc ứng dụng và thực hiện các handler atexit đã đăng ký; dùng gì?
A. Gọi abort() với mã trạng thái phù hợp.
B. Gọi exit() với mã trạng thái phù hợp.
C. Gọi _Exit() với mã trạng thái phù hợp.
D. Gọi assert() với mã trạng thái phù hợp.
Đáp án đúng: B

Bạn muốn truy cập một biến môi trường bằng tên trong C chuẩn; dùng hàm nào?
A. Dùng setenv() rồi kiểm tra NULL.
B. Dùng putenv() rồi kiểm tra NULL.
C. Dùng getenv() rồi kiểm tra NULL.
D. Dùng getcwd() rồi kiểm tra NULL.
Đáp án đúng: C

Bạn muốn sinh số giả ngẫu nhiên với hàm rand(); giá trị trả về nằm trong khoảng nào?
A. Từ 0 đến RAND_MAX, gồm cả hai biên.
B. Từ 1 đến RAND_MAX, gồm cả hai biên.
C. Từ 0 đến INT_MAX, gồm cả hai biên.
D. Từ 1 đến INT_MAX, gồm cả hai biên.
Đáp án đúng: A

Khi cần khởi tạo seed cho chuỗi số do rand() tạo, dùng hàm nào?
A. Dùng strtod() trước chuỗi lời gọi rand().
B. Dùng strtol() trước chuỗi lời gọi rand().
C. Dùng srand() trước chuỗi lời gọi rand().
D. Dùng srand48() như một hàm chuẩn ISO C.
Đáp án đúng: C

Một ứng dụng muốn dùng rand() để tạo token xác thực bí mật; nhận định nào đúng?
A. Không nên dùng rand() cho dữ liệu cần mật mã.
B. Có thể dùng rand() vì seed khó đoán mặc định.
C. Có thể dùng rand() vì RAND_MAX đủ cho mọi khóa.
D. Nên dùng rand() nếu lấy số lần gọi đủ lớn.
Đáp án đúng: A

Một hàm trong ctype.h kiểm tra chữ số thập phân theo locale C; hàm nào?
A. Dùng isalpha() để kiểm tra ký tự số.
B. Dùng isdigit() để kiểm tra ký tự số.
C. Dùng isspace() để kiểm tra ký tự số.
D. Dùng ispunct() để kiểm tra ký tự số.
Đáp án đúng: B

Bạn cần kiểm tra ký tự đầu vào là chữ cái hoặc chữ số; hàm nào phù hợp?
A. Dùng isalpha() để phân loại ký tự.
B. Dùng isalnum() để phân loại ký tự.
C. Dùng isdigit() để phân loại ký tự.
D. Dùng isspace() để phân loại ký tự.
Đáp án đúng: B

Một chương trình chuyển ký tự sang chữ thường theo locale hiện tại; dùng hàm nào?
A. Dùng toupper() với giá trị đầu vào hợp lệ.
B. Dùng islower() với giá trị đầu vào hợp lệ.
C. Dùng tolower() với giá trị đầu vào hợp lệ.
D. Dùng isupper() với giá trị đầu vào hợp lệ.
Đáp án đúng: C

Khi gọi isalpha(c) với plain char có thể âm, nên xử lý đầu vào thế nào?
A. Ép thành signed char hoặc truyền EOF.
B. Ép thành short tùy ý hoặc truyền EOF.
C. Ép thành long tùy ý hoặc truyền EOF.
D. Ép thành unsigned char hoặc truyền EOF.
Đáp án đúng: D

Một hàm toán học cần lấy độ lớn của số thực âm dạng double; chọn gì?
A. Dùng abs() với tham số kiểu double.
B. Dùng fabs() với tham số kiểu double.
C. Dùng labs() với tham số kiểu double.
D. Dùng llabs() với tham số kiểu double.
Đáp án đúng: B

Bạn muốn tính phần dư dấu phẩy động theo phép chia lấy phần nguyên về 0; chọn hàm nào?
A. Dùng fmod() với hai số thực phù hợp.
B. Dùng remainder() với hai số thực phù hợp.
C. Dùng modf() với hai số thực phù hợp.
D. Dùng frexp() với hai số thực phù hợp.
Đáp án đúng: A

Với x=-1.7, floor(x) trả về giá trị nào?
A. Trả -2 vì làm tròn về âm vô cùng.
B. Trả -1 vì làm tròn về âm vô cùng.
C. Trả -1 vì làm tròn về dương vô cùng.
D. Trả -2 vì làm tròn về dương vô cùng.
Đáp án đúng: A

Với x=-1.7, trunc(x) trả về giá trị nào?
A. Trả -2 vì cắt phần lẻ theo hướng về 0.
B. Trả -1 vì cắt phần lẻ theo hướng về 0.
C. Trả -1 vì làm tròn theo hướng âm vô cùng.
D. Trả -2 vì làm tròn theo hướng dương vô cùng.
Đáp án đúng: B

Bạn muốn kiểm tra một double đang là NaN thay vì so sánh với chính nó; dùng macro nào?
A. Dùng isfinite() trên giá trị cần kiểm tra.
B. Dùng isinf() trên giá trị cần kiểm tra.
C. Dùng isnan() trên giá trị cần kiểm tra.
D. Dùng isless() trên giá trị cần kiểm tra.
Đáp án đúng: C

Hàm modf(x,&whole) có công dụng chính gì?
A. Tách phần mũ và mantissa của số thực.
B. Tách phần nguyên và phần lẻ của số thực.
C. Tính căn bậc hai của một số thực.
D. Tính phần dư chia theo quy tắc fmod.
Đáp án đúng: B

Hàm frexp(x,&exp) hữu ích cho yêu cầu nào?
A. Tách phần nguyên và phần lẻ thập phân.
B. Tách phần định trị và số mũ cơ số 2.
C. Tính phần dư theo phép chia nguyên.
D. Tính căn bậc hai và giá trị tuyệt đối.
Đáp án đúng: B

Một thời điểm hiện tại cần lưu vào time_t bằng API chuẩn C; dùng gì?
A. Gọi clock(NULL) rồi kiểm tra lỗi.
B. Gọi difftime(NULL) rồi kiểm tra lỗi.
C. Gọi time(NULL) rồi kiểm tra lỗi.
D. Gọi mktime(NULL) rồi kiểm tra lỗi.
Đáp án đúng: C

Bạn muốn lấy các trường giờ, phút, ngày theo giờ địa phương từ time_t; chọn hàm nào?
A. Dùng gmtime() để đổi sang struct tm.
B. Dùng difftime() để đổi sang struct tm.
C. Dùng strftime() để đổi sang struct tm.
D. Dùng localtime() để đổi sang struct tm.
Đáp án đúng: D

Bạn muốn phân rã time_t thành ngày giờ UTC thay cho giờ địa phương; dùng gì?
A. Dùng localtime() để nhận cấu trúc UTC.
B. Dùng mktime() để nhận cấu trúc UTC.
C. Dùng gmtime() để nhận cấu trúc UTC.
D. Dùng asctime() để nhận cấu trúc UTC.
Đáp án đúng: C

Có hai giá trị time_t và bạn muốn hiệu thời gian theo giây dạng double; dùng gì?
A. Dùng strftime() với hai mốc time_t.
B. Dùng difftime() với hai mốc time_t.
C. Dùng localtime() với hai mốc time_t.
D. Dùng mktime() với hai mốc time_t.
Đáp án đúng: B

Một struct tm biểu diễn thời gian địa phương cần đổi ngược sang time_t; chọn gì?
A. Dùng gmtime() với struct tm đầu vào.
B. Dùng strftime() với struct tm đầu vào.
C. Dùng mktime() với struct tm đầu vào.
D. Dùng difftime() với struct tm đầu vào.
Đáp án đúng: C

Trong struct tm do localtime() trả về, tm_mon biểu diễn tháng theo cách nào?
A. Giá trị từ 1 đến 12 cho tháng 1 đến 12.
B. Giá trị từ 0 đến 12 cho tháng 1 đến 12.
C. Giá trị từ 1 đến 11 cho tháng 1 đến 12.
D. Giá trị từ 0 đến 11 cho tháng 1 đến 12.
Đáp án đúng: D

Trong struct tm, trường tm_year được diễn giải như thế nào?
A. Số năm tính từ mốc 1900 của lịch.
B. Năm đầy đủ như 2026 trong lịch.
C. Số năm tính từ mốc 1970 của lịch.
D. Số năm tính từ mốc 2000 của lịch.
Đáp án đúng: A

Bạn gọi strftime() nhưng buffer không đủ để chứa kết quả hoàn chỉnh; hàm trả về gì?
A. Trả EOF khi chuỗi định dạng không vừa.
B. Trả NULL khi chuỗi định dạng không vừa.
C. Trả -1 khi chuỗi định dạng không vừa.
D. Trả 0 khi chuỗi định dạng không vừa.
Đáp án đúng: D

Một chương trình đo CPU time dùng clock(); đơn vị trả về được chuyển sang giây bằng gì?
A. Chia chênh lệch clock_t cho CLOCKS_PER_SEC.
B. Chia chênh lệch time_t cho CLOCKS_PER_SEC.
C. Nhân chênh lệch clock_t với CLOCKS_PER_SEC.
D. Nhân chênh lệch time_t với CLOCKS_PER_SEC.
Đáp án đúng: A

Một hàm thư viện báo lỗi bằng errno; khi nào bạn nên lưu errno để chẩn đoán?
A. Trước mỗi hàm dù chưa biết trạng thái trả về.
B. Chỉ khi một lời gọi khác đã thay đổi errno.
C. Sau khi đã gọi nhiều hàm ghi log khác nhau.
D. Sau khi hàm báo lỗi và trước lời gọi khác.
Đáp án đúng: D

Một hàm thành công nhưng errno vẫn là giá trị từ thao tác trước; cần hiểu gì?
A. Mọi lời gọi thành công đều buộc errno bằng 0.
B. Thành công không có nghĩa errno đã được reset.
C. Giá trị errno cũ luôn có nghĩa thao tác vừa lỗi.
D. errno chỉ được cập nhật trong các hàm stdio.
Đáp án đúng: B

Bạn muốn in giá trị size_t bằng printf theo định dạng chuẩn C99 trở lên; dùng gì?
A. Dùng định dạng %ld cho kiểu size_t.
B. Dùng định dạng %zu cho kiểu size_t.
C. Dùng định dạng %d cho kiểu size_t.
D. Dùng định dạng %p cho kiểu size_t.
Đáp án đúng: B

Khi cần biết giới hạn giá trị double lớn nhất hữu hạn của triển khai; macro nào phù hợp?
A. Dùng DBL_MAX khai báo trong float.h.
B. Dùng FLT_MAX khai báo trong float.h.
C. Dùng LDBL_MAX khai báo trong float.h.
D. Dùng INT_MAX khai báo trong limits.h.
Đáp án đúng: A

Một chương trình có assert(x>0) chứa tác dụng phụ thay đổi state; vì sao đây là thiết kế rủi ro?
A. assert luôn được chạy hai lần ở mọi bản Release.
B. assert có thể bị bỏ khi NDEBUG được định nghĩa.
C. assert luôn tự ghi các thay đổi vào database.
D. assert luôn giữ lại biểu thức dù giá trị sai.
Đáp án đúng: B

Khi dùng setlocale(LC_NUMERIC,...) trong chương trình, khía cạnh nào có thể thay đổi?
A. Quy ước dấu thập phân trong chuyển đổi số.
B. Số byte của kiểu double trong bộ nhớ.
C. Cách phép toán cộng số nguyên hoạt động.
D. Kích thước con trỏ FILE* của chương trình.
Đáp án đúng: A

Bạn muốn nhận tín hiệu và đánh dấu trạng thái bằng biến hợp lệ cho signal handler đơn giản; kiểu nào phù hợp?
A. Dùng volatile double cho cờ trạng thái.
B. Dùng volatile sig_atomic_t cho cờ trạng thái.
C. Dùng unsigned long long cho cờ trạng thái.
D. Dùng struct tm cho cờ trạng thái.
Đáp án đúng: B

Một hàm variadic tự viết phải lấy các tham số sau tham số cuối có tên; bộ API nào phù hợp?
A. Dùng va_open, va_read và va_close từ stdarg.h.
B. Dùng arg_start, arg_get và arg_end từ stdarg.h.
C. Dùng argc_start, argc_next và argc_end từ stdarg.h.
D. Dùng va_start, va_arg và va_end từ stdarg.h.
Đáp án đúng: D

Một chương trình in số nguyên int64_t cần định dạng printf phù hợp và có tính di động; dùng gì?
A. Dùng macro PRId64 từ inttypes.h trong format.
B. Dùng macro INT64_MAX từ stdint.h trong format.
C. Dùng macro DBL_DIG từ float.h trong format.
D. Dùng macro SIZE_MAX từ stdint.h trong format.
Đáp án đúng: A

Một chuỗi lỗi cần đưa ra stderr thay vì stdout; lời gọi chuẩn C nào phù hợp?
A. Dùng fprintf(stderr,...) với format hợp lệ.
B. Dùng printf(stdout,...) với format hợp lệ.
C. Dùng sprintf(stderr,...) với format hợp lệ.
D. Dùng fscanf(stderr,...) với format hợp lệ.
Đáp án đúng: A

Khi fopen() thành công nhưng sau đó dùng FILE* không đóng; rủi ro nào cần xét?
A. Tất cả file trên hệ thống sẽ mất dữ liệu.
B. Mọi lần fopen tiếp theo đều chắc chắn thất bại.
C. Rò tài nguyên stream cho đến khi được dọn.
D. Bộ nhớ dữ liệu được đặt lại tự động về 0.
Đáp án đúng: C

Một chương trình muốn kiểm tra ký tự đầu vào có thuộc chữ số hệ 16 hay không; dùng gì?
A. Dùng isalnum() để phân loại ký tự.
B. Dùng ispunct() để phân loại ký tự.
C. Dùng isxdigit() để phân loại ký tự.
D. Dùng isspace() để phân loại ký tự.
Đáp án đúng: C

Hàm fputs("abc",stream) trả EOF; cách hiểu phù hợp là gì?
A. Đã ghi xong toàn bộ chuỗi thành công.
B. Đã đi tới vị trí cuối của stream.
C. Đã ghi đúng ba byte vào stream.
D. Đã có lỗi ghi dữ liệu ra stream.
Đáp án đúng: D

Một chương trình dùng fgetpos() để lưu trạng thái vị trí file; muốn đặt lại theo giá trị đã lưu nên dùng gì?
A. Dùng ftell() với đối tượng fpos_t đã lưu.
B. Dùng fseek() với đối tượng fpos_t đã lưu.
C. Dùng rewind() với đối tượng fpos_t đã lưu.
D. Dùng fsetpos() với đối tượng fpos_t đã lưu.
Đáp án đúng: D

Một chương trình cần thao tác trên số nguyên tuyệt đối kiểu long; chọn hàm nào?
A. Dùng abs() với giá trị kiểu long.
B. Dùng labs() với giá trị kiểu long.
C. Dùng fabs() với giá trị kiểu long.
D. Dùng llabs() với giá trị kiểu long.
Đáp án đúng: B

Bạn gọi abs(INT_MIN) trong một hệ thống mà |INT_MIN| không biểu diễn được trong int; kết quả ra sao?
A. Giá trị luôn được bão hòa thành INT_MAX.
B. Hàm luôn tự nâng kết quả lên kiểu long long.
C. Hành vi không xác định vì kết quả vượt kiểu int.
D. Hàm luôn tự trả về 0 để báo tràn số.
Đáp án đúng: C

Một chương trình muốn format tm thành chuỗi "2026-12-17" trong buffer giới hạn; hàm nào phù hợp?
A. Dùng strftime() với mẫu định dạng thời gian.
B. Dùng localtime() với mẫu định dạng thời gian.
C. Dùng difftime() với mẫu định dạng thời gian.
D. Dùng mktime() với mẫu định dạng thời gian.
Đáp án đúng: A
