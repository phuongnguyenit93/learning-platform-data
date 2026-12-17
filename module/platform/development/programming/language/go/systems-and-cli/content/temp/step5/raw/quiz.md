Ứng dụng cần mở tệp hiện có chỉ để đọc bằng Go; hàm nào phù hợp?
A. Dùng os.Create(path) để mở tệp chỉ đọc.
B. Dùng os.Mkdir(path) để mở tệp chỉ đọc.
C. Dùng os.Truncate(path) để mở tệp chỉ đọc.
D. Dùng os.Open(path) để mở tệp chỉ đọc.
Đáp án đúng: D

Khi os.Create mở thành công một file đã tồn tại, nội dung cũ sẽ ra sao?
A. Nội dung cũ bị cắt ngắn trước khi ghi.
B. Nội dung cũ luôn được giữ đến khi đóng.
C. Nội dung mới chỉ được ghi vào cuối file.
D. Nội dung cũ được chuyển sang file tạm.
Đáp án đúng: A

Một path do user nhập chứa ../ rồi đi qua filepath.Clean; kiểm tra bổ sung nào cần có?
A. Tin rằng Clean sẽ tự chặn mọi path traversal.
B. Xác minh đường dẫn không thoát vùng cho phép.
C. Tin rằng Clean tự xử lý xác thực người dùng.
D. Tin rằng Clean tự khóa symlink trỏ ra ngoài.
Đáp án đúng: B

Một CLI muốn liệt kê entry trực tiếp trong một thư mục; chọn gì?
A. Dùng os.ReadFile(path) để lấy DirEntry.
B. Dùng os.Stat(path) để lấy DirEntry.
C. Dùng os.Chdir(path) để lấy DirEntry.
D. Dùng os.ReadDir(path) để lấy DirEntry.
Đáp án đúng: D

Muốn tạo cả cây thư mục còn thiếu từ một đường dẫn; dùng gì?
A. Dùng os.MkdirAll(path,perm) để tạo.
B. Dùng os.Mkdir(path,perm) để tạo.
C. Dùng os.Rename(path,perm) để tạo.
D. Dùng os.Chdir(path,perm) để tạo.
Đáp án đúng: A

Một đường dẫn là symlink; muốn lấy metadata của chính link thay vì đích; dùng gì?
A. Dùng os.Lstat(path) để xem link.
B. Dùng os.Stat(path) để xem link.
C. Dùng os.Open(path) để xem link.
D. Dùng os.ReadFile(path) để xem link.
Đáp án đúng: A

Muốn duyệt cây thư mục và bỏ qua hẳn một thư mục con; cách nào phù hợp?
A. Dùng filepath.Clean và trả filepath.SkipDir.
B. Dùng filepath.WalkDir và trả filepath.SkipDir.
C. Dùng filepath.Join và trả filepath.SkipDir.
D. Dùng filepath.Base và trả filepath.SkipDir.
Đáp án đúng: B

Một os.Open thất bại vì file không tồn tại; cách kiểm tra lỗi đã wrap nào thích hợp?
A. Dùng err.Error()==fs.ErrNotExist.Error().
B. Dùng errors.Is(err,fs.ErrNotExist) để xét.
C. Dùng errors.New(err.Error())==fs.ErrNotExist.
D. Dùng err==nil để xét file không tồn tại.
Đáp án đúng: B

Muốn tạo file tạm có tên duy nhất trong thư mục được chỉ định; chọn gì?
A. Dùng os.CreateTemp(dir,pattern) để tạo.
B. Dùng os.Create(dir,pattern) để tạo.
C. Dùng os.Rename(dir,pattern) để tạo.
D. Dùng os.ReadDir(dir,pattern) để tạo.
Đáp án đúng: A

Một CLI cần tạo file mới nhưng báo lỗi nếu tên đã tồn tại; cặp cờ nào cần có?
A. Dùng os.O_CREATE cùng os.O_EXCL khi mở.
B. Dùng os.O_CREATE cùng os.O_APPEND khi mở.
C. Dùng os.O_TRUNC cùng os.O_RDONLY khi mở.
D. Dùng os.O_APPEND cùng os.O_RDONLY khi mở.
Đáp án đúng: A

Một kiểu tự viết cần đóng vai trò io.Reader cho io.Copy; nó phải có method nào?
A. Có Write(p []byte) (n int,err error).
B. Có Close() error không cần Read.
C. Có String() string không cần Read.
D. Có Read(p []byte) (n int,err error).
Đáp án đúng: D

Reader.Read trả n>0 và io.EOF trong cùng lần gọi; caller nên làm gì?
A. Bỏ n byte vì đã nhận được io.EOF.
B. Báo lỗi compiler do hai kết quả trái nhau.
C. Xử lý n byte nhận được rồi mới xét error.
D. Gọi Close trước mọi xử lý byte nhận được.
Đáp án đúng: C

Muốn sao chép từ Reader sang Writer mà không nạp toàn bộ vào RAM; dùng gì?
A. Dùng io.ReadAll(src) cho dữ liệu vô hạn.
B. Dùng io.Copy(dst,src) để truyền dữ liệu.
C. Dùng fmt.Sprint(dst,src) để truyền dữ liệu.
D. Dùng strings.Join(dst,src) cho hai stream.
Đáp án đúng: B

Một lời gọi io.Copy(dst,src) trả về những giá trị nào?
A. Một []byte cùng một error.
B. Một string cùng một giá trị bool.
C. Số byte int64 cùng một error.
D. Một int cùng một io.Reader mới.
Đáp án đúng: C

Muốn đọc hết một Reader có kích thước nhỏ vào []byte; chọn gì?
A. Dùng io.ReadFull(r) không có buffer.
B. Dùng io.ReadAll(r) và lưu ý bộ nhớ.
C. Dùng io.Copy(r,nil) lấy về []byte.
D. Dùng bufio.Flush(r) lấy về []byte.
Đáp án đúng: B

Giao thức yêu cầu đọc đúng số byte theo kích thước buffer; dùng gì?
A. Dùng io.ReadFull(r,buf) để đọc đủ.
B. Dùng io.ReadAll(r,buf) để đọc đủ.
C. Dùng io.Copy(r,buf) để đọc đủ.
D. Dùng io.WriteString(r,buf) để đọc đủ.
Đáp án đúng: A

Một chương trình muốn đệm các lần đọc nhỏ từ os.File; wrapper nào phù hợp?
A. Dùng bufio.NewWriter(file) làm buffer.
B. Dùng bufio.NewReader(file) làm buffer.
C. Dùng bufio.NewScanner(file) để ghi đệm.
D. Dùng bufio.NewReadWriter(file) không args.
Đáp án đúng: B

Muốn gửi log qua cùng một Write đến cả stdout và file; chọn gì?
A. Dùng io.MultiWriter cho nhiều đích ghi.
B. Dùng io.MultiReader cho nhiều đích ghi.
C. Dùng io.LimitReader cho nhiều đích ghi.
D. Dùng io.SectionReader cho nhiều đích ghi.
Đáp án đúng: A

Một nguồn dữ liệu lớn chỉ được phép đọc tối đa 1 MiB; wrapper nào?
A. Dùng io.MultiReader với ngưỡng byte.
B. Dùng io.PipeWriter với ngưỡng byte.
C. Dùng io.LimitReader với ngưỡng byte.
D. Dùng io.Discard với ngưỡng byte.
Đáp án đúng: C

Với io.Pipe, writer tiếp tục Write nhưng reader ngừng đọc; điều gì có thể xảy ra?
A. Write tự lưu dữ liệu vô hạn trong RAM.
B. Write tự bỏ dữ liệu vượt bộ đệm.
C. Write tự tạo file tạm để ghi xuống.
D. Write bị chặn để chờ dữ liệu được đọc.
Đáp án đúng: D

Muốn viết string vào io.Writer mà không chuyển thủ công sang []byte; dùng gì?
A. Dùng io.WriteString(w,s) để ghi dữ liệu.
B. Dùng io.ReadString(w,s) để ghi dữ liệu.
C. Dùng io.CopyString(w,s) để ghi dữ liệu.
D. Dùng io.LimitString(w,s) để ghi dữ liệu.
Đáp án đúng: A

Sau khi đăng ký flags qua gói flag, bước nào phân tích os.Args?
A. Gọi flag.Args() để tự parse mọi cờ.
B. Gọi flag.NFlag() để tự parse mọi cờ.
C. Gọi flag.Parse() rồi mới dùng giá trị.
D. Gọi flag.Lookup() để tự parse mọi cờ.
Đáp án đúng: C

Muốn lấy những positional args còn lại sau flag.Parse; dùng gì?
A. Dùng flag.Args() lấy slice đối số.
B. Dùng flag.NArg() lấy slice đối số.
C. Dùng flag.NFlag() lấy slice đối số.
D. Dùng flag.PrintDefaults() lấy đối số.
Đáp án đúng: A

Một thông báo lỗi CLI nên được ghi ra luồng nào?
A. Dùng os.Stdout cho các thông báo lỗi.
B. Dùng os.Stderr cho các thông báo lỗi.
C. Dùng os.Stdin cho các thông báo lỗi.
D. Dùng os.DevNull cho các thông báo lỗi.
Đáp án đúng: B

Output CLI để pipeline xử lý tiếp nên đi ra luồng nào?
A. Dùng os.Stderr cho dữ liệu kết quả.
B. Dùng os.Stdin cho dữ liệu kết quả.
C. Dùng os.Stdout cho dữ liệu kết quả.
D. Dùng os.DevNull cho dữ liệu kết quả.
Đáp án đúng: C

Một CLI muốn kết thúc thất bại với exit code 1; chọn gì?
A. Gọi os.Getpid(1) khi không thể tiếp tục.
B. Gọi os.Chdir(1) khi không thể tiếp tục.
C. Gọi os.Interrupt(1) khi không thể tiếp tục.
D. Gọi os.Exit(1) khi không thể tiếp tục.
Đáp án đúng: D

Khi code trong main gọi os.Exit(1), điều gì xảy ra với defer đang đợi?
A. Mọi hàm defer luôn chạy trước Exit.
B. Chỉ defer trong main được chạy.
C. Chỉ defer của goroutine khác được chạy.
D. Các hàm defer không được chạy trước Exit.
Đáp án đúng: D

Muốn phân biệt env var unset với biến đã đặt giá trị rỗng; dùng gì?
A. Dùng os.LookupEnv nhận string và bool.
B. Dùng os.Getenv nhận string và bool.
C. Dùng os.Environ nhận string và bool.
D. Dùng os.Setenv nhận string và bool.
Đáp án đúng: A

Muốn hiện nội dung usage mặc định của các flags đã khai báo; dùng gì?
A. Gọi flag.Parse() để in mọi usage.
B. Gọi flag.PrintDefaults() để in usage.
C. Gọi flag.NFlag() để in mọi usage.
D. Gọi flag.Lookup() để in mọi usage.
Đáp án đúng: B

CLI cần dừng công việc khi người dùng gửi interrupt trên hệ hỗ trợ; cách nào?
A. Dùng runtime.Gosched để bắt interrupt.
B. Dùng time.AfterFunc để bắt interrupt.
C. Dùng context.TODO để bắt interrupt.
D. Dùng signal.NotifyContext và gọi stop.
Đáp án đúng: D

Một công việc CLI có timeout và cần giải phóng timer; dùng gì?
A. Dùng context.WithValue rồi gọi cancel.
B. Dùng context.Background rồi gọi cancel.
C. Dùng context.WithTimeout rồi gọi cancel.
D. Dùng context.TODO rồi gọi cancel.
Đáp án đúng: C

Ứng dụng cần chạy chương trình ngoài mà không dùng shell; API nào phù hợp?
A. Dùng os.StartFile(name,args...) tạo Cmd.
B. Dùng exec.Command(name,args...) tạo Cmd.
C. Dùng fmt.Command(name,args...) tạo Cmd.
D. Dùng runtime.Command(name,args...) tạo Cmd.
Đáp án đúng: B

Sau exec.Command("echo","hi") nhưng chưa Run/Start, trạng thái process nào đúng?
A. Chưa có tiến trình con được khởi chạy.
B. Tiến trình con đã hoàn tất ngay lập tức.
C. Tiến trình con đã tự chạy trong background.
D. Tiến trình con đã được gửi tới shell.
Đáp án đúng: A

Muốn chạy Cmd đồng bộ và nhận error khi child kết thúc; dùng gì?
A. Dùng cmd.Run() thực hiện Start và Wait.
B. Dùng cmd.Start() thực hiện Start và Wait.
C. Dùng cmd.Wait() thực hiện Start và Wait.
D. Dùng cmd.Process() thực hiện Start và Wait.
Đáp án đúng: A

Đã gọi cmd.Start() thành công; bước nào lấy kết quả kết thúc của child?
A. Gọi cmd.Run() để chỉ đợi tiến trình.
B. Gọi cmd.Output() để chỉ đợi tiến trình.
C. Gọi cmd.Wait() để đợi tiến trình xong.
D. Gọi cmd.Start() lần nữa để đợi.
Đáp án đúng: C

Muốn thu stdout của child thành []byte cùng error; method nào phù hợp?
A. Dùng cmd.CombinedOutput() chỉ cho stdout.
B. Dùng cmd.Output() cho stdout và error.
C. Dùng cmd.Run() trả []byte cùng error.
D. Dùng cmd.Start() trả []byte cùng error.
Đáp án đúng: B

Muốn thu stdout và stderr của child vào cùng []byte; chọn gì?
A. Dùng cmd.Output() cho cả hai luồng.
B. Dùng cmd.Run() cho cả hai luồng.
C. Dùng cmd.Start() cho cả hai luồng.
D. Dùng cmd.CombinedOutput() cho cả hai.
Đáp án đúng: D

Một command con phải bị hủy khi context hết deadline; tạo Cmd như thế nào?
A. Dùng exec.CommandWithTimeout(name,args...).
B. Dùng exec.CommandContext(ctx,name,args...).
C. Dùng exec.NewCommand(ctx,name,args...).
D. Dùng os.CommandContext(ctx,name,args...).
Đáp án đúng: B

Muốn child đọc dữ liệu từ stdin của parent CLI; cấu hình nào?
A. Gán cmd.Stdout=os.Stdin trước khi Run.
B. Gán cmd.Stderr=os.Stdin trước khi Run.
C. Gán cmd.Dir=os.Stdin trước khi Run.
D. Gán cmd.Stdin=os.Stdin trước khi Run.
Đáp án đúng: D

Muốn child chạy trong thư mục riêng; property nào của Cmd phù hợp?
A. Đặt cmd.Env thành đường dẫn thư mục.
B. Đặt cmd.Path thành đường dẫn thư mục.
C. Đặt cmd.Stdin thành đường dẫn thư mục.
D. Đặt cmd.Dir thành đường dẫn thư mục.
Đáp án đúng: D

Muốn child thừa hưởng env hiện tại và thêm một biến; chọn gì?
A. Gán cmd.Env=[]string{entry} để giữ toàn bộ.
B. Gán cmd.Dir=append(os.Environ(),entry).
C. Gán cmd.Env=append(os.Environ(),entry).
D. Gán os.Args=append(os.Environ(),entry).
Đáp án đúng: C

Cmd chạy child trả exit code khác 0; muốn truy cập lỗi với type phù hợp?
A. Dùng errors.As để lấy *exec.ExitError.
B. Dùng errors.Is để lấy *exec.Cmd.
C. Dùng errors.As để lấy *os.File.
D. Dùng errors.Is để lấy *flag.FlagSet.
Đáp án đúng: A

Khi có *exec.ExitError, method nào lấy exit code của child?
A. Dùng ExitCode() để nhận mã thoát.
B. Dùng ErrorCode() để nhận mã thoát.
C. Dùng ProcessID() để nhận mã thoát.
D. Dùng ExitStatus() để nhận mã thoát.
Đáp án đúng: A

Muốn đếm rune thay vì số byte trong string Go; chọn gì?
A. Dùng len(s) để đếm số rune.
B. Dùng utf8.RuneCountInString(s).
C. Dùng cap(s) để đếm số rune.
D. Dùng bytes.Count(s) để đếm rune.
Đáp án đúng: B

Một string Go có thể chứa byte không phải UTF-8 hợp lệ; API nào kiểm tra?
A. Dùng utf8.RuneLen(s) xác minh.
B. Dùng strings.TrimSpace(s) xác minh.
C. Dùng strconv.Quote(s) xác minh.
D. Dùng utf8.ValidString(s) xác minh.
Đáp án đúng: D

Muốn tách string thành token bằng whitespace Unicode liên tiếp; dùng gì?
A. Dùng strings.Split(s," ") cho mọi Unicode space.
B. Dùng strings.Fields(s) để tạo token.
C. Dùng strings.Cut(s," ") cho mọi Unicode space.
D. Dùng strings.Trim(s," ") để tạo token.
Đáp án đúng: B

Muốn parse "123" thành int và nhận lỗi khi chuỗi không hợp lệ; chọn gì?
A. Dùng strconv.Itoa(s) nhận int,error.
B. Dùng strconv.Atoi(s) nhận int,error.
C. Dùng strconv.FormatInt(s) nhận int,error.
D. Dùng strconv.AppendInt(s) nhận int,error.
Đáp án đúng: B

Muốn chuyển int thành chuỗi thập phân mà không qua fmt; dùng gì?
A. Dùng strconv.Itoa(n) để tạo string.
B. Dùng strconv.Atoi(n) để tạo string.
C. Dùng strconv.ParseInt(n) để tạo string.
D. Dùng strconv.Unquote(n) để tạo string.
Đáp án đúng: A

Cần parse "1011" thành int64 theo hệ cơ số 2; chọn gì?
A. Dùng strconv.ParseInt(s,2,64) phù hợp.
B. Dùng strconv.ParseUint(s,10,64) phù hợp.
C. Dùng strconv.FormatInt(s,2,64) phù hợp.
D. Dùng strconv.Atoi(s,2,64) phù hợp.
Đáp án đúng: A

Muốn xuất []byte checksum thành chuỗi hexadecimal; chọn gì?
A. Dùng hex.DecodeString(data) phù hợp.
B. Dùng json.MarshalToString(data) phù hợp.
C. Dùng hex.EncodeToString(data) phù hợp.
D. Dùng binary.EncodeString(data) phù hợp.
Đáp án đúng: C

Muốn ghi uint32 theo little endian vào buffer đủ chỗ; chọn gì?
A. Dùng binary.BigEndian.PutUint32(buf,n).
B. Dùng binary.NativeEndian.PutUint16(buf,n).
C. Dùng binary.AppendVarint(buf,n).
D. Dùng binary.LittleEndian.PutUint32(buf,n).
Đáp án đúng: D

Muốn đọc binary struct có kích thước cố định từ io.Reader; dùng gì?
A. Dùng binary.Write(r,order,&value) phù hợp.
B. Dùng binary.Read(r,order,&value) phù hợp.
C. Dùng gob.NewEncoder(r).Encode(value).
D. Dùng json.NewEncoder(r).Encode(value).
Đáp án đúng: B

Sau khi csv.Writer ghi nhiều record, cần bước nào để xác minh lỗi cuối?
A. Gọi Close rồi bỏ mọi error đã có.
B. Gọi Reset rồi kiểm tra Reader.Error().
C. Gọi Flush rồi kiểm tra Writer.Error().
D. Gọi ReadAll rồi kiểm tra io.EOF.
Đáp án đúng: C

Muốn lấy một record từ csv.Reader với dữ liệu có dấu phẩy/quote; method nào?
A. Dùng Read() nhận []string và error.
B. Dùng Decode() nhận []string và error.
C. Dùng Scan() nhận []string và error.
D. Dùng ReadByte() nhận []string và error.
Đáp án đúng: A

Field Count=0 và gắn tag json:"count,omitempty"; kết quả thông thường?
A. Luôn ghi count với số nguyên 0.
B. Bỏ key count khỏi object kết quả.
C. Luôn ghi count với giá trị null.
D. Luôn panic nếu Count có giá trị 0.
Đáp án đúng: B

Muốn giải mã []byte JSON vào biến struct đã khai báo; chọn gì?
A. Dùng json.Marshal(data,&value).
B. Dùng json.NewEncoder(data).
C. Dùng json.Unmarshal(data,&value).
D. Dùng json.Valid(data,&value).
Đáp án đúng: C

Unmarshal nhận JSON sai cú pháp; phương thức báo lỗi thông thường nào?
A. Trả nil error và tự bỏ dữ liệu.
B. Tự ghi stderr nhưng trả nil error.
C. Luôn panic mà không trả error.
D. Trả error khác nil cho caller xử lý.
Đáp án đúng: D

json.Decoder mặc định gặp unknown field của struct đích thì xử lý sao?
A. Từ chối field lạ bằng syntax error.
B. Bỏ qua field lạ nếu không bật strict.
C. Tự thêm field mới vào struct runtime.
D. Tự gửi field lạ vào global map.
Đáp án đúng: B

Muốn decoder từ chối field lạ khi Decode vào struct; bật gì?
A. Gọi decoder.AllowUnknownFields(false).
B. Gọi decoder.StrictMode(true).
C. Gọi decoder.DisallowUnknownFields().
D. Gọi decoder.DisableExtraFields().
Đáp án đúng: C

Khi giải JSON number vào map[string]any theo mặc định, type của số?
A. Dùng int64 nếu không cấu hình thêm.
B. Dùng float64 nếu không cấu hình thêm.
C. Dùng json.Number trong mọi trường hợp.
D. Dùng decimal.Decimal trong mọi trường hợp.
Đáp án đúng: B

Muốn dùng json.Number thay vì float64 khi Decode vào interface; dùng gì?
A. Gọi decoder.UseInt64() trước Decode.
B. Gọi decoder.StrictNumber() trước Decode.
C. Gọi decoder.UseNumber() trước Decode.
D. Gọi decoder.UseDecimal() trước Decode.
Đáp án đúng: C

Một CLI xuất JSON object theo từng dòng vào Writer; dùng gì cho tiện?
A. Dùng json.NewDecoder(w).Decode từng value.
B. Dùng json.NewEncoder(w).Encode từng value.
C. Dùng json.Marshal(w) cho từng value.
D. Dùng json.Valid(w) cho từng value.
Đáp án đúng: B

Muốn chắc chắn chỉ có một JSON value trong stream sau Decode đầu; bước nào?
A. Giả định Decode đầu đã ăn hết stream.
B. Decode tiếp và kiểm tra io.EOF ở cuối.
C. Gọi Encoder.Encode(nil) để xác nhận.
D. Gọi json.Valid cho object đã đọc.
Đáp án đúng: B

Thêm //go:generate rồi chỉ chạy go build; điều gì đúng?
A. Build luôn sinh mã trước khi compile.
B. Build luôn sinh mã sau khi link xong.
C. Build tự bỏ qua source do generator tạo.
D. Build không tự chạy lệnh generate trước đó.
Đáp án đúng: D

Một comment //go:generate tool -out gen.go định nghĩa điều gì?
A. Một lệnh chạy ở mọi lần go test.
B. Một lệnh tự chạy khi binary khởi động.
C. Một lệnh do go generate sẽ thực thi.
D. Một lệnh tự chạy khi go mod tidy.
Đáp án đúng: C

Muốn CI kiểm tra output sinh mã không bị thay đổi vô ý; cách nào?
A. Sinh lại rồi so diff với artifact đã chốt.
B. Chỉ đo thời gian chạy tool sinh mã.
C. Chỉ xem generator có in SUCCESS không.
D. Chỉ kiểm tra số file có đuôi .go.
Đáp án đúng: A

Với //go:embed config.json, dữ liệu có mặt trong binary khi nào?
A. Chỉ khi binary gọi os.Open lúc chạy.
B. Chỉ sau khi app tải file từ internet.
C. Tại thời điểm build nhờ nhúng vào binary.
D. Chỉ sau khi app ghi file ra thư mục.
Đáp án đúng: C

Muốn khai báo vùng file nhúng có nhiều tệp qua //go:embed; kiểu nào?
A. Dùng embed.FS cho tập resource nhúng.
B. Dùng os.File cho tập resource nhúng.
C. Dùng exec.Cmd cho tập resource nhúng.
D. Dùng bufio.Reader cho tập nhúng.
Đáp án đúng: A

Generator luôn ghi timestamp làm generated file có diff dù input y hệt; cải tiến nào?
A. Ghi timestamp nanosecond để chi tiết hơn.
B. Ghi thêm random ID sau mỗi lần sinh file.
C. Đổi tên file đầu ra trên mỗi lần gọi.
D. Bỏ timestamp nếu không cần để output ổn định.
Đáp án đúng: D

Một hàm muốn biết runtime type của x bằng reflect; dùng gì?
A. Dùng reflect.TypeOf(x) nhận Type.
B. Dùng reflect.ValueOf(x) nhận Type.
C. Dùng reflect.New(x) nhận Type.
D. Dùng reflect.MakeMap(x) nhận Type.
Đáp án đúng: A

Muốn lấy một reflect.Value từ x cho các thao tác reflection; dùng gì?
A. Dùng reflect.TypeOf(x) nhận Value.
B. Dùng reflect.StructOf(x) nhận Value.
C. Dùng reflect.ValueOf(x) nhận Value.
D. Dùng reflect.ArrayOf(x) nhận Value.
Đáp án đúng: C

reflect.Kind và reflect.Type khác nhau ở đặc điểm nào?
A. Kind chứa tên đầy đủ của mọi named type.
B. Kind chứa package path của mọi type.
C. Kind luôn chứa tất cả struct tag.
D. Kind là nhóm kiểu cơ bản bên dưới Type.
Đáp án đúng: D

reflect.TypeOf(nil) được gọi với nil interface; kết quả là gì?
A. Trả reflect.Invalid dưới dạng Type.
B. Trả một Type của built-in interface.
C. Trả nil do không có dynamic type.
D. Trả Type mang tên nil trong Go.
Đáp án đúng: C

reflect.ValueOf(nil).IsValid() trả giá trị gì?
A. Trả true vì nil được chấp nhận.
B. Trả false vì Value không hợp lệ.
C. Gây panic do ValueOf(nil) bị cấm.
D. Trả một Type để biểu thị nil.
Đáp án đúng: B

Trước khi gọi SetInt trên reflect.Value tùy biến, nên kiểm tra gì?
A. Chỉ kiểm tra IsZero của mọi Value.
B. Chỉ kiểm tra NumField của mọi Value.
C. Kiểm tra CanSet và Kind tương thích.
D. Chỉ kiểm tra String của mọi Value.
Đáp án đúng: C

Một struct tag json:"id" cần được lấy bằng key json; chọn gì?
A. Dùng field.Name.Get("json") phù hợp.
B. Dùng field.Kind.Get("json") phù hợp.
C. Dùng field.Type.Get("json") phù hợp.
D. Dùng field.Tag.Get("json") phù hợp.
Đáp án đúng: D

Gọi reflect.Value.IsNil trên giá trị có Kind int gây điều gì?
A. Panic vì IsNil không hỗ trợ int Kind.
B. Trả false vì int không chứa nil.
C. Trả true khi int hiện có giá trị 0.
D. Trả nil interface thay cho giá trị bool.
Đáp án đúng: A

Một interface value chứa nhiều concrete type; muốn kiểm tra type không dùng reflect; chọn gì?
A. Dùng channel select trên interface value.
B. Dùng type switch trên interface value.
C. Dùng goto tới mỗi type của interface.
D. Dùng switch trên pointer của interface.
Đáp án đúng: B

Type assertion x.(T) sai kiểu ở dạng một giá trị làm gì?
A. Trả nil trong mọi phép assertion sai.
B. Trả zero value của T mà không báo.
C. Đổi x thành chuỗi rồi parse sang T.
D. Panic nếu phép assertion không đúng.
Đáp án đúng: D

Muốn type assertion an toàn khi sai kiểu; cú pháp nào phù hợp?
A. Dùng v := x.(T) và kiểm tra nil.
B. Dùng v := reflect.TypeOf(x) rồi parse.
C. Dùng v,ok := x.(T) và kiểm tra ok.
D. Dùng v := fmt.Sprint(x) rồi xét ok.
Đáp án đúng: C

Một file Go muốn gọi C API qua cgo phải dùng import nào?
A. Dùng import "cgo" cùng preamble thích hợp.
B. Dùng import "native" cùng preamble thích hợp.
C. Dùng import "libc" cùng preamble thích hợp.
D. Dùng import "C" cùng preamble thích hợp.
Đáp án đúng: D

Muốn truyền include path cho C compiler trong cgo, directive nào?
A. Dùng #cgo LDFLAGS: trong preamble.
B. Dùng #cgo GOFLAGS: trong preamble.
C. Dùng #cgo TARGET: trong preamble.
D. Dùng #cgo CFLAGS: trong preamble.
Đáp án đúng: D

C.CString(s) cấp phát chuỗi trên heap C; khi dùng xong cần gì?
A. Dựa vào Go GC tự giải phóng vùng C.
B. Chỉ gán s="" để giải phóng vùng C.
C. Giải phóng allocation C theo đúng ownership.
D. Không free nếu C API dùng const char*.
Đáp án đúng: C

Truyền kết quả C.CString vào C.free thường cần dạng pointer nào?
A. Dùng reflect.Pointer(ptr) khi gọi C.free.
B. Dùng runtime.Pointer(ptr) khi gọi C.free.
C. Dùng os.Pointer(ptr) khi gọi C.free.
D. Dùng unsafe.Pointer(ptr) khi gọi C.free.
Đáp án đúng: D

C API trả pointer tới chuỗi char* kết thúc bằng NUL; lấy Go string bằng gì?
A. Dùng C.GoString(ptr) để sao chép.
B. Dùng C.CString(ptr) để sao chép.
C. Dùng C.GoBytes(ptr) khi không biết len.
D. Dùng string(ptr) để chuyển trực tiếp.
Đáp án đúng: A

Một API C muốn giữ Go pointer sau khi lời gọi trả về; cần xem xét gì?
A. Quy tắc cgo pointer và việc pinning dữ liệu.
B. Go GC luôn pin mọi Go pointer vô hạn.
C. Mọi Go pointer đều có thể giữ trực tiếp.
D. Go luôn tự tạo bản sao vùng C phù hợp.
Đáp án đúng: A

Một chương trình gọi C function cực ngắn hàng triệu lần; overhead nào nên đo?
A. Chỉ chi phí ghi file JSON của fmt.
B. Chi phí gọi qua ranh giới Go và C.
C. Chỉ chi phí render HTML của Go.
D. Chỉ chi phí sinh mã từ go generate.
Đáp án đúng: B

Một project cgo cross-compile lỗi dù build host được; kiểm tra yếu tố nào?
A. Chỉ giá trị GOROOT mà bỏ target.
B. Chỉ số goroutine chạy khi compile.
C. Chỉ độ dài tên package của source.
D. C compiler và native libs cho target OS/arch.
Đáp án đúng: D

Muốn C gọi lại exported Go function, cơ chế nào cần đọc?
A. Quy tắc //export dành cho cgo callbacks.
B. Quy tắc //go:embed dành cho callbacks.
C. Quy tắc //go:generate dành cho callbacks.
D. Quy tắc //line dành cho callbacks.
Đáp án đúng: A

Muốn biên dịch Go chạy WebAssembly trong browser với JS runtime; chọn gì?
A. Dùng GOOS=linux GOARCH=wasm làm target.
B. Dùng GOOS=windows GOARCH=js làm target.
C. Dùng GOOS=js GOARCH=wasm làm target.
D. Dùng GOOS=darwin GOARCH=wasm làm target.
Đáp án đúng: C

Một browser cần runtime script hỗ trợ binary Go js/wasm; script nào?
A. Dùng runtime_exec.go tương ứng phiên bản Go.
B. Dùng wasm_runtime.dll tương ứng phiên bản Go.
C. Dùng browser_native.so tương ứng phiên bản Go.
D. Dùng wasm_exec.js tương ứng phiên bản Go.
Đáp án đúng: D

Muốn Go wasm đọc một JS value qua package chuẩn; chọn package nào?
A. Dùng os/exec cho JavaScript interop.
B. Dùng debug/elf cho JavaScript interop.
C. Dùng encoding/gob cho JavaScript interop.
D. Dùng syscall/js cho JavaScript interop.
Đáp án đúng: D

Muốn đăng ký Go callback làm JavaScript function; API nào phù hợp?
A. Dùng js.ValueOf(fn) tạo callback.
B. Dùng js.FuncOf(fn) tạo callback.
C. Dùng js.CopyBytesToGo(fn) tạo callback.
D. Dùng js.TypeOf(fn) tạo callback.
Đáp án đúng: B

Ứng dụng js/wasm chạy trong browser cần gọi process native host bằng os/exec; điều nào đúng?
A. Có thể chạy mọi native process của host.
B. Có thể gọi shell host khi browser bật JS.
C. Có thể chạy mọi cgo library trong browser.
D. Không thể dựa vào native process của host.
Đáp án đúng: D

Muốn build Go cho WASI Preview 1 thay cho browser JS; chọn target nào?
A. Dùng GOOS=wasip1 GOARCH=wasm phù hợp.
B. Dùng GOOS=js GOARCH=wasm phù hợp.
C. Dùng GOOS=wasi GOARCH=js phù hợp.
D. Dùng GOOS=linux GOARCH=wasi phù hợp.
Đáp án đúng: A

Một app nhắm wasip1/wasm muốn import syscall/js; điều gì cần lưu ý?
A. syscall/js dùng được mọi target wasm.
B. syscall/js chỉ dùng trên host linux.
C. syscall/js thuộc package os/exec.
D. syscall/js chỉ dành cho target js/wasm.
Đáp án đúng: D

Một wasm module trong browser cần đọc tùy ý file của host; hạn chế nào?
A. Wasm luôn được tự cấp quyền root.
B. Build flag luôn mở mọi thư mục.
C. Quyền truy cập do sandbox host kiểm soát.
D. Browser luôn cho đọc toàn bộ file.
Đáp án đúng: C

Muốn đổi Go string thành JavaScript string value qua syscall/js; dùng gì?
A. Dùng js.ValueOf(text) với kiểu được hỗ trợ.
B. Dùng js.Global(text) để đổi kiểu value.
C. Dùng js.FuncOf(text) để đổi kiểu value.
D. Dùng js.CopyBytesToJS(text) cho string.
Đáp án đúng: A

Khi chạy binary js/wasm bằng wasm_exec.js từ Go phiên bản cũ, rủi ro nào?
A. Luôn tương thích vì wasm không thay đổi.
B. Có thể không tương thích giữa binary và runtime.
C. Script tự nâng version khi tải trang.
D. Compiler tự đổi script trong browser.
Đáp án đúng: B

Một CLI không muốn để lại file output nửa chừng khi ghi lỗi; nên làm gì?
A. Ghi file cuối rồi bỏ qua mọi lỗi phát sinh.
B. Chỉ gọi os.Create mà không kiểm tra lỗi.
C. Ghi file tạm rồi đổi tên khi đã xác minh.
D. Chỉ đổi đuôi tên file sau khi mở.
Đáp án đúng: C

Một CLI muốn lấy *os.PathError trong chuỗi error đã wrap; dùng gì?
A. Dùng errors.Is để truy vấn kiểu lỗi.
B. Dùng errors.New để truy vấn kiểu lỗi.
C. Dùng errors.As để truy vấn kiểu lỗi.
D. Dùng os.IsExist để truy vấn kiểu lỗi.
Đáp án đúng: C

Một io.Reader trả n>0 cùng error; caller nên làm gì?
A. Bỏ mọi dữ liệu nếu error khác nil.
B. Xử lý dữ liệu và xem xét lỗi trả về.
C. Bỏ error nếu n lớn hơn 0.
D. Panic vì Reader không hợp lệ.
Đáp án đúng: B

Dùng io.ReadAll để đọc stdin không có giới hạn có nguy cơ nào?
A. ReadAll tự chuyển dữ liệu vào đĩa tạm.
B. ReadAll tự dừng ở 64 KiB byte.
C. RAM tăng theo kích thước dữ liệu người dùng.
D. ReadAll tự timeout sau một giây.
Đáp án đúng: C

Nhiều goroutine gọi Write cùng bufio.Writer; cần điều chỉnh gì?
A. Đồng bộ truy cập vì Writer không thread-safe.
B. Không cần đồng bộ vì Writer luôn atomic.
C. Không cần đồng bộ nếu dữ liệu là ASCII.
D. Mỗi goroutine tự có mutex ngầm trong Writer.
Đáp án đúng: A

Cần sinh token bí mật bằng nguồn ngẫu nhiên trong Go stdlib; dùng gì?
A. Dùng math/rand thay vì crypto/rand.
B. Dùng time.Now thay vì crypto/rand.
C. Dùng crypto/rand thay vì math/rand.
D. Dùng os.Getpid thay vì crypto/rand.
Đáp án đúng: C
