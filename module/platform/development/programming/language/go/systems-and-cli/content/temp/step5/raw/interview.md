Khi xây CLI nhận đường dẫn từ người dùng, bạn sẽ dùng os.Open, os.OpenFile và các cờ mở tệp như thế nào để tránh ghi đè dữ liệu ngoài ý muốn?
Một công cụ sao lưu mở tệp đầu vào thành công nhưng không kiểm tra lỗi Close của tệp đầu ra; bạn sẽ thiết kế chuỗi kiểm tra lỗi ghi và đóng ra sao?
Một lệnh Go đọc toàn bộ file log vài gigabyte bằng os.ReadFile rồi thiếu bộ nhớ; bạn sẽ lựa chọn cách đọc và xử lý theo dòng hoặc theo khối như thế nào?
Khi một file có thể bị sửa trong lúc đang đọc, bạn sẽ phân biệt thông tin kích thước từ os.Stat với nội dung thực sự nhận qua Read ra sao?
Một công cụ duyệt thư mục dùng os.ReadDir nhưng cần xử lý cây lồng nhau và các symbolic link; bạn sẽ chọn filepath.WalkDir và chính sách theo liên kết như thế nào?
Một CLI cần chỉ đọc file dưới thư mục dự án nhưng đường dẫn người dùng chứa dấu chấm đôi hoặc symlink; bạn sẽ thiết kế kiểm soát phạm vi truy cập ra sao?
Khi một chương trình ghi file cấu hình mới mà có thể bị dừng giữa chừng, bạn sẽ tổ chức file tạm, kiểm tra lỗi ghi và thao tác đổi tên để hạn chế dữ liệu hỏng như thế nào?
Một lệnh xuất báo cáo tạo file tạm bằng os.CreateTemp rồi gặp lỗi trước khi đổi tên; bạn sẽ bảo đảm dọn dẹp và quyền sở hữu file tạm ra sao?
Khi ứng dụng tạo thư mục dữ liệu bằng os.MkdirAll, bạn sẽ xử lý quyền truy cập, umask và sự khác nhau giữa Windows với Unix như thế nào?
Một bộ đồng bộ cần so sánh đường dẫn của hai file nhưng tên có dấu hoặc khác kiểu dấu phân cách; bạn sẽ dùng filepath.Clean, Join và các kiểm tra nền tảng ra sao?
Một công cụ dọn file gọi os.RemoveAll với đường dẫn lấy từ cấu hình; bạn sẽ thiết lập ranh giới và cơ chế xác nhận để tránh xóa ngoài phạm vi ra sao?
Một CLI chạy với quyền quản trị nhưng tạo file chứa token có permission mặc định quá rộng; bạn sẽ kiểm tra file mode và điều kiện bảo mật trên từng hệ điều hành như thế nào?
Khi công cụ kiểm tra tồn tại file bằng os.Stat rồi mới os.Open, bạn sẽ phân tích rủi ro file thay đổi giữa hai thao tác và cách xử lý trực tiếp lỗi Open ra sao?
Một tác vụ cần nhận biết file thường, thư mục và symlink; bạn sẽ phân biệt os.Stat và os.Lstat để không vô ý theo liên kết ra sao?
Một tiện ích đọc nội dung từ fs.FS do thư viện cung cấp nhưng viết code phụ thuộc trực tiếp os.File; bạn sẽ thiết kế API dùng io/fs để dễ kiểm thử như thế nào?
Khi dùng fs.Sub để giới hạn vùng nhìn thư mục, bạn sẽ xác định phạm vi bảo đảm của interface và điểm nào vẫn cần kiểm soát từ nguồn filesystem ra sao?
Một trình quét cấu hình dùng fs.WalkDir và muốn bỏ qua cả thư mục build; bạn sẽ xử lý SkipDir và lỗi từ callback mà không bỏ sót file cần kiểm tra như thế nào?
Khi ứng dụng cần đọc nhiều file nhỏ trong gói phát hành, bạn sẽ lựa chọn go:embed hay đọc tệp trên ổ đĩa theo yêu cầu cập nhật dữ liệu như thế nào?
Một bản build có file nhúng bằng embed.FS nhưng chạy ở máy khác báo thiếu file mới; bạn sẽ kiểm tra thời điểm đóng gói và đường dẫn trong directive như thế nào?
Một chương trình Unix cần theo dõi quyền thực thi của file còn bản Windows không có quy ước tương đương; bạn sẽ định nghĩa hành vi CLI khả chuyển như thế nào?
Khi thiết kế một hàm nhận io.Reader thay vì *os.File, bạn sẽ mô tả lợi ích đối với việc đọc từ stdin, mạng và tệp giả trong test như thế nào?
Một bộ xử lý dữ liệu đọc một lần bằng Reader rồi cố tua lại nguồn để phân tích lần hai; bạn sẽ xử lý khi nguồn là pipe không hỗ trợ Seek ra sao?
Một lệnh tải dữ liệu gọi Read và giả định mỗi lần nhận đúng số byte mong muốn; bạn sẽ xử lý n, err và phần dữ liệu đọc được ngay cả khi err khác nil như thế nào?
Một parser cần đọc header đúng 16 byte từ stream bất kỳ; bạn sẽ dùng io.ReadFull và phân biệt EOF với ErrUnexpectedEOF trong từng trường hợp ra sao?
Một pipeline chuyển dữ liệu bằng io.Copy nhưng nguồn lớn, đích chậm và có yêu cầu giới hạn kích thước; bạn sẽ thiết kế giới hạn và hủy tác vụ thế nào?
Khi thay io.Copy bằng io.CopyBuffer để tái sử dụng bộ đệm, bạn sẽ đánh giá kích thước buffer và đường tối ưu đặc biệt của ReaderFrom hoặc WriterTo ra sao?
Một chương trình bọc Reader bằng io.LimitReader trước khi giải mã JSON và coi việc đạt giới hạn là kết thúc hợp lệ; bạn sẽ phát hiện dữ liệu bị cắt như thế nào?
Một bộ ghi log dùng bufio.Writer và thoát ngay sau khi Write thành công mà không gọi Flush; bạn sẽ tổ chức báo lỗi và làm sạch buffer thế nào?
Một công cụ đọc file dòng dài bằng bufio.Scanner nhưng gặp ErrTooLong; bạn sẽ cân nhắc tăng buffer hay chuyển sang bufio.Reader dựa trên ràng buộc dữ liệu ra sao?
Một scanner tùy chỉnh chia token theo dấu phân cách đặc biệt nhưng có thể nhận khối dữ liệu chưa đủ một token; bạn sẽ viết SplitFunc xử lý atEOF thế nào?
Một lệnh phân tích file cấu hình cần giữ dòng rỗng và dấu xuống dòng cuối, trong khi bufio.Scanner loại bỏ dấu phân cách; bạn sẽ bảo toàn thông tin định dạng ra sao?
Một service đọc dữ liệu bằng bufio.Reader.ReadString rồi bỏ qua giá trị trả về nếu gặp io.EOF; bạn sẽ xử lý mảnh dữ liệu cuối không có dấu xuống dòng như thế nào?
Một chương trình ghép các Reader thành luồng duy nhất bằng io.MultiReader, nhưng cần giải thích vị trí báo lỗi nếu một nguồn đọc thất bại; bạn sẽ tổ chức logging ra sao?
Một CLI tạo file kết quả đồng thời tính SHA-256 bằng io.MultiWriter; bạn sẽ kiểm tra tình huống một đích ghi thành công còn đích kia trả lỗi như thế nào?
Khi có dữ liệu đọc từ network và ghi sang file, bạn sẽ phân biệt io.Pipe với os.Pipe và trách nhiệm đóng từng đầu để không kẹt goroutine ra sao?
Một pipeline dùng io.Pipe giữa goroutine nén và goroutine ghi file; khi bên ghi lỗi, bạn sẽ truyền lỗi ngược và giải phóng goroutine còn chờ như thế nào?
Khi một CLI nhận dữ liệu lớn từ stdin và muốn vừa ghi vừa đếm byte, bạn sẽ chọn cấu trúc Reader hoặc Writer bọc ngoài như thế nào để không giữ toàn bộ dữ liệu trong RAM?
Một API ghi dữ liệu trả n nhỏ hơn chiều dài buffer mà err bằng nil, bạn sẽ xác định hợp đồng io.Writer và cách phát hiện short write ra sao?
Một bộ kiểm thử dùng strings.Reader và bytes.Buffer thay cho tệp thật; bạn sẽ tách logic chuyển đổi khỏi logic mở file trong thiết kế CLI như thế nào?
Khi cần hủy thao tác đọc trên io.Reader không hỗ trợ context, bạn sẽ thiết kế vòng đời nguồn và cơ chế đóng tài nguyên mà không giả định mọi Reader đều hủy được ra sao?
Một lệnh giải mã JSON lưu cấu hình bằng json.Unmarshal nhưng bỏ qua trường không biết; bạn sẽ cân nhắc json.Decoder.DisallowUnknownFields khi cần cấu hình nghiêm ngặt thế nào?
Khi một luồng có nhiều đối tượng JSON liên tiếp, bạn sẽ dùng json.Decoder.Decode ra sao để phân biệt đọc nhiều bản ghi với trường hợp có dữ liệu thừa không hợp lệ?
Một file cấu hình JSON chứa số nguyên vượt phạm vi chính xác của float64, nhưng đội giải mã vào map[string]any; bạn sẽ bảo toàn giá trị bằng UseNumber hoặc model có kiểu như thế nào?
Một API JSON dùng các trường tùy chọn nhưng cấu trúc Go dùng omitempty cho boolean false; bạn sẽ phân biệt vắng trường với giá trị false do người dùng chọn ra sao?
Một thư viện định nghĩa JSON tag cho struct nhưng field không export nên mã hóa không xuất hiện; bạn sẽ thiết kế model dữ liệu theo hợp đồng encoding/json như thế nào?
Khi người dùng tải file JSON rất lớn, bạn sẽ so sánh Unmarshal toàn bộ với Decoder streaming theo giới hạn bộ nhớ và cách xử lý lỗi từng bản ghi ra sao?
Một đối tượng phải giữ thời điểm theo định dạng tùy chỉnh khi xuất JSON; bạn sẽ cân nhắc MarshalJSON và UnmarshalJSON cho kiểu riêng theo điều kiện nào?
Một ứng dụng cần chặn chuỗi JSON sai định dạng trước khi thay đổi cấu hình đang hoạt động; bạn sẽ tổ chức decode, validation và thao tác áp dụng theo giao dịch như thế nào?
Một công cụ đọc CSV có trường chứa dấu phẩy và xuống dòng trong dấu ngoặc kép; bạn sẽ sử dụng encoding/csv và xử lý bản ghi nhiều dòng ra sao?
Một bảng CSV có số cột thay đổi theo dòng và một số trường trống; bạn sẽ cấu hình FieldsPerRecord và kiểm tra các trường bắt buộc như thế nào?
Khi CSV có dòng bắt đầu bằng ký tự bình luận nhưng dữ liệu hợp lệ cũng có dấu đó trong trường có trích dẫn, bạn sẽ kiểm tra hành vi Comment của csv.Reader ra sao?
Một CLI nhận CSV có byte order mark UTF-8 ở đầu và lỗi tên cột đầu tiên; bạn sẽ nhận diện encoding đầu vào và chính sách xử lý BOM thế nào?
Một lệnh xuất CSV cho bảng tính phải bảo toàn dấu xuống dòng và ký tự phân cách trên các hệ điều hành; bạn sẽ chọn cấu hình Writer và kiểm thử kết quả ra sao?
Một chương trình dùng encoding/gob để ghi dữ liệu qua nhiều phiên bản phần mềm, nhưng schema có thêm trường và thay đổi kiểu; bạn sẽ thử tương thích khi đọc bản cũ như thế nào?
Khi dữ liệu nhị phân có quy định byte order cố định, bạn sẽ dùng encoding/binary và phân biệt LittleEndian với BigEndian theo giao thức ra sao?
Một chương trình truyền struct Go qua binary.Write mà struct chứa kiểu có kích thước không cố định; bạn sẽ xác định định dạng binary có hỗ trợ kiểu đó không như thế nào?
Một CLI chuyển dữ liệu từ hex sang byte bằng encoding/hex nhưng input có ký tự lạ và số chữ số lẻ; bạn sẽ trình bày lỗi có vị trí và bảo vệ dữ liệu gốc ra sao?
Một công cụ xử lý base64 từ API nhưng nhầm RawURLEncoding với StdEncoding; bạn sẽ kiểm tra bảng ký tự, padding và định dạng đầu vào ra sao?
Khi xác minh checksum của tệp tải về, bạn sẽ phân biệt phát hiện hỏng dữ liệu ngẫu nhiên bằng hash với xác thực nguồn bằng HMAC hoặc chữ ký số như thế nào?
Một pipeline vừa tải file vừa giải nén gzip nhưng nguồn bị cắt trước trailer; bạn sẽ kiểm tra lỗi từ gzip.Reader và bảo đảm đọc đến cuối luồng nén ra sao?
Một CLI đọc tệp UTF-8 nhưng dùng len(string) để giới hạn số ký tự tên người; bạn sẽ phân biệt byte, rune và grapheme khi đặt quy tắc nhập như thế nào?
Một bộ parser duyệt từng byte của chuỗi UTF-8 bằng chỉ số rồi thay đổi dấu tiếng Việt; bạn sẽ xác định thời điểm cần dùng utf8.DecodeRuneInString hay rune range như thế nào?
Một ứng dụng ghi chuỗi có UTF-8 không hợp lệ vào JSON, khiến kết quả sau mã hóa khác byte đầu vào; bạn sẽ kiểm tra và định nghĩa chính sách xử lý lỗi mã hóa ra sao?
Một chương trình cần tương thích với đầu vào văn bản từ Windows và Unix; bạn sẽ thiết kế xử lý CRLF và LF mà không làm mất nội dung các trường ra sao?
Khi CLI nhận tham số tùy chọn theo dạng -output và -verbose, bạn sẽ sử dụng package flag để parse và xử lý lỗi không đúng cú pháp như thế nào?
Một ứng dụng có subcommand import, export và validate nhưng dùng chung FlagSet mặc định; bạn sẽ tổ chức flag.FlagSet riêng cho từng lệnh và cách hiện trợ giúp ra sao?
Khi hai flag có quan hệ phụ thuộc như -encrypt yêu cầu -key, bạn sẽ kiểm tra điều kiện sau khi parse và viết thông báo dễ hiểu như thế nào?
Một CLI nhận cả flag, biến môi trường và file cấu hình cho cùng một tùy chọn; bạn sẽ xác định thứ tự ưu tiên và cách người dùng kiểm tra giá trị đang áp dụng ra sao?
Một ứng dụng phát hành cho người dùng khác nhau nhưng đường dẫn mặc định được hardcode theo máy phát triển; bạn sẽ lấy thư mục cấu hình và cache phù hợp hệ điều hành như thế nào?
Một lệnh chạy theo batch muốn đưa kết quả JSON lên stdout nhưng lại in progress cùng luồng; bạn sẽ tách thông tin máy đọc và thông báo chẩn đoán ra stdout/stderr ra sao?
Khi một CLI phát lỗi dữ liệu đầu vào nhưng luôn trả exit code bằng 0, bạn sẽ thiết kế mã thoát nhất quán cho thành công, lỗi sử dụng và lỗi xử lý như thế nào?
Một nhóm gọi os.Exit trực tiếp từ sâu trong logic xử lý CLI rồi mong defer Close và Flush ở các hàm còn lại được chạy; bạn sẽ thiết kế hàm run trả lỗi ra sao?
Một CLI cần hỗ trợ lệnh --help mà không phải kết nối tới server; bạn sẽ chia quá trình parse, validate cấu hình và khởi tạo dịch vụ theo thứ tự nào?
Khi ứng dụng yêu cầu nhập mật khẩu tương tác nhưng chạy dưới CI không có terminal, bạn sẽ phát hiện chế độ không tương tác và xử lý secret an toàn ra sao?
Một lệnh Go đọc stdin đến EOF nhưng người dùng mong nhập nhiều dòng tương tác; bạn sẽ thiết kế prompt và điều kiện kết thúc phù hợp giữa terminal với pipe thế nào?
Một công cụ phát hành cần hiển thị tiến trình trên terminal nhưng không được làm hỏng đầu ra khi redirect; bạn sẽ xác định có TTY và chọn giao diện như thế nào?
Khi người dùng nhập path chứa khoảng trắng và ký tự Unicode, bạn sẽ kiểm thử cách flag nhận chuỗi và filepath xử lý ở Windows, macOS và Linux ra sao?
Một chương trình in lỗi bằng fmt.Println và luôn mất vị trí file cùng dòng dữ liệu; bạn sẽ thiết kế mô hình lỗi có ngữ cảnh với fmt.Errorf và errors.Is ra sao?
Một CLI gọi nhiều lớp xử lý và bọc lỗi bằng %w; bạn sẽ phân biệt lỗi sentinel với lỗi kiểu riêng khi trình bày thông báo cuối cho người dùng như thế nào?
Một file cấu hình chứa API token nhưng ứng dụng in cả cấu hình khi bắt lỗi parse; bạn sẽ giới hạn dữ liệu nhạy cảm xuất hiện trong lỗi và log ra sao?
Một nhóm muốn ghi log có cấu trúc theo mức lỗi và ID thao tác; bạn sẽ tổ chức package log/slog tách biệt khỏi stdout của kết quả CLI như thế nào?
Khi CLI bị nhận tín hiệu ngắt trong lúc đang ghi file, bạn sẽ dùng signal.NotifyContext và logic hoàn tất công việc dở dang thế nào để giảm hỏng dữ liệu?
Một lệnh upload sử dụng context.WithTimeout nhưng các hàm xử lý và client không nhận context; bạn sẽ kiểm tra đường truyền cancellation từ CLI tới I/O ra sao?
Một tác vụ nền tiếp tục chạy sau khi người dùng bấm Ctrl+C vì goroutine không nghe tín hiệu dừng; bạn sẽ tổ chức channel và context cho từng bước xử lý như thế nào?
Một lệnh chạy nhiều worker đọc file song song nhưng kết quả phải xuất theo thứ tự đầu vào; bạn sẽ thiết kế cơ chế gắn chỉ số và gom kết quả ra sao?
Khi một CLI nhận file từ hàng nghìn đường dẫn và tạo một goroutine cho mỗi file, bạn sẽ giới hạn số tác vụ đồng thời và tài nguyên file descriptor như thế nào?
Một module ghi chung vào map từ nhiều goroutine của pipeline CLI; bạn sẽ phát hiện data race bằng kiểm thử và chọn chiến lược đồng bộ theo mục tiêu như thế nào?
Một ứng dụng phải hủy hàng đợi khi một worker lỗi nhưng các worker khác vẫn chờ nhận channel; bạn sẽ tổ chức vòng đời channel, lỗi và cancellation như thế nào?
Một CLI cần chạy chương trình khác với đối số do người dùng nhập, bạn sẽ dùng exec.CommandContext và phân biệt việc truyền argument với nối chuỗi shell như thế nào?
Một công cụ gọi lệnh bên ngoài bằng exec.Command nhưng giả định cú pháp pipe và redirect sẽ được shell xử lý; bạn sẽ thiết kế pipeline đúng hợp đồng của os/exec ra sao?
Khi tham số đường dẫn có dấu cách và dấu nháy, bạn sẽ xác định cách exec.Command chuyển từng phần tử args sang tiến trình con trên các nền tảng như thế nào?
Một ứng dụng cần thu stdout và stderr riêng để parse kết quả máy đọc, nhưng đang dùng CombinedOutput; bạn sẽ chọn cách thu và ghi lỗi ra sao?
Một tiến trình con in log hàng gigabyte, làm exec.Cmd.Output tốn bộ nhớ; bạn sẽ nối Stdout và Stderr tới Writer streaming như thế nào?
Khi gọi cmd.Start rồi bỏ qua cmd.Wait, bạn sẽ phân tích việc thu hồi tài nguyên tiến trình con và phát hiện mã thoát như thế nào?
Một CLI gửi dữ liệu cho stdin của tiến trình con và đồng thời đọc stdout; bạn sẽ tổ chức pipe và goroutine để tránh deadlock do bộ đệm đầy ra sao?
Khi exec.CommandContext hết thời hạn nhưng tiến trình con sinh thêm tiến trình cháu, bạn sẽ kiểm tra giới hạn của việc hủy và quản lý process group theo hệ điều hành như thế nào?
Một công cụ chạy chương trình bên ngoài nhưng không tìm thấy executable trên PATH; bạn sẽ dùng exec.LookPath và kiểm soát đường dẫn thực thi từ cấu hình như thế nào?
Một ứng dụng gọi một tiện ích từ thư mục dự án nhưng vô tình nhận executable khác từ PATH do môi trường CI thay đổi; bạn sẽ bảo vệ quá trình lựa chọn binary ra sao?
Khi thiết lập Cmd.Env cho tiến trình con, bạn sẽ phân biệt việc kế thừa biến môi trường và chỉ truyền các biến cần thiết để tránh lộ secret như thế nào?
Một lệnh dùng Cmd.Dir để chạy công cụ build trong thư mục khác nhưng giả định mọi đường dẫn đối số đều được tính từ thư mục hiện tại của parent; bạn sẽ kiểm tra đường dẫn tương đối ra sao?
Một CLI chạy command con trả exit code khác 0, nhưng handler chỉ hiển thị chuỗi error chung; bạn sẽ lấy thông tin từ exec.ExitError để báo mã thoát như thế nào?
Một chương trình sử dụng shell để chạy câu lệnh có giá trị từ người dùng, khiến ký tự điều khiển có thể thay đổi cấu trúc lệnh; bạn sẽ thiết kế cách gọi tiến trình an toàn hơn ra sao?
Khi một command cần người dùng tương tác trực tiếp, bạn sẽ lựa chọn nối Stdin, Stdout và Stderr với terminal thay vì gom toàn bộ vào buffer như thế nào?
Một tiến trình con cần được dừng khi CLI nhận tín hiệu hoặc parent thoát; bạn sẽ định nghĩa chính sách quản lý vòng đời riêng cho Unix và Windows ra sao?
Một ứng dụng CLI muốn chạy hai tiến trình nối tiếp, chỉ dùng dữ liệu đầu ra của tiến trình đầu nếu thành công; bạn sẽ tổ chức kiểm tra lỗi và mã thoát như thế nào?
Một công cụ tạo file đầu ra ở thư mục mà tiến trình con có thể sửa, nhưng kiểm tra file tồn tại trước khi chạy; bạn sẽ giảm rủi ro đường dẫn thay đổi trong lúc thực thi ra sao?
Khi một thư viện Go gọi os.Getpid để gắn ID tiến trình vào file tạm và coi nó là định danh duy nhất mãi mãi, bạn sẽ xử lý khả năng tái sử dụng PID thế nào?
Một bộ đóng gói cần cho tiến trình con đọc đúng encoding và locale, nhưng kết quả trên máy Windows và Linux khác nhau; bạn sẽ kiểm tra môi trường của child process ra sao?
Khi một package cần sinh file Go dựa trên schema, bạn sẽ tổ chức go generate và các directive để người khác tái tạo đúng output như thế nào?
Một dự án thay schema nhưng chạy go build mà không thấy mã sinh thay đổi; bạn sẽ giải thích vai trò riêng của go generate trong quy trình build và CI ra sao?
Một generator viết file Go bằng cách nối chuỗi rồi tạo code không đúng cú pháp ở tên field đặc biệt; bạn sẽ dùng go/ast và go/format hoặc bước parse để kiểm tra như thế nào?
Khi công cụ sinh mã cần ghi tên biến không trùng từ khóa và bảo đảm identifier hợp lệ, bạn sẽ đánh giá package go/token cùng go/parser trong quy trình sinh như thế nào?
Một generator tạo file vào vị trí đang được IDE theo dõi, nhưng lỗi giữa chừng để lại file sinh một nửa; bạn sẽ thiết kế ghi tạm và kiểm tra trước khi thay thế ra sao?
Một đội commit file được sinh từ schema nhưng không kiểm tra tính tái lập; bạn sẽ xây dựng bước CI phát hiện output sinh khác file được lưu trong repository như thế nào?
Khi generator phụ thuộc phiên bản tool bên ngoài và thời gian hiện tại, bạn sẽ ổn định đầu vào để không phát sinh diff giả trên từng máy phát triển ra sao?
Một thư viện có thể viết code bằng generics hoặc generator cho nhiều kiểu chuyên biệt; bạn sẽ so sánh độ phức tạp build, hiệu năng và khả năng bảo trì như thế nào?
Một chương trình dùng go:embed để nhúng template sinh mã rồi ghi file ở runtime, nhưng nhóm mong thay template ngoài đĩa sẽ đổi bản binary đã build; bạn sẽ giải thích giới hạn đó ra sao?
Khi generator cần biết cú pháp của package hiện hữu, bạn sẽ chọn go/parser hoặc go/packages của công cụ ngoài chuẩn dựa trên nhu cầu phân tích kiểu như thế nào?
Một bộ sinh mã cần chèn ghi chú đầu file về nguồn gốc được tạo và xử lý gofmt tự động; bạn sẽ thiết kế cách ghi dấu mà không gây nhầm lẫn với file viết tay ra sao?
Một generator chạy từ nhiều thư mục làm đường dẫn tương đối trong directive thay đổi; bạn sẽ cố định đường dẫn đầu vào, thư mục làm việc và đường dẫn output thế nào?
Một API nhận any rồi dùng reflect.TypeOf để quyết định codec, nhưng input đôi khi nil; bạn sẽ xử lý TypeOf(nil) trước khi đọc Type và Kind ra sao?
Một bộ mapper generic dùng reflect.ValueOf rồi gọi Set trên field nhưng gặp panic do giá trị không addressable; bạn sẽ thiết kế đầu vào con trỏ và kiểm tra CanSet như thế nào?
Một serializer cố đọc field không exported bằng reflection và không thể Interface trên field đó; bạn sẽ xác định giới hạn truy cập thay vì dùng kỹ thuật phá đóng gói ra sao?
Một API kiểm tra reflect.Kind để phân biệt struct, pointer và slice, nhưng kiểu do người dùng định nghĩa có Kind giống kiểu cơ sở; bạn sẽ kết hợp Type và Kind như thế nào?
Một trình ánh xạ JSON thủ công đọc struct tags nhưng không xét tag trống hoặc dấu gạch ngang; bạn sẽ thiết kế quy tắc ánh xạ nhất quán như thế nào?
Khi một serializer dùng reflection gọi method theo tên do config cung cấp, bạn sẽ kiểm tra chữ ký, số tham số và khả năng panic trước khi gọi ra sao?
Một chương trình dùng reflect.DeepEqual để so sánh state chứa func, map và slice; bạn sẽ rà lại các trường hợp equality không phù hợp với định nghĩa nghiệp vụ như thế nào?
Một công cụ quét struct lồng nhau qua reflection nhưng dữ liệu chứa con trỏ tạo vòng tham chiếu, bạn sẽ phát hiện vòng lặp và giới hạn độ sâu ra sao?
Một dịch vụ cache metadata reflect.Type cho từng kiểu để tăng tốc serialization, nhưng nhiều goroutine cùng cập nhật cache; bạn sẽ bảo vệ map và quản lý lifetime như thế nào?
Một validator dựa trên tag và reflection chấp nhận bất kỳ giá trị struct nào, nhưng thay đổi field được đánh dấu không còn hợp lệ sau khi refactor; bạn sẽ thiết kế kiểm thử hợp đồng ra sao?
Khi một API cần chọn giữa type switch và reflection để xử lý tập kiểu nhỏ đã biết, bạn sẽ đánh giá an toàn kiểu, hiệu năng và khả năng mở rộng như thế nào?
Một chương trình đọc plugin cung cấp kiểu runtime qua interface, nhưng type assertion bắt buộc bị panic khi plugin trả kiểu khác; bạn sẽ xử lý kiểm tra kiểu với dạng comma-ok ra sao?
Một package gọi reflect.MakeSlice để dựng container theo schema runtime nhưng nhận số lượng không đáng tin từ file; bạn sẽ kiểm tra giới hạn cấp phát thế nào?
Khi phản chiếu một field có thể nil như pointer hoặc map, bạn sẽ phân biệt IsNil, IsZero và điều kiện gọi mỗi hàm để tránh panic như thế nào?
Một thư viện tự sao chép object bằng reflection mà chỉ sao chép struct fields bề mặt, khiến map và slice lồng nhau tiếp tục dùng chung backing data; bạn sẽ xác định giới hạn sao chép ra sao?
Một ứng dụng cần kết nối tới thư viện C chỉ có header và file nhị phân, bạn sẽ tổ chức package dùng cgo, khai báo CFLAGS/LDFLAGS và quản lý dependency như thế nào?
Một lập trình viên bật CGO_ENABLED=0 khi build một package dùng import C và nhận lỗi; bạn sẽ xác định chiến lược build fallback hoặc yêu cầu toolchain thế nào?
Khi cross-compile một thư viện Go có cgo sang Linux từ Windows, bạn sẽ thiết lập compiler C mục tiêu và kiểm tra tương thích kiến trúc như thế nào?
Một hàm cgo chuyển string Go bằng C.CString nhưng không gọi C.free sau khi C dùng xong; bạn sẽ xác định quyền sở hữu và vòng đời vùng nhớ cấp phát như thế nào?
Một SDK C trả con trỏ char* tới buffer do SDK quản lý nhưng mã Go lại gọi C.free lên con trỏ đó; bạn sẽ xác định quyền sở hữu và cách giải phóng theo hợp đồng API như thế nào?
Một API Go đưa con trỏ tới dữ liệu Go sang C và C giữ nó sau khi lời gọi kết thúc; bạn sẽ kiểm tra các quy tắc con trỏ cgo và cơ chế pin bộ nhớ khi cần như thế nào?
Khi dùng unsafe.Pointer để chuyển cấu trúc Go cho API C, bạn sẽ kiểm tra layout, alignment, padding và lifetime dữ liệu qua hai phía ra sao?
Một chương trình Go gọi hàm C hàng triệu lần trong vòng lặp và thấy tăng độ trễ; bạn sẽ đo riêng chi phí qua ranh giới cgo, xử lý native và đồng bộ callback như thế nào?
Một thư viện C gọi callback vào Go từ thread riêng, nhưng callback sửa trạng thái mà goroutine khác cũng dùng; bạn sẽ tổ chức đồng bộ và quản lý thread boundary ra sao?
Một hàm C có kết quả lỗi lưu trong errno, nhưng lớp Go chỉ kiểm tra con trỏ trả về; bạn sẽ xác định cách lấy và chuyển lỗi C theo đặc tả API như thế nào?
Một package cgo hoạt động trên máy developer nhưng không tải được shared library sau khi triển khai; bạn sẽ kiểm tra loader path, liên kết động và artifact đóng gói ra sao?
Khi phần C có thể gọi hàm Go đã export, bạn sẽ xác định chữ ký dữ liệu hỗ trợ và quản lý việc C giữ tham chiếu sang Go như thế nào?
Một wrapper cgo chuyển vùng byte C sang []byte của Go và giải phóng bộ nhớ C quá sớm; bạn sẽ xác định khi nào cần sao chép dữ liệu trước khi trả về ra sao?
Một ứng dụng nhận buffer lớn từ thư viện C và muốn tránh sao chép; bạn sẽ đánh giá quyền sở hữu, thời điểm giải phóng và tác động GC trước khi tạo slice nhìn vào bộ nhớ C như thế nào?
Một dự án có cả thư viện C tĩnh và động nhưng cần phát hành cho nhiều hệ điều hành; bạn sẽ cân nhắc license, portability và kiến trúc build như thế nào?
Khi một lỗi native làm crash tiến trình dù phía Go có recover, bạn sẽ phân biệt panic của Go với lỗi truy cập bộ nhớ phía C và cách thu thập crash dump ra sao?
Một package cgo sử dụng thư viện chỉ hỗ trợ một kiến trúc CPU; bạn sẽ thiết kế build tags hoặc tách implementation để dự án vẫn build trên mục tiêu khác như thế nào?
Một ứng dụng muốn dùng Go biên dịch sang WebAssembly chạy trong trình duyệt, bạn sẽ chọn GOOS=js, GOARCH=wasm và xác định môi trường thực thi JavaScript cần có ra sao?
Khi gọi syscall/js để thao tác DOM, bạn sẽ đánh giá ranh giới dữ liệu giữa Go và JavaScript cùng cách xử lý giá trị null/undefined như thế nào?
Một module Go/Wasm đăng ký callback JavaScript bằng js.FuncOf nhưng không Release khi không cần nữa; bạn sẽ tổ chức vòng đời listener để tránh giữ tài nguyên ra sao?
Một ứng dụng Go/Wasm dùng os.Open để truy cập đường dẫn người dùng trong trình duyệt như trên desktop; bạn sẽ thiết kế lại thao tác file dựa trên API trình duyệt thế nào?
Một tiện ích Go gọi JavaScript fetch từ WebAssembly và cần xử lý Promise bất đồng bộ; bạn sẽ tổ chức callback, channel và điểm chờ không làm khóa luồng JS ra sao?
Khi giao diện web gửi một ArrayBuffer lớn cho Go/Wasm, bạn sẽ cân nhắc sao chép byte qua syscall/js và chi phí bộ nhớ ra sao?
Một chương trình WebAssembly chạy được trên trình duyệt nhưng không chạy trong runtime WASI; bạn sẽ phân biệt mục tiêu js/wasm với wasip1/wasm và API nền tảng như thế nào?
Một CLI tối giản được biên dịch GOOS=wasip1 GOARCH=wasm nhưng yêu cầu spawn tiến trình con; bạn sẽ đánh giá giới hạn khả năng của WASI runtime mục tiêu ra sao?
Một bản Go/Wasm chạy với JavaScript glue khác phiên bản Go dùng để biên dịch; bạn sẽ kiểm tra tính tương thích của file hỗ trợ runtime như thế nào?
Một ứng dụng WebAssembly xử lý file lớn gây chậm giao diện, bạn sẽ đo chi phí tính toán và truyền dữ liệu giữa Go, WASM memory và JavaScript ra sao?
Khi mang một thư viện Go có cgo sang mục tiêu WebAssembly, bạn sẽ kiểm tra hỗ trợ của toolchain, dependency C và phương án thay thế thuần Go như thế nào?
Một công cụ build đa nền tảng có các file riêng cho Linux, Windows và WASM; bạn sẽ tổ chức tên file cùng build constraints để không kéo API không hỗ trợ vào bản build ra sao?
Một ứng dụng CLI cần phát hành binary cho Windows, macOS và Linux; bạn sẽ lập ma trận GOOS/GOARCH, CGO_ENABLED và kiểm thử smoke test của từng artifact như thế nào?
Khi bản phát hành nhận lỗi chỉ trên ARM64, bạn sẽ kiểm tra assumption về số nguyên, alignment và thư viện native phụ thuộc kiến trúc như thế nào?
Một CLI cần nhúng phiên bản và commit vào thông báo --version nhưng không muốn sửa source trước mỗi build; bạn sẽ tổ chức metadata bản build và ldflags phù hợp ra sao?
Một dự án muốn test logic đọc tệp mà không cần tạo file thật, bạn sẽ dùng fstest.MapFS và test kiểm soát lỗi Reader ra sao?
Một parser CLI có nhiều trường hợp đầu vào bị cắt hoặc sai encoding; bạn sẽ xây dựng fuzz test của Go để tìm panic và bất biến xử lý như thế nào?
Một lệnh xuất báo cáo ngày càng chậm khi file tăng kích thước; bạn sẽ tạo benchmark và dùng pprof để xác định phần tốn CPU hoặc cấp phát ra sao?
Một chương trình Go chỉ lỗi khi chạy đa luồng trong CI; bạn sẽ phối hợp go test -race với test hủy tiến trình và kiểm tra tài nguyên bị rò như thế nào?
Một công cụ Go cần hỗ trợ cập nhật schema tệp mà vẫn đọc được bản cũ; bạn sẽ thiết kế version header, validation và kiểm thử nâng cấp theo phiên bản ra sao?
