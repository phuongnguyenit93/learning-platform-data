Khi biên dịch một project C# managed thông thường, assembly thường chứa thành phần nào cho CLR?
A. Mã máy x64 đã tối ưu riêng cho CPU đang chạy
B. Mã WebAssembly cùng metadata của module
C. Mã native sẵn cho mọi kiến trúc của runtime
D. Mã CIL cùng metadata kiểu và thành viên
Đáp án đúng: D

Khi JIT biên dịch một phương thức .NET lần đầu, công việc chính của nó là gì?
A. Dịch lại tệp nguồn C# thành assembly mới
B. Dịch IL của phương thức sang mã máy đích
C. Chỉ xác minh IL rồi để CPU chạy IL trực tiếp
D. Chuyển bytecode thành metadata mà không tạo mã máy
Đáp án đúng: B

Một phương thức được gọi nhiều lần khi bật tiered compilation; CLR có thể tối ưu nó thế nào?
A. Giữ nguyên mã native đầu tiên trong mọi tier
B. Chỉ chọn mã tối ưu trước lần gọi đầu tiên
C. Thay mã biên dịch nhanh bằng mã tối ưu hơn
D. Biên dịch lại toàn bộ assembly khi mỗi call xảy ra
Đáp án đúng: C

Khi publish với ReadyToRun, phát biểu nào đúng về JIT trong ứng dụng .NET?
A. Có mã native tạo trước nhưng JIT vẫn có thể chạy
B. Mọi phương thức bị cấm JIT trong mọi tình huống
C. Chỉ sinh IL và không có mã native tạo trước
D. Buộc chuyển ứng dụng sang cơ chế Native AOT
Đáp án đúng: A

Khi publish một ứng dụng phù hợp bằng Native AOT, khác biệt chính so với JIT lúc chạy là gì?
A. Mã IL được JIT cho mọi phương thức khi gọi
B. Mọi đối tượng được cấp phát trên stack thay heap
C. GC bị loại bỏ khỏi các ứng dụng có object
D. Mã native được biên dịch trước lúc phát hành
Đáp án đúng: D

Một assembly .NET được tải trên hai kiến trúc CPU khác nhau; vì sao mã IL phù hợp với cả hai?
A. IL luôn là tập lệnh x64 chạy trực tiếp mọi nơi
B. CPU tự thực hiện toàn bộ metadata của assembly
C. Trình liên kết sửa nguồn C# ở mỗi lần mở ứng dụng
D. Runtime đích có thể biên dịch IL cho kiến trúc
Đáp án đúng: D

Một struct là trường dữ liệu của một đối tượng class trên managed heap; dữ liệu struct thường nằm ở đâu?
A. Luôn nằm trên stack của hàm tạo object
B. Nằm trong bố trí bộ nhớ của object chứa nó
C. Luôn có một object heap riêng cho mỗi struct
D. Chỉ nằm trong vùng nhớ static của runtime
Đáp án đúng: B

Đoạn mã gán một biến struct vào biến struct khác bằng toán tử =; kết quả cơ bản là gì?
A. Giá trị các trường được sao chép sang biến đích
B. Hai biến luôn tham chiếu cùng struct ban đầu
C. Struct tự bị boxing thành object trước khi gán
D. CLR luôn thay phép gán bằng một con trỏ alias
Đáp án đúng: A

Sau `Customer b = a` với Customer là class, hai biến có quan hệ thế nào nếu a khác null?
A. Hai biến tham chiếu cùng một đối tượng
B. Hai biến chứa bản sao object độc lập
C. Biến a trở nên null sau phép gán
D. Biến b chứa object bị boxing từ a
Đáp án đúng: A

Khi thực hiện `object boxed = 42` trong C#, thao tác boxing về mặt ngữ nghĩa là gì?
A. Biến int tại stack thành tham chiếu bất biến
B. Chuyển kiểu int thành dữ liệu nullable
C. Tạo đối tượng chứa bản sao của giá trị int
D. Tạo tham chiếu trực tiếp tới biến int ban đầu
Đáp án đúng: C

Sau `object boxed = 42`, thao tác `(int)boxed` tạo kết quả như thế nào?
A. Dùng tham chiếu có thể sửa ngay object boxed
B. Chuyển mọi kiểu số trong object sang int tự động
C. Trả một con trỏ trỏ vào vùng nhớ managed heap
D. Unbox giá trị int đúng kiểu sang biến giá trị
Đáp án đúng: D

Một bộ sưu tập lưu hàng triệu số nguyên; vì sao List<int> thường tránh boxing hơn ArrayList?
A. List<int> ép mọi phần tử sang object trước khi lưu
B. List<int> lưu phần tử theo kiểu giá trị cụ thể
C. ArrayList tự loại bỏ object box trong các phép thêm
D. List<int> chỉ chấp nhận giá trị có tham chiếu class
Đáp án đúng: B

Khi gán một giá trị struct vào biến có kiểu interface mà struct triển khai, chi phí nào có thể phát sinh?
A. Chuyển struct thành ref struct ngay trên stack
B. Biến interface thành một kiểu generic mới khi chạy
C. Boxing khi chuyển giá trị sang tham chiếu interface
D. Tự động tái sử dụng stack frame của struct gốc
Đáp án đúng: C

Vòng lặp nối một chuỗi lớn bằng `text += part` hàng nghìn lần; lựa chọn nào thường giảm chuỗi tạm?
A. Dùng phép cộng string cho mỗi lượt như trước
B. Dùng StringBuilder để tích lũy các đoạn văn bản
C. Dùng string.Concat lồng nhau sau mỗi vòng lặp
D. Dùng ToString trên chuỗi sau từng lần thêm
Đáp án đúng: B

Trong GC .NET theo thế hệ, một đối tượng mới nhỏ thường được cấp phát ở đâu?
A. Trực tiếp trong thế hệ 2 của GC
B. Trong Pinned Object Heap mặc định
C. Trên managed heap của thế hệ 0
D. Trên Large Object Heap cho mọi object
Đáp án đúng: C

Vì sao GC thế hệ 0 được thu gom tương đối thường xuyên trong nhiều ứng dụng .NET?
A. Mọi đối tượng thế hệ 0 luôn sống suốt tiến trình
B. Thế hệ 0 chỉ chứa tài nguyên native không quản lý
C. GC thế hệ 0 buộc ứng dụng đóng mọi file handle
D. Nhiều đối tượng ngắn hạn chết trước khi được nâng
Đáp án đúng: D

GC xác định một object còn sống để không thu gom dựa trên điều gì?
A. Object còn tên biến trong mã nguồn ban đầu
B. Object có thời điểm tạo mới hơn các object khác
C. Khả năng truy cập từ GC roots đang còn hiệu lực
D. Object đã triển khai interface IDisposable
Đáp án đúng: C

Một đối tượng sống qua nhiều lần thu gom GC; nhận định nào đúng về thế hệ của nó?
A. Đối tượng phải được chuyển xuống thế hệ 0
B. Đối tượng có thể được nâng lên thế hệ cao hơn
C. Đối tượng bị hủy ngay sau lần thu gom thứ hai
D. Đối tượng luôn được cố định tại vùng nhớ cũ
Đáp án đúng: B

Một mảng byte có kích thước khoảng 100.000 byte được cấp phát trên managed heap; vùng nào thường được dùng?
A. Small Object Heap thế hệ 0 cho mọi mảng lớn
B. Pinned Object Heap cho mọi mảng byte thông thường
C. Stack frame của phương thức tạo ra mảng
D. Large Object Heap với ngưỡng khoảng 85 KB
Đáp án đúng: D

Một ứng dụng cần nhiều mảng được pin trong thời gian dài; POH của .NET hiện đại có mục tiêu nào?
A. Chuyển mọi cấp phát managed thành bộ nhớ native
B. Bỏ yêu cầu pin khi truyền pointer cho mã native
C. Tách một số object được pin khỏi heap di chuyển
D. Làm cho mọi mảng trên POH được thu gom tức thì
Đáp án đúng: C

Một đối tượng không còn reachable nhưng giữ file handle hệ điều hành; GC có bảo đảm đóng file ngay không?
A. Có, GC tự đóng tất cả handle ngay lúc mất tham chiếu
B. Có, finalizer luôn chạy trước khi hàm hiện tại trả về
C. Không, cần cơ chế giải phóng tài nguyên xác định
D. Có, thế hệ 0 luôn gọi Dispose cho mọi object
Đáp án đúng: C

Khi viết `using var stream = ...` cho một IDisposable, thời điểm giải phóng chính là khi nào?
A. Dispose được gọi khi rời phạm vi dùng biến
B. Dispose được gọi ngay sau phép khởi tạo biến
C. Dispose chỉ chạy khi GC thu gom thế hệ 2
D. Dispose chạy khi phương thức JIT lại lần nữa
Đáp án đúng: A

Vì sao không nên dựa vào finalizer để đóng kết nối cần giải phóng đúng thời điểm?
A. Không biết chính xác khi nào finalizer sẽ chạy
B. Finalizer luôn gọi ngay sau mỗi câu lệnh using
C. Finalizer bắt buộc chạy ở cùng thread với caller
D. Finalizer thay thế hoàn toàn giao thức Dispose
Đáp án đúng: A

Một class bọc native handle cần dọn dẹp an toàn cả khi người dùng quên Dispose; cách nào phù hợp?
A. Chỉ lưu handle trong trường int thông thường
B. Dùng SafeHandle để quản lý vòng đời handle
C. Chỉ gọi GC.Collect trước mỗi thao tác native
D. Gán handle vào biến local của hàm khởi tạo
Đáp án đúng: B

Ứng dụng có độ trễ quan trọng định gọi GC.Collect sau mỗi request để giảm RAM; đánh giá nào đúng?
A. Có thể làm tăng pause và phá chiến lược GC
B. Luôn làm throughput tăng nhờ dọn mọi vùng nhớ
C. Tự chuyển mọi object sống sang stack frame
D. Bảo đảm không còn object reachable sau lời gọi
Đáp án đúng: A

Một mảng managed được truyền bằng con trỏ sang native code trong khối `fixed`; mục đích chính là gì?
A. Ngăn GC thu gom mọi object của toàn tiến trình
B. Chuyển mảng thành stackalloc không cần pin
C. Sao chép mảng sang bộ nhớ native vĩnh viễn
D. Ngăn GC di chuyển mảng trong thời gian pin
Đáp án đúng: D

Vì sao giữ nhiều object pinned kéo dài có thể ảnh hưởng hiệu năng GC?
A. Có thể cản trở việc di chuyển và nén heap
B. Khiến mọi object không thể được tạo mới
C. Buộc mọi thread chạy trên một lõi CPU
D. Làm mất toàn bộ metadata của assembly
Đáp án đúng: A

Một API nhận `Span<byte>` từ mảng mà không tạo bản sao; Span<T> thể hiện đặc điểm nào?
A. Container tự cấp phát và sở hữu mảng mới
B. Con trỏ tự kéo dài lifetime của mọi tài nguyên
C. View liên tiếp không sở hữu bộ nhớ của mảng
D. Class có thể lưu giữ qua mọi await tùy ý
Đáp án đúng: C

Khi gọi `span.Slice(10, 20)` với range hợp lệ, điều gì xảy ra với dữ liệu nền?
A. Sao chép 20 phần tử vào mảng managed mới
B. Ghi đè 20 phần tử đầu vào bằng giá trị 0
C. Chuyển mảng nguồn sang một heap khác
D. Tạo view con dùng chung cùng vùng bộ nhớ
Đáp án đúng: D

Một phương thức chỉ cần đọc vùng byte mà không cho phép sửa qua API; kiểu tham số nào phù hợp?
A. Dùng ReadOnlySpan<byte> để nhận view chỉ đọc
B. Dùng Span<byte> và trả về tham chiếu có thể ghi
C. Dùng byte[] rồi tự thay đổi mọi phần tử nguồn
D. Dùng ArraySegment<byte> với quyền ghi mặc định
Đáp án đúng: A

Vùng nhớ nhỏ với dung lượng có giới hạn và chỉ cần trong phạm vi hàm đồng bộ; kỹ thuật nào có thể giảm heap allocation?
A. Dùng new byte[] rồi trả về sau khi dùng
B. Dùng stackalloc cấp vùng nhớ tạm trên stack
C. Dùng ArrayPool.Rent và giữ mảng không trả
D. Dùng GC.Collect trước khi cấp mảng mới
Đáp án đúng: B

Một phương thức async cần giữ vùng đệm xuyên qua điểm `await`; loại abstraction nào phù hợp hơn Span<T>?
A. Giữ Span<T> sống xuyên qua điểm suspension
B. Lưu Span<T> vào một trường của class
C. Dùng ref struct làm trạng thái của async task
D. Dùng Memory<T> để lưu và truyền vùng đệm
Đáp án đúng: D

Vì sao không thể lưu `Span<char>` trực tiếp làm trường của một class C# thông thường?
A. Span<T> là interface chỉ dành cho IO
B. Span<T> là ref struct chịu giới hạn lifetime
C. Span<T> là class trừu tượng không được new
D. Span<T> là native array không có generic type
Đáp án đúng: B

Một API trả về vùng đệm từ ArrayPool<byte>.Shared.Rent(n); điều gì cần nhớ khi sử dụng nó?
A. Mảng nhận được luôn có độ dài đúng bằng n
B. Mảng luôn được xóa trắng trước khi cấp cho caller
C. Mảng nhận được có thể dài hơn kích thước n
D. Mảng được sở hữu vĩnh viễn, không cần trả về
Đáp án đúng: C

Sau khi dùng mảng thuê từ ArrayPool<T>, cách quản lý tài nguyên nào phù hợp?
A. Giữ tham chiếu và tiếp tục ghi sau Return
B. Trả mảng về pool khi đã ngừng sử dụng
C. Gọi GC.Collect để mảng tự trở lại pool
D. Gọi Marshal.FreeHGlobal trên mảng managed
Đáp án đúng: B

Một hàm cần đọc struct lớn mà không muốn sao chép và không sửa tham số; cách khai báo nào phù hợp?
A. Truyền bằng tham số out T chỉ đọc qua tham chiếu
B. Truyền bằng tham số ref T và cho phép ghi tự do
C. Truyền bằng tham số in T chỉ đọc qua tham chiếu
D. Truyền bằng tham số T để sao chép mỗi lần gọi
Đáp án đúng: C

Một hàm trả `ref` đến phần tử mảng còn sống cho người gọi; lợi ích chủ yếu là gì?
A. Cho phép truy cập phần tử mà không sao chép giá trị
B. Tự biến mảng managed thành bất biến sau khi trả
C. Tự tạo bản sao object trên heap cho người gọi
D. Tự bảo vệ phần tử khỏi mọi truy cập đồng thời
Đáp án đúng: A

Khi dùng `StructLayout(LayoutKind.Sequential)` để interop, điều gì vẫn cần kiểm tra?
A. Padding và alignment theo ABI của nền tảng đích
B. Thứ tự trường sẽ tự đảo ngược trên mọi CPU
C. CLR bỏ qua toàn bộ khai báo struct ở runtime
D. Layout bảo đảm không có byte đệm trên mọi ABI
Đáp án đúng: A

Muốn đo số byte managed được cấp phát bởi đoạn code trên thread đang chạy, API nào hữu ích?
A. Dùng GC.GetTotalMemory() để đếm từng thread
B. Dùng Process.WorkingSet để đếm từng thread
C. Dùng Stopwatch.Elapsed để đếm byte vừa cấp
D. Dùng GC.GetAllocatedBytesForCurrentThread()
Đáp án đúng: D

Khi so sánh hai cách xử lý dữ liệu bằng benchmark, cần lưu ý gì để không nhầm chi phí JIT với hiệu năng ổn định?
A. Chỉ đo một lượt đầu tiên trong Debug mode
B. Warmup và đo nhiều lượt ở chế độ Release
C. Chỉ đo một lần với profiler đang attach
D. Chỉ đo thời gian mở ứng dụng sau build
Đáp án đúng: B
