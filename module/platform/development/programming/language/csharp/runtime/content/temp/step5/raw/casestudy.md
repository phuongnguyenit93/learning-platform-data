Một dịch vụ C# được biên dịch thành DLL và chạy được trên hai hệ điều hành, nhưng nhóm cho rằng DLL chứa mã máy giống nhau; cần phân tích vai trò IL, metadata và CLR khi thực thi trên từng nền tảng.
Một nhóm xem mã IL của phương thức xử lý đơn hàng rồi kết luận mọi lệnh IL tương ứng trực tiếp một lệnh CPU, trong khi profiler ghi nhận mã máy khác; cần kiểm tra giai đoạn biên dịch JIT.
Một phương thức chạy chậm ở vài lần gọi đầu nhưng nhanh rõ sau nhiều nghìn lượt, dù input tương tự nhau; nhóm cần đánh giá warmup, tiered compilation và cách đo ổn định.
Một đợt benchmark cho kết quả khác nhau giữa Debug và Release, ngay cả khi thuật toán không thay đổi; nhóm cần xác định ảnh hưởng của tối ưu hóa JIT, debugger và cấu hình đo.
Một API tăng tốc sau khi chạy tải thực tế nhiều phút, nhưng benchmark lạnh kết luận phiên bản mới chậm hơn; nhóm cần thiết kế phép đo tách tác động của dynamic PGO với logic ứng dụng.
Một nhóm bật ReadyToRun để giảm thời gian khởi động nhưng vẫn thấy JIT hoạt động ở một số phương thức khi tải cao; cần rà mối liên hệ giữa mã tiền biên dịch và tối ưu hóa runtime.
Một thư viện dùng generic cho kiểu giá trị và kiểu tham chiếu, nhưng kích thước mã máy sinh ra không tăng như dự báo; nhóm cần kiểm tra cách runtime chuyên biệt hóa hoặc chia sẻ mã generic.
Một ứng dụng dùng reflection tạo kiểu và gọi method theo tên, khiến chiến lược NativeAOT thất bại dù bản JIT chạy đúng; nhóm cần kiểm tra khả năng phân tích tĩnh và phụ thuộc runtime.
Một lần publish có bật trimming làm mất một constructor chỉ được gọi qua reflection, nhưng local Debug vẫn hoạt động; nhóm cần truy dấu khả năng bảo toàn metadata của kiểu.
Một thư viện nạp plugin qua AssemblyLoadContext có thể thu hồi, nhưng sau khi bỏ plugin bộ nhớ vẫn tăng; nhóm cần tìm tham chiếu còn sống khiến context không unload được.
Một dịch vụ nạp nhiều phiên bản assembly cùng tên rồi gặp lỗi ép kiểu giữa đối tượng tưởng cùng class, nhóm cần phân tích danh tính kiểu gắn với assembly và ngữ cảnh nạp.
Một phương thức static bị chậm bất thường ở lần gọi đầu tiên do khởi tạo dữ liệu, nhưng nhóm gán toàn bộ chi phí đó cho JIT; cần tách class initialization và biên dịch method.
Một lớp có static constructor truy cập dữ liệu cấu hình và có thể ném exception, khiến các lần tạo đối tượng sau tiếp tục lỗi; nhóm cần phân tích trạng thái khởi tạo kiểu trên CLR.
Một method gọi qua interface trong vòng lặp nóng chậm hơn đường gọi trực tiếp trên một thiết bị, nhưng thiết bị khác không thấy khác biệt; nhóm cần đo khả năng devirtualization và profile JIT.
Một ứng dụng dùng delegate để chọn hàm xử lý cho từng gói tin, nhưng số lượng đối tượng delegate tăng mạnh; nhóm cần phân biệt việc tạo delegate, capture và vị trí cache.
Một callback lambda dùng biến local từ hàm cha và còn chạy sau khi hàm đã trả về; nhóm cần nhận diện đối tượng closure được tạo và thời gian sống của dữ liệu bị capture.
Một hệ thống dùng dynamic để gọi logic từ plugin, nhưng hiệu năng và lỗi runtime khác so với generic; nhóm cần xác định ranh giới kiểm tra kiểu và chi phí dispatch của binder.
Một service ghi log tên method qua stack trace ở mỗi request, khiến chi phí CPU tăng dù log bị lọc; nhóm cần rà việc thu thập metadata và khởi tạo stack trace ở runtime.
Một chương trình xuất bản dạng single-file vẫn yêu cầu các thư viện native ngoài mong đợi trên một máy khách; nhóm cần xác định phạm vi bundle và cơ chế nạp phụ thuộc khi thực thi.
Một đợt nâng SDK làm thời gian chạy thay đổi dù mã nguồn không đổi, nhưng image production giữ runtime cũ; nhóm cần kiểm chứng compiler, target framework và runtime được chọn khi chạy.
Một đội cho rằng mọi giá trị kiểu struct luôn nằm trên stack, nhưng struct nằm trong mảng và trong field của class; nhóm cần phân tích vị trí lưu trữ theo đối tượng chứa.
Một hàm nhận struct cấu hình lớn theo giá trị rồi được gọi hàng triệu lần, khiến profiler cho thấy thời gian copy đáng kể; nhóm cần xác định nơi phát sinh sao chép tham số.
Một struct chứa field tham chiếu tới mảng được sao chép để tạo bản nháp, nhưng sửa phần tử mảng trong bản nháp cũng ảnh hưởng bản gốc; nhóm cần phân biệt copy struct và dữ liệu được tham chiếu.
Một lập trình viên đổi class sang struct để giảm GC, nhưng struct có nhiều field và bị chép trong các API, khiến CPU tăng; nhóm cần đánh giá trade-off cấp phát và chi phí sao chép.
Một struct không có trường tham chiếu được đưa vào List<T> và nhóm vẫn báo mỗi phần tử là object riêng trên heap; cần rà cách bố trí dữ liệu trong mảng nền của List<T>.
Một class chứa chuỗi và mảng lớn được truyền qua nhiều method, nhưng team cho rằng mỗi lần truyền đối tượng làm sao chép toàn bộ dữ liệu; nhóm cần làm rõ cơ chế truyền tham chiếu.
Một array có triệu struct nhỏ được truy cập liên tục cho kết quả khác với array triệu object chứa cùng field; nhóm cần đánh giá tính liên tục bộ nhớ và chi phí truy cập gián tiếp.
Một struct ghi ra tệp bằng cách sao chép nguyên bytes của layout, rồi đọc trên kiến trúc khác bị sai do padding và endianness; nhóm cần xác định giao ước nhị phân ổn định.
Một thành phần giao tiếp native dùng StructLayout với Pack cố định, nhưng dữ liệu của một phiên bản thư viện C khác không khớp; nhóm cần đối chiếu layout managed và ABI thực tế.
Một kiểu dữ liệu dùng explicit layout để chồng field lên nhau, nhưng khi thêm tham chiếu managed vào vùng chồng lấp thì CLR từ chối nạp; nhóm cần rà giới hạn an toàn layout.
Một đội cố suy ra kích thước object từ tổng kích thước field, nhưng số đo RAM khác vì header và alignment; nhóm cần xây phương pháp đo bố trí bộ nhớ theo runtime và kiến trúc.
Một API trả về struct có thuộc tính lớn, rồi caller đọc thuộc tính qua interface khiến profiler phát hiện boxing; nhóm cần truy dấu điểm chuyển kiểu trong đường gọi.
Một phép ép struct sang object trong vòng lặp xử lý số liệu tạo ra nhiều allocation ngắn hạn, dù ban đầu không có new trong mã; nhóm cần kiểm tra boxing và các callsite liên quan.
Một tập hợp kiểu non-generic cũ nhận hàng triệu số nguyên, làm GC Gen 0 tăng; nhóm cần đánh giá việc lưu kiểu giá trị qua đường object so với collection generic.
Một logger nhận params object[] và được gọi cho mỗi sample số nguyên, nhưng đa số bản ghi bị lọc; nhóm cần xác định allocation của mảng tham số và boxing trước khi lọc.
Một phép so sánh enum trong API qua giao diện không phù hợp phát sinh allocation bất ngờ; nhóm cần kiểm tra đường gọi virtual hoặc interface có tạo hộp kiểu giá trị không.
Một struct tùy biến triển khai interface rồi được gọi qua biến interface trong vòng lặp, khiến allocation tăng; nhóm cần đối chiếu generic constraint với chuyển đổi sang interface.
Một nullable value type được truyền tới API nhận object, có trường hợp nhận null và trường hợp tạo hộp; nhóm cần kiểm tra quy tắc boxing khi Nullable<T> có hoặc không có giá trị.
Một mã dùng unbox với kiểu struct không trùng chính xác kiểu đã boxing và ném lỗi dù field giống nhau; nhóm cần rà danh tính runtime type và phép chuyển đổi.
Một kiểu readonly struct có getter chỉ đọc, nhưng khi gọi qua biến in ở một bản triển khai cũ vẫn phát sinh bản sao phòng thủ; nhóm cần phân tích tính readonly của thành viên và compiler.
Một phương thức nhận in BigRecord để tránh copy nhưng ngay bên trong lại gọi property không được đánh dấu readonly, khiến chi phí sao chép vẫn cao; nhóm cần tìm defensive copy.
Một hàm trả ref tới phần tử mảng để caller cập nhật trực tiếp, nhưng mã sau thay mảng nền trước khi dùng ref; nhóm cần đánh giá tính đúng đắn của danh tính và vòng đời dữ liệu.
Một property trả về struct đại diện trạng thái và caller cố sửa trực tiếp field của kết quả, khiến C# từ chối hoặc thay đổi không được giữ lại; nhóm cần phân tích value semantics.
Một vòng foreach trên tập struct lớn vô tình sao chép từng phần tử trước khi tính toán, trong khi thuật toán cần chỉ đọc; nhóm cần kiểm tra lựa chọn container và cách lặp.
Một nhóm đổi method trả về giá trị sang ref readonly để tránh copy, nhưng caller từng dựa vào việc nhận bản sao độc lập; nhóm cần đánh giá thay đổi hợp đồng aliasing và lifetime.
Một API lưu ref tới một phần tử List<T> để cập nhật nhanh, nhưng sau thao tác thêm phần tử làm mảng nền thay đổi; nhóm cần xác định rủi ro khi cấu trúc collection biến động.
Một lập trình viên đo sizeof của struct unmanaged rồi kết luận mọi instance managed dùng đúng từng ấy byte, nhưng profiler cho số liệu khác; nhóm cần phân biệt dữ liệu và overhead lưu trữ.
Một dịch vụ xử lý yêu cầu tăng gấp đôi lượng cấp phát mỗi giây sau refactor LINQ, nhưng heap tại một thời điểm không tăng nhiều; nhóm cần phân biệt allocation rate với kích thước live heap.
Một batch tạo vô số chuỗi tạm và GC Gen 0 chạy thường xuyên, dù không có rò rỉ bộ nhớ; nhóm cần xác định tác động của short-lived allocations lên độ trễ.
Một ứng dụng có nhiều object sống lâu được thăng lên Gen 2, nhưng đội chỉ theo dõi tổng bytes cấp phát và bỏ qua lượng dữ liệu còn sống; nhóm cần đánh giá survival và promotion.
Một API tải các mảng byte rất lớn cho mỗi request và thấy Large Object Heap tăng, làm những lần thu gom tốn thời gian; nhóm cần rà kích thước buffer và chiến lược tái sử dụng.
Một nhóm cho rằng LOH luôn được nén giống các vùng heap nhỏ, nhưng độ phân mảnh sau nhiều lần cấp phát lớn tăng; nhóm cần kiểm tra chính sách thu gom và khả năng compact của runtime.
Một tác vụ liên tục pin buffer managed trong thời gian dài, khiến bộ nhớ phân mảnh và GC khó di chuyển object; nhóm cần phân tích vị trí pin và giới hạn thời gian giữ.
Một thư viện native cần địa chỉ ổn định của buffer qua nhiều lần gọi, và nhóm muốn dùng Pinned Object Heap để giảm ảnh hưởng GC; nhóm cần xác định điều kiện hỗ trợ và quyền sở hữu.
Một hệ thống tạo GCHandle loại Pinned cho từng packet nhưng có nhánh lỗi không giải phóng handle; nhóm cần điều tra object bị giữ lại và vòng đời handle.
Một worker dùng ArrayPool<byte> để hạn chế cấp phát, nhưng quên trả mảng khi gặp exception và pool phải thuê thêm; nhóm cần theo dõi ownership và các nhánh trả buffer.
Một buffer nhạy cảm được trả vào ArrayPool rồi tái cấp cho yêu cầu khác vẫn còn dữ liệu cũ, gây rủi ro lộ thông tin; nhóm cần xác định chính sách làm sạch trước khi tái sử dụng.
Một chương trình giả định mảng thuê từ ArrayPool có đúng độ dài yêu cầu rồi ghi toàn bộ Length ra mạng, khiến payload có byte thừa; nhóm cần phân biệt capacity và số byte hợp lệ.
Một cache giữ hàng triệu object bằng Dictionary tĩnh dù người dùng đã rời hệ thống, khiến Gen 2 tăng đều; nhóm cần phân biệt giữ tham chiếu chủ động với rò rỉ do GC.
Một event publisher sống toàn ứng dụng còn subscriber chỉ tồn tại một màn hình, nhưng sau đóng màn hình vẫn giữ object cũ; nhóm cần kiểm tra danh sách delegate và thời điểm unsubscribe.
Một timer định kỳ giữ callback tới service đã dừng, làm object không được thu hồi; nhóm cần xác định vòng đời timer và các tham chiếu trong callback.
Một nhóm dùng WeakReference cho dữ liệu cache rồi coi nó như bảo đảm dữ liệu tồn tại tới cuối xử lý, gây lỗi ngẫu nhiên; nhóm cần xác định ý nghĩa tham chiếu yếu và thời điểm kiểm tra.
Một lớp bọc file stream không gọi Dispose sau khi dùng xong, dẫn tới cạn file descriptor dù GC chưa báo thiếu RAM; nhóm cần phân biệt thu gom bộ nhớ với giải phóng tài nguyên.
Một wrapper quản lý socket có finalizer phức tạp, khiến object sống thêm lâu và việc đóng kết nối bị chậm; nhóm cần đánh giá cơ chế IDisposable và thu hồi tài nguyên.
Một dịch vụ dùng SafeHandle để bọc native handle, nhưng gọi Dispose của wrapper khi tác vụ native còn dùng handle; nhóm cần kiểm tra phạm vi sở hữu và an toàn lifetime.
Một đối tượng hỗ trợ IAsyncDisposable cần gửi dữ liệu cuối tới kho lưu trữ, nhưng caller chỉ dùng using thông thường trong đường async; nhóm cần đánh giá thời điểm và cách dọn dẹp.
Một API khởi tạo nhiều object trong finalizer rồi ném exception ở nhánh lỗi, khiến tiến trình mất ổn định; nhóm cần xác định giới hạn logic được phép đặt trong finalizer.
Một dịch vụ gọi GC.Collect sau mỗi yêu cầu vì tin rằng sẽ tiết kiệm RAM, nhưng latency p99 tăng mạnh; nhóm cần đo tương quan giữa thu gom cưỡng bức và thời gian phản hồi.
Một ứng dụng cần giảm pause của GC cho tác vụ tương tác, nhưng team thay đổi latency mode mà không đo throughput và bộ nhớ; nhóm cần lập bài thử dưới tải thật.
Một tiến trình dịch vụ chạy trong container có giới hạn bộ nhớ nhưng cấu hình GC theo máy chủ lớn, dẫn tới hành vi thu gom khác với local; nhóm cần kiểm tra nhận diện tài nguyên runtime.
Một hệ thống tăng số thread đồng thời cấp phát object lớn làm áp lực GC tăng, nhưng giảm lượng thread lại giảm throughput; nhóm cần phân tích trade-off concurrency, heap và throughput.
Một service dùng object pooling cho đối tượng có trạng thái tenant, nhưng pool trả đối tượng còn dữ liệu từ người dùng trước; nhóm cần kiểm tra reset state và điều kiện tái sử dụng.
Một nhóm cache string của mọi request bằng Intern để giảm trùng lặp, khiến bộ nhớ giữ chuỗi lâu ngoài dự kiến; nhóm cần đánh giá phạm vi intern và chính sách giữ dữ liệu.
Một báo cáo ghép hàng nghìn đoạn text bằng toán tử cộng chuỗi trong vòng lặp, làm lượng object tạm tăng rõ; nhóm cần tìm chi phí chuỗi bất biến và điểm cấp phát.
Một hàm định dạng số chạy hàng triệu lần dùng ToString theo culture rồi parse lại để tính toán, khiến GC tăng; nhóm cần phân biệt dữ liệu số với định dạng giao diện.
Một pipeline LINQ có nhiều tầng Select, Where và ToList trên từng packet, khiến allocation vượt thời gian xử lý thật; nhóm cần xác định materialization và iterator trong luồng nóng.
Một hàm xử lý async thường hoàn thành đồng bộ nhưng vẫn tạo Task và state machine cho hàng triệu lượt; nhóm cần đánh giá đo đạc trước khi cân nhắc ValueTask.
Một service chuyển mọi Task thành ValueTask để tối ưu nhưng caller lại await hoặc giữ kết quả sai vòng đời, gây hành vi không đúng; nhóm cần xem hợp đồng tiêu thụ tác vụ.
Một lớp closure nắm giữ object request lớn qua callback chạy nền khiến toàn bộ dữ liệu request sống lâu hơn dự kiến; nhóm cần phân tích đồ thị tham chiếu từ callback.
Một API trả IEnumerable bằng iterator yield, nhưng enumerator còn giữ buffer lớn sau khi caller ngừng đọc giữa chừng; nhóm cần kiểm tra vòng đời enumerator và giải phóng nguồn.
Một ứng dụng tạo hàng nghìn async state machine chờ I/O nhưng heap tăng ít hơn dự báo, khiến nhóm suy ra async không bao giờ cấp phát; nhóm cần xác định đường hoàn thành và trạng thái thực.
Một developer dùng stackalloc tạo buffer lớn dựa trên kích thước input người dùng, khiến một số request gây stack overflow; nhóm cần xác định giới hạn phân bổ theo ngăn xếp.
Một bộ phân tích chuỗi dùng string.Substring hàng triệu lần để đọc từng trường, tạo nhiều chuỗi nhỏ; nhóm cần đánh giá slicing view bằng Span<char> và thời gian sống của nguồn.
Một hàm nhận ReadOnlySpan<char> để parse dữ liệu nhưng caller vẫn dùng ToString ngay đầu hàm, khiến allocation không giảm; nhóm cần rà luồng dữ liệu không cấp phát từ đầu đến cuối.
Một bộ giải mã gói tin truyền Span<byte> từ buffer mượn về cho code lưu cache lâu dài, gây vướng ràng buộc lifetime; nhóm cần xác định API sở hữu và không sở hữu bộ nhớ.
Một service lấy Span<byte> từ một phần mảng để sửa header, nhưng sau đó truyền nhầm span toàn bộ mảng tới hàm ghi dữ liệu; nhóm cần rà offset, length và hợp đồng lát cắt.
Một nhóm tin rằng Span<T> là mảng mới độc lập, nhưng sửa một lát cắt lại thay đổi buffer nguồn; nhóm cần kiểm tra tính chất view, aliasing và các bên có thể cùng đọc.
Một parser dùng ReadOnlySpan<byte> để bảo vệ dữ liệu, nhưng mảng nền vẫn bị thread khác thay đổi trong lúc parse; nhóm cần phân biệt read-only view và tính bất biến của nguồn.
Một hàm trả Span<byte> tới vùng stackalloc của chính nó, khiến compiler từ chối do vùng nhớ không còn hợp lệ; nhóm cần thiết kế giao diện không thoát lifetime stack.
Một component muốn giữ Span<T> làm field của một class xử lý lâu dài nhưng compiler không cho phép, nhóm cần phân tích ràng buộc của ref struct và chọn kiểu giữ bộ nhớ phù hợp.
Một phương thức async cần giữ buffer qua một lần await nhưng hiện dùng Span<T> trong phạm vi không hợp lệ trên compiler đích; nhóm cần xác định ranh giới await và cách truyền Memory<T>.
Một phương thức nhận Memory<byte> rồi lấy Span để đọc dữ liệu trước await, nhưng sau await owner đã trả buffer về pool; nhóm cần kiểm tra hợp đồng ownership xuyên tác vụ bất đồng bộ.
Một worker thuê MemoryPool<byte> để nhận dữ liệu mạng, nhưng giải phóng IMemoryOwner trước khi lệnh gửi hoàn thành; nhóm cần quản lý quyền sở hữu trong chu trình I/O.
Một API trả ReadOnlyMemory<char> tham chiếu dữ liệu mà caller tưởng đã sao chép độc lập, rồi chủ nguồn thay nội dung; nhóm cần xác định lifetime và tính thay đổi của vùng nhớ.
Một decoder dùng Memory<byte> phân chia thành nhiều slice cho các stage, nhưng một stage ghi đè lên vùng slice của stage khác; nhóm cần đánh giá ranh giới lát cắt và truy cập đồng thời.
Một thư viện dùng MemoryMarshal.Cast để đọc byte thành struct dữ liệu mạng, nhưng layout và alignment không đúng trên thiết bị khác; nhóm cần xác định giả định về layout trước tối ưu.
Một parser dùng BinaryPrimitives đọc số nhiều byte từ Span<byte>, nhưng file đầu vào có endian khác với môi trường xử lý; nhóm cần xác định quy tắc byte order tại giao diện dữ liệu.
Một nhóm thay Buffer.BlockCopy bằng span.CopyTo khi hai vùng nhớ chồng nhau và muốn bảo toàn dữ liệu; nhóm cần đối chiếu hành vi copy và các giả định về nguồn đích.
Một service dùng CollectionsMarshal.AsSpan để sửa List<T> nhanh, nhưng thao tác Add trong khi giữ span làm thay đổi mảng nền; nhóm cần đánh giá giới hạn an toàn của view.
Một thuật toán tránh copy bằng cách trả ref tới phần tử trong tập dữ liệu mutable, nhưng caller giữ ref qua lần resize; nhóm cần xác định ranh giới invalidation.
Một hàm dùng in để đọc readonly struct nhưng truyền sang API nhận by-value, khiến vẫn phát sinh copy lớn; nhóm cần đo toàn bộ call chain thay vì một chữ ký riêng lẻ.
Một ứng dụng dùng ref readonly trả trường từ object sống lâu, nhưng caller kỳ vọng snapshot không đổi khi thread khác cập nhật object; nhóm cần phân tích aliasing và đồng bộ.
Một thao tác gọi native bằng fixed ghim mảng dữ liệu nhưng trả con trỏ ra ngoài khối fixed, khiến GC di chuyển vùng nhớ sau đó; nhóm cần kiểm tra lifetime của pin và con trỏ.
Một thư viện dùng unsafe pointer ghi dữ liệu thẳng vào vùng managed nhưng GC chạy đồng thời, gây lỗi hiếm; nhóm cần kiểm tra pinning hoặc dùng bộ nhớ unmanaged có ownership rõ.
Một service dùng NativeMemory.Alloc để giảm áp lực GC nhưng không giải phóng ở nhánh timeout, làm bộ nhớ tiến trình tăng dù managed heap ổn định; nhóm cần theo dõi vùng native.
Một bộ nén nhận buffer thuê từ ArrayPool rồi truyền ReadOnlyMemory vào tác vụ nền, nhưng trả mảng ngay sau khi enqueue; nhóm cần xác định quyền sở hữu tới lúc tác vụ hoàn tất.
Một ứng dụng dùng ArrayPool cho các request đồng thời và giữ cùng buffer trong hai nơi vì lỗi logic cache, tạo dữ liệu xen kẽ; nhóm cần thiết kế cách chuyển quyền buffer giữa các giai đoạn.
Một chức năng parse UTF-8 dùng Span<byte> nhưng chuyển sang string ở mọi bước để tìm dấu phân cách, nên allocation giảm rất ít; nhóm cần đo các điểm chuyển đổi không cần thiết.
Một bộ phân tích log muốn lưu trường nhỏ lấy từ một chuỗi lớn bằng ReadOnlyMemory<char>, nhưng giữ toàn bộ chuỗi nguồn nhiều giờ; nhóm cần đánh giá chi phí giữ buffer lớn vì view nhỏ.
Một thư viện benchmark refactor sang Span<T> giảm cấp phát nhưng CPU lại tăng vì thêm kiểm tra biên và chuyển đổi định dạng; nhóm cần so sánh allocation với throughput bằng phép đo riêng.
Một nhóm dùng GC.GetAllocatedBytesForCurrentThread quanh đoạn async có thể chuyển thread, làm số liệu thiếu hoặc sai; nhóm cần chọn công cụ đo phù hợp với phạm vi tác vụ.
Một báo cáo dùng dotnet-counters thấy allocation rate cao nhưng không xác định được nơi cấp phát; nhóm cần tổ chức bước thu trace phân bổ và phân tích call stack.
Một nhóm lấy dump sau khi process gần hết RAM rồi chỉ xem managed heap, không phát hiện phần native memory bị giữ; nhóm cần phân biệt bộ nhớ managed, native và phần runtime dùng.
Một benchmark chạy một lần trong Debug và chọn phương án nhanh nhất theo Stopwatch, bỏ qua warmup, GC và tiered JIT; nhóm cần thiết kế so sánh có phương pháp.
Một dịch vụ cần giảm độ trễ p99 nhưng chỉ xem tổng thời gian CPU khi chạy benchmark, bỏ lỡ GC pause ở tải thật; nhóm cần kết hợp latency phân vị với bộ đếm GC.
Một bản tối ưu giảm 20% allocation ở máy x64 nhưng làm tăng bản sao struct trên ARM64, nên hiệu năng ngược nhau; nhóm cần chạy ma trận theo kiến trúc và runtime.
Một nhóm kết luận Span<T> luôn nhanh hơn array từ một microbenchmark, nhưng tình huống thực dùng dữ liệu rất nhỏ và JIT đã loại được bounds check; nhóm cần đối chiếu trường hợp đo.
Một ứng dụng nâng phiên bản .NET làm GC và JIT xử lý khác dù source không đổi, khiến kết quả thử tải cũ không còn phản ánh production; nhóm cần ghi lại runtime, cấu hình và input.
Một đội muốn bật NativeAOT cho thư viện xử lý tệp để giảm startup, nhưng hệ thống dựa vào reflection và dynamic loading; nhóm cần thử khả năng publish và kiểm chứng giới hạn trước khi cam kết.
Một phần mềm chạy lâu xuất hiện tăng Gen 2 và LOH chỉ khi bật tính năng xuất báo cáo, nhưng code không có biến global mới; nhóm cần tìm tham chiếu giữ buffer qua async callback và cache.
Một team định thay toàn bộ class bằng struct và mọi string bằng Span để giảm GC, nhưng API công khai và thao tác async bị ảnh hưởng; nhóm cần đánh giá cải tiến đo được và chi phí thay đổi thiết kế.