Khi lựa chọn một hàm thư viện chuẩn C cho một tác vụ mới, bạn kiểm tra header, kiểu tham số, giá trị trả về và tiền điều kiện từ tài liệu chuẩn như thế nào?
Bạn phân biệt những chức năng do thư viện chuẩn C bảo đảm với các phần mở rộng riêng của hệ điều hành hoặc trình biên dịch ra sao?
Một chương trình phải chạy trên cả hệ thống nhúng lẫn máy tính cá nhân, bạn kiểm tra mức hỗ trợ thư viện chuẩn và khả năng thiếu chức năng của từng môi trường như thế nào?
Bạn giải thích vai trò của các header stdio.h, stdlib.h, string.h, ctype.h, math.h và time.h qua ví dụ xử lý dữ liệu nhập từ tệp như thế nào?
Một nhóm dùng tên hàm POSIX vì tưởng thuộc ISO C, bạn thiết lập tiêu chí xác minh nguồn gốc API và chọn phương án thay thế có tính khả chuyển ra sao?
Bạn phân tích sự khác biệt giữa lỗi lập trình vi phạm tiền điều kiện hàm, kết quả hợp lệ nhưng đặc biệt và lỗi được hàm báo qua giá trị trả về như thế nào?
Một hàm trả con trỏ hoặc NULL trong nhiều tình huống, bạn xây dựng quy tắc phân biệt không tìm thấy với lỗi thực thi dựa trên hợp đồng của hàm ra sao?
Bạn sử dụng sizeof, size_t và ptrdiff_t để tính độ lớn vùng nhớ và hiệu hai con trỏ một cách đúng kiểu như thế nào?
Khi chiều dài dữ liệu từ nguồn ngoài được lưu bằng kiểu signed, bạn kiểm tra trước khi chuyển sang size_t để cấp phát hoặc sao chép như thế nào?
Bạn giải thích các giới hạn của CHAR_BIT và kiểu unsigned char khi thao tác biểu diễn byte trên những nền tảng C khác nhau như thế nào?
Bạn lựa chọn các macro trong limits.h, float.h và stdint.h để tránh giả định độ rộng hoặc miền giá trị của kiểu số như thế nào?
Một hệ thống cần in và đọc kiểu int64_t trên nhiều kiến trúc, bạn dùng các macro định dạng trong inttypes.h để giữ tính khả chuyển ra sao?
Bạn xác định thời điểm cần dùng assert để bắt lỗi bất biến nội bộ và thời điểm cần xử lý đầu vào xấu bằng nhánh lỗi bình thường như thế nào?
Một thư viện trả mã lỗi qua errno, bạn xác định thời điểm cần đọc errno và vì sao không nên suy ra lỗi chỉ từ một giá trị errno cũ như thế nào?
Bạn xây dựng quy ước nhất quán về mã lỗi, con trỏ lỗi và quyền sở hữu tài nguyên khi nhiều hàm thư viện chuẩn được gọi nối tiếp như thế nào?
Bạn xác định kích thước cần cấp phát cho một mảng n phần tử kích thước s byte và kiểm tra phép nhân có thể tràn size_t như thế nào?
Một hàm malloc trả NULL khi cần vùng nhớ, bạn thiết kế nhánh lỗi để không dùng con trỏ chưa hợp lệ và không làm mất tài nguyên đã có ra sao?
Bạn phân tích sự khác nhau giữa malloc và calloc về số tham số, trạng thái byte khởi tạo và nguy cơ tràn phép nhân dung lượng như thế nào?
Một vùng nhớ được cấp phát cho kiểu struct, bạn quyết định khi nào có thể dùng calloc và khi nào cần gán từng trường thay vì giả định mọi bit 0 là giá trị logic cần thiết như thế nào?
Bạn xác định cách dùng realloc khi mở rộng bộ đệm mà vẫn giữ được con trỏ cũ nếu yêu cầu cấp phát mới thất bại ra sao?
Một chương trình gọi realloc với kích thước bằng 0 để giải phóng bộ nhớ, bạn phân tích vấn đề tính khả chuyển giữa các phiên bản chuẩn C và phương án an toàn hơn như thế nào?
Bạn thiết kế chiến lược tăng dung lượng bộ đệm đọc dữ liệu dài mà tránh phép cộng hoặc nhân kích thước bị tràn ra sao?
Một hàm nhận con trỏ trỏ vào vùng nhớ do caller sở hữu, bạn xác định bên nào phải free và vòng đời hợp lệ của con trỏ như thế nào?
Bạn phân tích lỗi double free và use-after-free trong luồng xử lý lỗi gồm nhiều lần cấp phát và giải phóng như thế nào?
Bạn xác định những điều kiện để lời gọi free hợp lệ và cách đặt lại con trỏ sau khi giải phóng giúp giảm rủi ro trong phạm vi biến nào như thế nào?
Một vùng nhớ được tạo trên stack rồi truyền vào free, bạn giải thích cách xác minh nguồn gốc vùng nhớ và ranh giới hàm giải phóng ra sao?
Khi hàm cấp phát trả vùng nhớ với yêu cầu alignment đặc biệt, bạn đánh giá điều kiện kích thước và phương án giải phóng đối với aligned_alloc như thế nào?
Một chương trình truyền kết quả phép cộng số phần tử vào malloc mà không kiểm tra tràn, bạn xây dựng bước xác minh số byte trước khi gọi thư viện ra sao?
Bạn xác định khác biệt giữa dung lượng đã cấp phát, số byte dữ liệu hợp lệ và kích thước của kiểu con trỏ khi thiết kế API xử lý buffer như thế nào?
Một hàm nhận con trỏ đến bộ đệm và độ dài, bạn lựa chọn kiểu dữ liệu, cách kiểm tra NULL và giới hạn đọc ghi để hợp đồng hàm rõ ràng như thế nào?
Bạn phân biệt memcpy và memmove theo yêu cầu vùng nguồn và vùng đích có thể chồng lấn khi dịch các phần tử trong mảng như thế nào?
Một mảng byte cần xóa phần đầu bằng cách dồn các phần tử còn lại lên trước, bạn xác định trường hợp phải dùng memmove thay vì memcpy ra sao?
Bạn thiết kế phép sao chép bằng memcpy khi độ dài tính từ hai phần dữ liệu để tránh ghi vượt bộ đệm đích như thế nào?
Bạn phân tích vì sao memcmp phù hợp với chuỗi byte nhị phân nhưng không luôn phù hợp để kiểm tra thứ tự số nguyên có nhiều byte như thế nào?
Một chương trình so sánh hai cấu trúc bằng memcmp nhưng kết quả thay đổi do padding, bạn xác định cách so sánh các trường có ý nghĩa thay thế ra sao?
Bạn sử dụng memchr để tìm byte phân cách trong gói tin có chứa byte 0 và kiểm soát giới hạn tìm kiếm như thế nào?
Một chương trình dùng memset để đưa toàn bộ object về byte 0, bạn đánh giá khi nào cách này phù hợp và khi nào không thể suy ra giá trị của mọi kiểu dữ liệu như thế nào?
Bạn xác định giới hạn của việc dùng memset để xóa mật khẩu khỏi bộ nhớ khi trình biên dịch có thể tối ưu thao tác ghi không còn quan sát được như thế nào?
Một lập trình viên truyền độ dài từ nguồn không đáng tin vào memcpy trước khi kiểm tra kích thước đích, bạn thiết kế trình tự kiểm tra và xử lý lỗi như thế nào?
Bạn giải thích cách hàm strlen tìm kết thúc chuỗi và hậu quả khi vùng nhớ không có byte kết thúc bằng 0 trong phạm vi truy cập hợp lệ ra sao?
Một khung dữ liệu có số byte cố định nhưng được xử lý bằng strlen, bạn thiết kế lại giao diện để giữ đúng độ dài kể cả khi dữ liệu chứa byte 0 như thế nào?
Bạn phân biệt độ dài chuỗi tính bằng strlen với dung lượng mảng chứa chuỗi và số byte UTF-8 của ký tự hiển thị như thế nào?
Khi dùng strcpy để sao chép chuỗi, bạn xác định cách chứng minh vùng đích đủ chỗ cho dữ liệu và byte kết thúc ra sao?
Một ứng dụng cắt chuỗi vào bộ đệm cố định bằng strncpy rồi đưa thẳng cho printf, bạn xử lý nguy cơ không có byte kết thúc như thế nào?
Bạn phân tích hành vi đệm byte 0 của strncpy khi nguồn ngắn và lý do nó không phải hàm giới hạn sao chép chuỗi tổng quát lý tưởng như thế nào?
Bạn xây dựng phép nối chuỗi với strcat hoặc strncat sao cho giới hạn dung lượng tính cả nội dung đích hiện tại và byte kết thúc như thế nào?
Một lập trình viên truyền kích thước toàn bộ buffer vào strncat thay vì dung lượng trống, bạn chỉ ra cách tính đối số đúng từ trạng thái bộ đệm ra sao?
Bạn so sánh strcmp và strncmp khi kiểm tra tiền tố hoặc so sánh định danh đầy đủ, và giải thích vì sao so sánh n byte có thể bỏ sót phần đuôi như thế nào?
Bạn phân tích vì sao giá trị trả về của strcmp chỉ cần xét dấu âm, bằng 0 hoặc dương thay vì trông đợi đúng -1 hay 1 như thế nào?
Bạn sử dụng strchr và strrchr để tách phần tên và phần mở rộng của đường dẫn, đồng thời kiểm tra kết quả khi không thấy dấu phân cách như thế nào?
Một hàm tìm chuỗi con bằng strstr được gọi với chuỗi tìm rỗng, bạn giải thích kết quả theo hợp đồng chuẩn và tác động lên vòng lặp tìm kiếm ra sao?
Bạn kết hợp strspn, strcspn và strpbrk để xác định các đoạn ký tự hợp lệ hoặc vị trí dấu phân tách trong đầu vào như thế nào?
Một bộ tách token dùng strtok bị gọi lồng nhau bởi hai quy trình phân tích cú pháp, bạn đánh giá trạng thái nội bộ và cách tránh nhiễu kết quả ra sao?
Bạn phân biệt hành vi strtok khi gặp nhiều dấu phân cách liên tiếp với yêu cầu bảo toàn các trường rỗng của tệp CSV như thế nào?
Một chuỗi đầu vào nằm trong vùng chỉ đọc nhưng được truyền cho strtok, bạn xác định nguy cơ sửa đổi dữ liệu và phương án xử lý ra sao?
Bạn thiết kế hàm phân tích bản ghi chứa dấu phân cách và chuỗi trích dẫn mà không phụ thuộc vào strtok khi cần giữ nguyên các trường rỗng như thế nào?
Bạn giải thích sự khác nhau giữa strcpy, memcpy và phép gán con trỏ khi muốn sao chép dữ liệu, bản thân chuỗi hay chỉ tham chiếu như thế nào?
Một chương trình lưu chuỗi do người dùng nhập rồi so sánh bằng memcmp với toàn bộ dung lượng buffer, bạn sửa tiêu chí độ dài so sánh như thế nào?
Bạn đánh giá khi nào cần dùng strcoll thay vì strcmp để sắp xếp văn bản theo quy tắc locale của người dùng như thế nào?
Bạn sử dụng strxfrm trong quá trình sắp xếp nhiều chuỗi theo locale và dự trù kích thước bộ đệm biến đổi ra sao?
Bạn xây dựng cách phát hiện và xử lý giá trị NULL trả về từ strchr, strstr hoặc memchr mà không tính hiệu con trỏ không hợp lệ như thế nào?
Một chương trình dùng sprintf để ghép log vào bộ đệm có giới hạn, bạn chuyển sang snprintf và kiểm tra kết quả báo độ dài cần thiết ra sao?
Bạn phân tích cách snprintf xử lý giới hạn n, byte kết thúc và giá trị trả về khi chuỗi đầu ra dài hơn không gian sẵn có như thế nào?
Bạn giải thích cách phân biệt thông báo lỗi định dạng với trường hợp đầu ra bị cắt khi xử lý giá trị trả về của snprintf như thế nào?
Một chương trình truyền chuỗi người dùng làm đối số format cho printf, bạn giải thích rủi ro format string và cách đưa dữ liệu vào đối số thông thường ra sao?
Bạn sử dụng các chỉ định định dạng của printf cho size_t, ptrdiff_t và kiểu số nguyên có độ rộng cố định sao cho không dựa vào độ rộng long của máy như thế nào?
Bạn đánh giá tác động của độ chính xác, độ rộng trường và dấu khi định dạng số thực bằng printf để đối chiếu kết quả giữa các môi trường như thế nào?
Một chương trình in con trỏ bằng định dạng số nguyên thông thường, bạn xác định định dạng dành cho con trỏ và kiểu đối số phù hợp ra sao?
Bạn thiết kế bộ ghi thông điệp hỗ trợ tham số biến đổi bằng va_list và vsnprintf mà vẫn tuân thủ vòng đời va_start, va_copy và va_end như thế nào?
Một hàm nhận số lượng tham số thay đổi nhưng đọc kiểu không khớp với kiểu thực sự được truyền, bạn phân tích rủi ro và quy tắc default argument promotions như thế nào?
Bạn giải thích vì sao scanf cần địa chỉ của biến để nhận kết quả và vì sao kiểu con trỏ phải khớp với chỉ định chuyển đổi như thế nào?
Một chương trình đọc chuỗi bằng scanf với %s vào mảng nhỏ, bạn bổ sung độ rộng trường để tránh ghi tràn và kiểm tra kết quả nhận được như thế nào?
Bạn lựa chọn fgets thay cho scanf khi cần đọc nguyên dòng có khoảng trắng và xử lý dòng dài hơn bộ đệm như thế nào?
Một lần gọi fgets trả NULL, bạn dùng trạng thái EOF, lỗi của stream và giá trị buffer để phân biệt nguyên nhân như thế nào?
Bạn xây dựng quy trình bỏ ký tự xuống dòng do fgets đọc được mà không nhầm trường hợp dòng dài bị chia thành nhiều lần đọc như thế nào?
Một chương trình dùng sscanf để phân tích bản ghi nhiều trường, bạn kiểm tra số phép gán thành công và phát hiện ký tự thừa sau phần hợp lệ như thế nào?
Bạn so sánh atoi với strtol khi dữ liệu số có thể sai định dạng hoặc vượt miền kiểu đích như thế nào?
Bạn dùng strtol để phân tích một số nguyên từ chuỗi và kiểm tra endptr nhằm phát hiện trường hợp không có chữ số hợp lệ như thế nào?
Khi gọi strtol, bạn thiết lập errno và kiểm tra ERANGE thế nào để phân biệt kết quả chạm giới hạn với lỗi vượt miền như thế nào?
Một chuỗi nhập có khoảng trắng ở đầu, dấu âm và hậu tố đơn vị, bạn thiết kế phép phân tích strtol để cho phép đúng phần cú pháp mong muốn ra sao?
Bạn phân biệt việc truyền base bằng 0 và base cố định vào strtol khi phần đầu chuỗi có ký hiệu biểu diễn cơ số như thế nào?
Một đầu vào âm được truyền cho strtoul rồi dùng làm số lượng phần tử, bạn đánh giá kết quả chuyển đổi và cách từ chối giá trị âm theo quy tắc nghiệp vụ như thế nào?
Bạn chọn strtoimax hoặc strtoumax cho số nguyên có độ rộng lớn và kiểm tra kiểu đích sau chuyển đổi như thế nào?
Một chương trình đổi long sang int sau strtol mà không kiểm tra tiếp, bạn xác định bước so sánh với INT_MIN và INT_MAX cần thiết ra sao?
Bạn xây dựng parser đọc số thập phân bằng strtod và phát hiện đầu vào không hợp lệ, tràn, hụt độ lớn hoặc hậu tố không mong muốn như thế nào?
Bạn phân tích ảnh hưởng của LC_NUMERIC đối với dấu thập phân khi strtod đọc đầu vào từ tệp cần định dạng bất biến như thế nào?
Một ứng dụng dùng atof để đọc tiền từ CSV rồi so sánh chính xác các số thực, bạn đánh giá vấn đề báo lỗi và biểu diễn số như thế nào?
Bạn phân biệt nan, infinity và các giá trị hữu hạn sau strtod khi ứng dụng chỉ cho phép số thông thường như thế nào?
Bạn chọn các hàm trong math.h để làm tròn lên, xuống, về 0 hoặc về số nguyên gần nhất theo yêu cầu tính toán như thế nào?
Bạn phân tích sự khác nhau giữa fmod và remainder đối với số thực âm và quy tắc chọn thương khi tính phần dư như thế nào?
Một hàm pow nhận số âm cùng số mũ không nguyên, bạn thiết kế kiểm tra miền giá trị và quan sát báo lỗi toán học như thế nào?
Bạn sử dụng isnan, isfinite và fpclassify để kiểm soát dữ liệu kết quả phép tính trước khi so sánh hoặc xuất ra tệp như thế nào?
Bạn đánh giá khi nào errno có ý nghĩa đối với hàm toán học và khi nào cần tham khảo math_errhandling hoặc ngoại lệ dấu phẩy động như thế nào?
Một phép cộng số thực tích lũy qua nhiều bản ghi gây sai số, bạn lựa chọn cách trình bày độ chính xác và kiểm thử sai số thay vì so sánh == ra sao?
Bạn sử dụng các macro từ float.h và limits.h để tạo bộ test gần biên của phép chuyển đổi số như thế nào?
Một chương trình cần xử lý int và double dưới dạng văn bản nhưng locale máy thay đổi, bạn xây dựng giao thức định dạng và đọc lại nhất quán ra sao?
Bạn giải thích ý nghĩa giá trị trả về của fopen và kiểm tra errno khi không mở được tệp theo quyền hoặc đường dẫn như thế nào?
Bạn chọn chế độ fopen đọc, ghi, nối thêm và cập nhật khi xây dựng công cụ biên tập tệp cấu hình như thế nào?
Một chương trình mở tệp bằng chế độ w dù cần bảo toàn dữ liệu cũ, bạn giải thích hậu quả và thiết kế lại luồng ghi an toàn như thế nào?
Bạn phân biệt chế độ text và binary khi fopen trên hệ thống có quy ước chuyển dòng hoặc biểu diễn tệp khác nhau như thế nào?
Một chương trình đọc cấu trúc nhị phân bằng fread với size và count, bạn kiểm tra giá trị trả về là số phần tử hoàn chỉnh như thế nào?
Bạn phân biệt việc fread trả ít phần tử vì đến cuối tệp với việc gặp lỗi đọc bằng feof và ferror như thế nào?
Một vòng lặp đọc tệp sử dụng while (!feof(stream)) và xử lý phần tử cuối hai lần, bạn sửa điều kiện lặp dựa vào kết quả hàm đọc ra sao?
Bạn thiết kế phép ghi bằng fwrite sao cho kiểm tra được số phần tử ghi thành công và xử lý trường hợp ghi thiếu như thế nào?
Một ứng dụng xuất dữ liệu xong rồi gọi fclose nhưng không kiểm tra kết quả, bạn đánh giá khả năng lỗi ghi bị phát hiện muộn và xử lý thế nào?
Bạn sử dụng fflush trên output stream để đồng bộ bộ đệm của thư viện, đồng thời giải thích giới hạn của nó so với bảo đảm dữ liệu đã được lưu bền vững như thế nào?
Bạn phân tích vì sao fflush trên input stream không nên được coi là hành vi khả chuyển của ISO C như thế nào?
Một chương trình dùng fgetc để đọc từng byte tệp, bạn chọn kiểu biến nhận kết quả để phân biệt mọi giá trị unsigned char và EOF ra sao?
Bạn sử dụng fputc và kiểm tra lỗi khi ghi dữ liệu byte, bao gồm byte 0, theo hợp đồng trả về như thế nào?
Một chương trình lưu đầu ra của getchar vào char rồi so sánh với EOF, bạn giải thích nguy cơ và cách sửa kiểu biến như thế nào?
Bạn so sánh fgets, fgetc và fread khi cần đọc tệp văn bản, dữ liệu nhị phân hoặc các dòng dài không xác định như thế nào?
Một tệp văn bản chứa byte 0 hoặc mã hóa không đúng giả định, bạn phân tích giới hạn của việc coi mọi dữ liệu từ fgets là chuỗi văn bản bình thường ra sao?
Một chương trình dùng fprintf ghi dữ liệu đầu vào vào log và cần xử lý lỗi disk full, bạn kiểm tra những lời gọi và trạng thái stream nào như thế nào?
Bạn sử dụng fprintf và fscanf trên cùng update stream, đồng thời giải thích khi nào cần thao tác positioning hoặc đồng bộ giữa đọc và ghi như thế nào?
Một ứng dụng muốn quay về đầu tệp, bạn phân biệt rewind với fseek trong cách trả lỗi và trạng thái EOF như thế nào?
Bạn sử dụng ftell và fseek để điều hướng tệp nhị phân, đồng thời kiểm tra giới hạn kiểu long và lỗi định vị như thế nào?
Một chương trình dùng giá trị ftell của tệp văn bản như số byte để cắt tệp, bạn phân tích điều kiện khả chuyển của giá trị vị trí trong text mode như thế nào?
Bạn lựa chọn fgetpos và fsetpos khi cần lưu và khôi phục vị trí stream, đặc biệt với trạng thái chuyển đổi đa byte, ra sao?
Một ứng dụng đọc gần cuối tệp thì clearerr được gọi, bạn phân biệt việc xóa cờ EOF/lỗi với việc thực sự sửa nguyên nhân lỗi như thế nào?
Bạn dùng ungetc khi bộ phân tích cần trả lại một ký tự nhìn trước, và đánh giá số ký tự đẩy lại tối thiểu được chuẩn C bảo đảm như thế nào?
Bạn điều chỉnh chế độ buffering bằng setvbuf trước khi I/O để tối ưu ghi log hoặc truyền dữ liệu mà không vi phạm yêu cầu về thời điểm gọi ra sao?
Một chương trình gửi thông báo lỗi qua perror hoặc strerror, bạn xác định cách giữ errno gốc trước các lời gọi thư viện phụ trợ khác như thế nào?
Bạn phân tích khi nào dùng remove và rename theo thư viện chuẩn để thay tệp, và vì sao hành vi thay thế đích có thể phụ thuộc triển khai như thế nào?
Một tiện ích tạo tệp tạm bằng tmpnam rồi mở sau đó, bạn đánh giá nguy cơ trùng tên và điều kiện chạy đua so với tmpfile như thế nào?
Bạn thiết kế xử lý lỗi khi tmpfile không thể tạo stream hoặc tệp tạm bị đóng trước khi dữ liệu được dùng xong ra sao?
Một tiến trình mở nhiều FILE* trong các nhánh lỗi khác nhau, bạn tổ chức cleanup để đóng đúng từng stream và không gọi fclose hai lần như thế nào?
Một công cụ đọc tệp dài theo nhiều phần, bạn kết hợp ferror, feof và bộ đệm để phân biệt dữ liệu hoàn chỉnh với tệp bị đọc thiếu như thế nào?
Bạn giải thích khác biệt giữa stdin, stdout và stderr, đồng thời lựa chọn kênh cho dữ liệu máy đọc được và thông báo lỗi như thế nào?
Một chương trình dùng freopen để chuyển luồng chuẩn sang tệp khác, bạn đánh giá ảnh hưởng lên stream hiện có và xử lý khi mở lại thất bại ra sao?
Bạn lựa chọn cách chuyển đổi giữa I/O byte và I/O ký tự rộng trên stream, có xét orientation của stream và giới hạn trộn hai kiểu thao tác, như thế nào?
Bạn so sánh isalpha, isdigit và isspace trong ctype.h với việc so sánh ký tự ASCII cố định khi locale có thể ảnh hưởng tới phân loại như thế nào?
Một chương trình truyền trực tiếp char có giá trị âm vào toupper, bạn giải thích tiền điều kiện đối số và cách chuyển qua unsigned char trước khi gọi như thế nào?
Bạn phân tích giới hạn của tolower và toupper khi muốn đổi chữ hoa/thường cho văn bản Unicode nhiều byte như thế nào?
Một ứng dụng cần chuyển chuỗi byte theo locale thành ký tự rộng, bạn chọn mbrtowc và quản lý mbstate_t qua các lần đọc từng phần như thế nào?
Bạn phân biệt kết quả mbrtowc khi nhận ký tự hoàn chỉnh, chuỗi chưa đủ byte hoặc chuỗi đa byte sai định dạng như thế nào?
Một chương trình chuyển wchar_t sang chuỗi đa byte bằng wcrtomb, bạn xác định kích thước bộ đệm và trạng thái chuyển đổi cần quản lý ra sao?
Bạn đánh giá khi nào sử dụng mbstowcs và wcstombs phù hợp, và khi nào cần cơ chế chuyển đổi tăng dần theo trạng thái như thế nào?
Một bộ xử lý văn bản dùng wcslen để đếm số ký tự người dùng nhìn thấy, bạn chỉ ra khác biệt giữa phần tử wchar_t và cụm ký tự hiển thị như thế nào?
Bạn thiết kế quy tắc thiết lập locale bằng setlocale trước khi xử lý chuỗi, số và thời gian để tránh kết quả phụ thuộc môi trường bất ngờ như thế nào?
Một thư viện dùng setlocale để đổi locale toàn tiến trình trong lúc nhiều luồng xử lý dữ liệu, bạn đánh giá rủi ro trạng thái toàn cục và thiết kế vùng trách nhiệm ra sao?
Bạn sử dụng localeconv để lấy dấu thập phân và quy tắc nhóm số của locale hiện hành, đồng thời xác định khi nào dữ liệu không nên phụ thuộc các quy tắc này như thế nào?
Một ứng dụng cần sắp xếp tên người dùng theo locale, bạn đánh giá tính ổn định khi locale thay đổi giữa các lần chạy và cách lưu thứ tự dữ liệu như thế nào?
Bạn phân biệt clock với time khi đo thời gian CPU tiêu thụ so với thời gian theo đồng hồ lịch trong một tác vụ như thế nào?
Bạn sử dụng clock_t và CLOCKS_PER_SEC để tính thời lượng CPU và kiểm tra giá trị lỗi mà clock có thể trả về ra sao?
Một hàm time trả time_t và có thể báo lỗi, bạn lựa chọn cách kiểm tra kết quả mà không giả định time_t luôn là số giây kiểu long như thế nào?
Bạn chuyển time_t thành struct tm với gmtime và localtime, đồng thời xác định phạm vi hợp lệ của dữ liệu trả về và nguy cơ dùng bộ nhớ tĩnh như thế nào?
Bạn dùng mktime để chuẩn hóa các thành phần ngày giờ địa phương, đồng thời kiểm tra giá trị tm_isdst và trường hợp chuyển đổi thất bại ra sao?
Một lịch hẹn đi qua ngày đổi giờ mùa hè và có hai thời điểm trùng giờ đồng hồ, bạn xác định thông tin thời gian cần lưu để diễn giải duy nhất như thế nào?
Bạn sử dụng strftime để định dạng thời gian vào mảng char và xử lý kết quả 0 khi bộ đệm không chứa được định dạng mong muốn như thế nào?
Bạn phân tích giới hạn của asctime và ctime khi chúng trả chuỗi có định dạng cố định và có thể dùng vùng nhớ tĩnh như thế nào?
Bạn dùng difftime để tính khoảng cách giữa hai giá trị time_t thay vì tự trừ trực tiếp các biểu diễn thời gian như thế nào?
Một báo cáo định kỳ cần hiển thị thời gian theo vùng địa phương nhưng lưu timestamp để trao đổi giữa máy, bạn phân chia bước lưu và hiển thị như thế nào?
Bạn sử dụng timespec_get và TIME_UTC trong môi trường hỗ trợ để lấy thời gian lịch có độ phân giải dưới giây và đánh giá giới hạn của đồng hồ đó như thế nào?
Một ứng dụng đo thời gian thực thi ngắn bằng time rồi thấy độ phân giải không đủ, bạn chọn nguồn đo phù hợp và xác định giới hạn của các đồng hồ trong chuẩn C như thế nào?
Bạn xây dựng phép kiểm thử hàm chuyển đổi và định dạng thời gian ở ngày cuối tháng, năm nhuận và biên múi giờ như thế nào?
Bạn phân biệt hàm bsearch và qsort qua tiền điều kiện mảng đã sắp xếp và ý nghĩa của hàm so sánh như thế nào?
Một comparator truyền vào qsort thực hiện phép trừ hai số nguyên lớn, bạn phân tích nguy cơ tràn signed integer và viết tiêu chí so sánh theo quan hệ như thế nào?
Bạn xây dựng comparator xử lý NaN hoặc các khóa thứ cấp để bảo đảm quan hệ thứ tự nhất quán cho qsort như thế nào?
Một chương trình cần giữ nguyên thứ tự xuất hiện của các phần tử bằng khóa khi sắp xếp, bạn đánh giá việc qsort không bảo đảm stable sort và phương án thiết kế ra sao?
Bạn dùng bsearch để tìm khóa trong mảng đã sắp xếp, đồng thời giải thích giới hạn khi nhiều phần tử có khóa bằng nhau như thế nào?
Bạn lựa chọn hàm abs, labs và llabs cho các kiểu số nguyên khác nhau, đồng thời phân tích trường hợp trị tuyệt đối của giá trị nhỏ nhất không biểu diễn được như thế nào?
Bạn giải thích cách dùng div, ldiv hoặc lldiv để nhận thương và số dư, và ràng buộc khi mẫu số bằng 0 hoặc thương vượt miền như thế nào?
Một chương trình cần sinh số ngẫu nhiên cho mật khẩu nhưng định dùng rand với srand(time(NULL)), bạn giải thích vì sao thư viện chuẩn C không cung cấp bảo đảm mật mã ở đây như thế nào?
Bạn phân tích cách phép rand() % n tạo phân bố lệch trong một số điều kiện và khi nào cần cơ chế lấy mẫu tránh thiên lệch như thế nào?
Bạn xây dựng quy ước seed của rand cho mô phỏng có thể tái lập, đồng thời phân biệt nhu cầu mô phỏng với sinh số bí mật như thế nào?
Bạn phân biệt exit, _Exit và abort theo các hoạt động dọn dẹp, handler atexit và stream có thể được flush như thế nào?
Một chương trình đăng ký nhiều hàm atexit có phụ thuộc tài nguyên, bạn kiểm tra thứ tự thực thi và tránh sử dụng tài nguyên đã đóng như thế nào?
Bạn đánh giá những việc không nên làm trong signal handler khi dùng signal và raise, có xét tập thao tác thư viện được chuẩn C bảo đảm ra sao?
Một chương trình gọi getenv rồi giữ con trỏ qua những lần thay đổi môi trường của tiến trình, bạn xác định vòng đời dữ liệu và rủi ro giả định nội dung bất biến như thế nào?
Bạn giải thích nguy cơ dùng system với chuỗi lệnh ghép từ dữ liệu người dùng và giới hạn khả chuyển của việc khởi chạy tiến trình qua shell như thế nào?
Một chương trình gọi setjmp rồi longjmp qua các scope chứa dữ liệu tự động đã thay đổi, bạn phân tích quy tắc giá trị biến và khả năng mất cleanup như thế nào?
Bạn thiết kế bảng kiểm thử lỗi gồm NULL, chuỗi rỗng, dữ liệu nhị phân chứa byte 0, giá trị gần biên và bộ đệm nhỏ cho các hàm thư viện đã chọn như thế nào?
Một API wrapper gọi lần lượt fopen, fread, strtol và malloc, bạn tổ chức báo lỗi theo từng giai đoạn mà vẫn đóng file và giải phóng bộ nhớ đúng như thế nào?
Bạn lập bảng quyết định chọn fgets, fread, strtol và snprintf cho một công cụ nhập tệp cấu hình với yêu cầu không mất dữ liệu và có thể báo lỗi chính xác như thế nào?
Một thành viên kiểm tra thành công của hàm thư viện bằng điều kiện trả về khác 0 cho mọi hàm, bạn xây dựng cách đọc hợp đồng riêng của từng hàm để sửa quy tắc đó như thế nào?
Bạn thiết kế giao diện trả kết quả của thư viện nội bộ nhằm phân biệt byte đọc được, chiều dài dữ liệu, lỗi I/O và lỗi định dạng mà không dựa vào dữ liệu kết thúc bằng 0 ra sao?
Một bộ xử lý văn bản chạy đúng trên máy phát triển nhưng lỗi khi đổi kiến trúc, locale hoặc chế độ text/binary, bạn xây dựng ma trận kiểm thử khả chuyển của thư viện chuẩn C như thế nào?
Bạn thiết kế quá trình review một lời gọi hàm chuẩn C gồm phạm vi vùng nhớ, kiểu đối số, điều kiện tiền đề, lỗi trả về và giải phóng tài nguyên như thế nào?
