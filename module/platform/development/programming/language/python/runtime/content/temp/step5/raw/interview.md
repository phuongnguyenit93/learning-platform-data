Khi một tệp Python có lỗi SyntaxError trước khi bất kỳ dòng lệnh nghiệp vụ nào được chạy, bạn mô tả các bước CPython xử lý mã nguồn từ giải mã văn bản đến token, AST và tạo code object như thế nào?
Một đội dùng ast.parse để kiểm tra cú pháp đầu vào rồi cho rằng chương trình chắc chắn chạy được, bạn phân biệt thành công ở bước phân tích cú pháp với lỗi khi biên dịch và thực thi như thế nào?
Một script dùng compile với chế độ exec, eval và single cho cùng một đoạn mã, bạn xác định kiểu đầu vào hợp lệ và cách kết quả thực thi khác nhau giữa các chế độ như thế nào?
Một hàm Python có thể được gọi hàng nghìn lần mà CPython không cần phân tích lại toàn bộ mã nguồn mỗi lần, bạn giải thích vai trò của code object và frame được tạo cho lời gọi như thế nào?
Khi xem thuộc tính co_consts, co_names và co_varnames của code object, bạn suy ra loại dữ liệu nào được quyết định khi biên dịch và dữ liệu nào chỉ có ở execution frame lúc chạy?
Một lập trình viên thay đổi nội dung file .py nhưng ứng dụng vẫn thực thi mã cũ từ một package đã import, bạn phân biệt cache trong sys.modules với file bytecode .pyc như thế nào?
Một thư viện phân phối các tệp .pyc trên nhiều phiên bản Python và gặp lỗi nhận diện mã bytecode, bạn giải thích mức phụ thuộc phiên bản của định dạng bytecode CPython và cách phát hành phù hợp ra sao?
Một package dùng __pycache__ với cơ chế kiểm tra thời điểm sửa file nhưng môi trường build sao chép tệp làm mất độ chính xác timestamp, bạn đánh giá các chế độ invalidation bytecode và cách kiểm chứng kết quả như thế nào?
Một đội xem đầu ra dis của cùng một hàm ở hai phiên bản CPython rồi thấy opcode khác nhau, bạn thiết kế phương pháp so sánh hành vi mà không phụ thuộc opcode nội bộ cố định ra sao?
Một hàm có vòng lặp rất nóng được CPython tối ưu bằng bytecode chuyên biệt ở runtime trên một phiên bản có hỗ trợ, bạn phân biệt mã đã biên dịch ban đầu với cơ chế adaptive specialization và cách đo hiệu quả như thế nào?
Một nhóm cho rằng chỉ cần bật cờ tối ưu -O là thuật toán Python sẽ được biên dịch thành mã máy nhanh hơn, bạn xác định những thay đổi thực tế của chế độ tối ưu và phép đo cần có như thế nào?
Một ứng dụng dùng assert để kiểm tra quyền truy cập dữ liệu rồi chạy khác khi bật python -O, bạn phân biệt kiểm tra phát triển với điều kiện nghiệp vụ bắt buộc tại runtime như thế nào?
Một hàm trong module nhận biến toàn cục được sửa sau lúc import, bạn giải thích việc truy cập global name ở runtime thay vì đóng băng giá trị tại thời điểm biên dịch ra sao?
Khi đổi biến cục bộ thành nonlocal trong một hàm lồng nhau, code object xuất hiện free variables và cell variables, bạn phân tích cách closure liên hệ với môi trường thực thi như thế nào?
Một closure giữ một object lớn lâu hơn dự kiến sau khi hàm bên ngoài trả về, bạn mô tả mối liên hệ giữa cell, frame, closure và chuỗi tham chiếu giữ sống object như thế nào?
Một hàm Python gọi đệ quy nhiều cấp rồi vấp giới hạn đệ quy, bạn phân biệt số frame cần quản lý với dung lượng C stack và rủi ro khi tăng giới hạn tùy tiện như thế nào?
Một ứng dụng dùng sys._getframe để truy cập biến cục bộ của caller và hoạt động khác trên một interpreter khác CPython, bạn đánh giá sự phụ thuộc vào chi tiết triển khai và thiết kế giao diện ít ràng buộc như thế nào?
Một traceback chứa tên file và vị trí dòng nhưng source đã thay sau lần triển khai, bạn phân biệt metadata trong code object với văn bản nguồn được công cụ chẩn đoán đọc lại như thế nào?
Một lập trình viên đặt breakpoint trong trình gỡ lỗi và thấy hiệu năng khác hẳn bản production, bạn xác định chi phí tracing hoặc profiling hook trong quá trình thực thi CPython như thế nào?
Một thư viện đọc AST để tự động sửa code nhưng gặp lỗi khi đi qua các phiên bản Python có cấu trúc node thay đổi, bạn thiết kế kiểm thử biến đổi mã và xác minh AST mới trước khi biên dịch ra sao?
Một công cụ dùng ast.literal_eval để đọc cấu hình và cho rằng mọi đầu vào không tin cậy đều an toàn tuyệt đối, bạn phân tích ranh giới không thực thi mã với rủi ro sử dụng tài nguyên như thế nào?
Một project dùng exec để thực thi plugin với dict globals và locals khác nhau rồi gặp hành vi tên biến không như mong đợi, bạn giải thích quy tắc phân giải namespace và cách cô lập plugin thực tế như thế nào?
Một ứng dụng dùng importlib.reload để cập nhật module trong tiến trình đang chạy nhưng các nơi import tên trực tiếp vẫn giữ object cũ, bạn giải thích cơ chế cache và tham chiếu sau reload như thế nào?
Hai module import lẫn nhau và một module chỉ mới được khởi tạo một phần khi module kia đọc thuộc tính, bạn truy vết import cycle qua sys.modules và thứ tự thực thi module như thế nào?
Một ứng dụng CLI nhập thư viện nhưng thư viện tự mở kết nối khi import, gây khó kiểm thử và khởi động chậm, bạn thiết kế ranh giới giữa thao tác import, khởi tạo ứng dụng và chạy logic như thế nào?
Một package chứa extension module và Python module có tên trùng nhau trên nhiều nền tảng, bạn xác định loader và thứ tự phân giải module để tránh nạp sai phiên bản như thế nào?
Một trình chạy thử nghiệm thực hiện nhiều lần cùng một hàm trong một tiến trình và thấy cache ảnh hưởng kết quả, bạn xác định state tồn tại ở module, object và interpreter qua các lượt gọi như thế nào?
Một tác vụ asyncio có nhiều điểm await nhưng dữ liệu tính toán CPU thuần vẫn chiếm trọn event loop, bạn liên hệ bước thực thi bytecode với khả năng nhường quyền của coroutine như thế nào?
Một generator giữ biến cục bộ và đối tượng file sau khi yield, dù caller đã thoát hàm gọi ban đầu, bạn giải thích thời gian sống trạng thái tạm dừng và cách đóng generator như thế nào?
Một công cụ dùng inspect.signature và reflection cho hàm được bọc decorator nhưng mất chữ ký và tên gốc, bạn thiết kế wrapper và metadata để công cụ runtime quan sát đúng như thế nào?
Một nhóm đặt niềm tin vào thứ tự thực thi các biểu thức phụ bên trong một câu lệnh phức tạp mà chưa có test, bạn xác định cách phân tích ngữ nghĩa ngôn ngữ thay vì đoán qua bytecode của một bản CPython như thế nào?
Một ứng dụng khởi tạo hàng triệu object nhỏ rồi giải phóng nhanh nhưng RSS không trở về mức ban đầu, bạn phân biệt reference counting, cyclic GC, allocator và bộ nhớ hệ điều hành như thế nào?
Một đội đọc sys.getrefcount cho cùng object ở nhiều vị trí và thấy con số cao hơn số biến tham chiếu đã đếm, bạn giải thích các tham chiếu tạm và giới hạn phép đo này như thế nào?
Một object bị xóa tên biến cuối cùng trong mã nguồn nhưng vẫn tồn tại vì được lưu trong container hoặc callback, bạn xác định reference graph và thời điểm decref cuối có thể xảy ra như thế nào?
Một lớp tự lưu tham chiếu đến chính nó, khiến chỉ xóa biến bên ngoài không thu hồi ngay object, bạn giải thích vai trò của cyclic garbage collector bên cạnh reference counting như thế nào?
Hai object giữ tham chiếu vòng nhau và đều có phương thức __del__, bạn xác định cách kiểm tra khả năng thu gom trên CPython hiện đại và tránh giả định lỗi thời về mọi chu trình có finalizer như thế nào?
Một destructor Python cần gửi sự kiện mạng để xác nhận giao dịch, nhưng thời điểm gọi __del__ thay đổi theo tham chiếu còn sống và cách thoát tiến trình, bạn thiết kế cleanup tường minh thay thế như thế nào?
Một tài nguyên file được giải phóng khi object bị thu gom trên máy phát triển nhưng bị giữ lâu ở interpreter khác, bạn đánh giá sự khác biệt giữa ngữ nghĩa ngôn ngữ và chi tiết reference counting CPython như thế nào?
Một nhóm dùng gc.collect sau mỗi request để giảm bộ nhớ nhưng độ trễ lại tăng và RSS ít đổi, bạn đo nguyên nhân bộ nhớ tăng để quyết định khi nào nên kích hoạt GC thủ công như thế nào?
Một ứng dụng có hàng triệu object kiểu đơn giản và nhóm tin rằng gc.get_objects phải liệt kê được mọi object, bạn phân biệt object được GC theo dõi với object không nằm trong danh sách tracked như thế nào?
Một vòng đời cache chứa nhiều tuple và dict nhưng trạng thái gc.is_tracked khác nhau giữa các object tương tự, bạn giải thích tối ưu tracking của CPython và hạn chế dựa vào trạng thái này như thế nào?
Một hệ thống muốn điều chỉnh gc thresholds sau khi thấy các đợt thu gom ảnh hưởng độ trễ, bạn xây benchmark theo đúng phiên bản runtime và loại workload nào để tránh tinh chỉnh tùy tiện?
Một job dài hạn giữ danh sách mọi bản ghi từng xử lý để phục vụ debug, khiến heap tăng đều dù gc.collect không giải phóng được, bạn phân biệt rò rỉ do object còn reachable với chu trình không được thu gom như thế nào?
Một thư viện dùng weakref để gắn metadata vào object, nhưng một số kiểu built-in hoặc class có slots không hỗ trợ weak references, bạn kiểm tra khả năng tạo weakref và thiết kế fallback như thế nào?
Một class dùng __slots__ để giảm bộ nhớ mỗi instance nhưng sau đó không thể gắn thuộc tính mới hoặc tạo weakref, bạn đánh giá trade-off và các slot đặc biệt cần khai báo như thế nào?
Một cache dùng WeakValueDictionary để tránh giữ object không cần thiết, nhưng object biến mất sớm ngay sau khi lấy, bạn thiết kế quyền sở hữu mạnh ở consumer và chiến lược nạp lại như thế nào?
Một chương trình đăng ký weakref callback để dọn tài nguyên quan trọng khi object biến mất, bạn xác định những bảo đảm không nên suy ra từ lịch thu gom và xây API close rõ ràng ra sao?
Một hệ thống cần biết object nào giữ một model lớn sau khi request hoàn tất, bạn kết hợp gc.get_referrers với heap snapshot và cách tránh tạo thêm tham chiếu do công cụ đo như thế nào?
Một ứng dụng tăng heap khi mở rồi đóng giao diện nhiều lần, bạn phân biệt chu trình callback còn sống, tham chiếu từ registry và độ trễ GC qua các vòng lặp tái hiện như thế nào?
Một dịch vụ bắt đầu tracemalloc sau khi đã khởi tạo phần lớn dữ liệu rồi cho rằng snapshot phản ánh mọi cấp phát từ đầu tiến trình, bạn đánh giá thời điểm bật tracing và giới hạn số liệu như thế nào?
Hai bản tracemalloc snapshot khác nhau cho thấy một file tăng nhiều byte, bạn sử dụng compare_to và traceback thống kê để phân biệt nơi cấp phát với nơi giữ sống dữ liệu như thế nào?
Một quá trình Python gọi extension C để cấp phát buffer lớn nhưng tracemalloc chỉ ghi nhận mức tăng nhỏ hơn RSS thực tế, bạn xác định những cấp phát native ngoài phạm vi truy vết và công cụ đo bổ sung như thế nào?
Một server xuất hiện nhiều arena còn được giữ bởi allocator dù object đã giải phóng, bạn phân biệt phân mảnh, lớp kích thước của pymalloc và bộ nhớ thực sự còn reachable như thế nào?
Một thao tác tạo hàng triệu chuỗi trung gian khiến peak memory cao dù kết quả cuối nhỏ, bạn thiết kế pipeline hoặc iterator để giảm thời gian sống của object trung gian ra sao?
Một bản tối ưu dùng string interning để mong mọi chuỗi bằng nhau đều là cùng một object, bạn phân biệt bảo đảm của ngôn ngữ với chi tiết cache của CPython như thế nào?
Một thuật toán sao chép list chứa object lồng nhau nhưng bộ nhớ và hành vi cập nhật bị thay đổi ngoài ý muốn, bạn phân biệt shallow copy, deep copy và tham chiếu chia sẻ như thế nào?
Một hàm trả memoryview của buffer rồi caller giữ view sau khi chủ sở hữu muốn đóng hoặc thay kích thước buffer, bạn phân tích export của buffer protocol và hợp đồng vòng đời dữ liệu như thế nào?
Một pipeline xử lý file dùng mmap để giảm thao tác sao chép nhưng vùng ánh xạ vẫn sống sau khi đóng một phần object, bạn thiết kế quản lý vòng đời của mapping và view như thế nào?
Một ứng dụng khởi tạo nhiều process từ một tiến trình Python đang dùng nhiều bộ nhớ, bạn phân biệt copy-on-write sau fork với mức RSS và chi phí thực tế khi các trang bị sửa như thế nào?
Một dịch vụ chạy nền có memory usage tăng theo số request nhưng giảm sau khi reset cache toàn cục, bạn thiết kế phép thử để tách memory leak thực sự khỏi chính sách lưu trữ có chủ đích như thế nào?
Một hệ thống đo bộ nhớ bằng sys.getsizeof cho list các object rồi đánh giá sai tổng footprint, bạn phân biệt kích thước shallow với chi phí dữ liệu tham chiếu và bộ cấp phát như thế nào?
Một extension C trả về PyObject* nhưng không nêu rõ new reference hay borrowed reference, khiến chương trình đôi lúc crash hoặc rò rỉ, bạn thiết kế quy tắc ownership và tài liệu giao tiếp C API như thế nào?
Một chương trình tạo C extension trong vòng lặp và số refcount của object tăng sau mỗi lần gọi hàm native, bạn lập kế hoạch kiểm tra các nhánh Py_INCREF, Py_DECREF và xử lý lỗi như thế nào?
Một extension lưu borrowed reference trong cấu trúc tồn tại sau khi caller giải phóng object, bạn giải thích nguy cơ use-after-free và điều kiện chuyển sang strong reference ra sao?
Một C extension gọi Py_DECREF trước khi hoàn tất thao tác với một object, sau đó tiếp tục truy cập con trỏ đã mất sở hữu, bạn xác định điểm chuyển quyền và ranh giới sử dụng hợp lệ như thế nào?
Một extension tạo Python tuple bằng các hàm C API có hành vi lấy quyền sở hữu reference khác nhau, bạn tổ chức bảng ownership theo từng API và kiểm tra đường lỗi như thế nào?
Một hàm C extension trả NULL khi không có lỗi Python nào được đặt, khiến caller nhận SystemError khó hiểu, bạn xác định hợp đồng giữa giá trị trả về và trạng thái exception của C API như thế nào?
Một wrapper native trả PyObject* hợp lệ nhưng để pending exception từ nhánh trước, khiến lỗi xuất hiện ở bước gọi sau, bạn kiểm tra tính nhất quán của trạng thái lỗi qua từng nhánh như thế nào?
Một extension xây list gồm nhiều object Python nhưng cấp phát thất bại giữa chừng, bạn thiết kế cleanup để giải phóng chính xác các reference đã sở hữu và trả lỗi hợp lệ như thế nào?
Một C extension giữ con trỏ thô vào vùng dữ liệu của object Python sau khi nhả khóa bảo vệ hoặc thay đổi vòng đời object, bạn xác định điều kiện pin dữ liệu và lifetime cần có như thế nào?
Một ứng dụng tạo nhiều instance của extension type có chu trình tham chiếu nhưng C type không tham gia cyclic GC, bạn xác định vai trò traverse, clear và cờ hỗ trợ GC như thế nào?
Một extension có cấu trúc C chứa PyObject* và destructor tự free vùng native nhưng quên giảm reference đến object Python, bạn phân biệt cleanup tài nguyên C với quản lý Python reference như thế nào?
Một thư viện Python bọc tài nguyên C++ bằng capsule, nhưng object Python và đối tượng C++ không có hợp đồng sở hữu rõ, bạn thiết kế destructor callback và thời điểm giải phóng an toàn như thế nào?
Một nhóm dùng ctypes để gọi shared library nhưng khai báo sai argtypes và restype, làm con trỏ bị cắt ngắn trên nền tảng 64-bit, bạn thiết kế kiểm chứng ABI và chữ ký C như thế nào?
Một module cffi nhận con trỏ tới buffer bytes rồi giữ con trỏ sau lời gọi khi object nguồn có thể bị thu hồi, bạn xác định yêu cầu giữ buffer sống và xử lý copy như thế nào?
Một extension C++ ném exception xuyên qua hàm export C dùng cho CPython mà không chuyển thành Python exception, bạn thiết kế boundary bắt lỗi và ánh xạ trạng thái thất bại như thế nào?
Một nhóm biên dịch extension cho phiên bản CPython cụ thể rồi phát hành cùng một wheel cho mọi phiên bản, bạn phân biệt CPython ABI, limited API, abi3 và điều kiện tương thích như thế nào?
Một thư viện xử lý vector lớn có phần lõi viết bằng C++ nhưng chi phí gọi qua Python cao khi gọi từng phần tử, bạn xác định kích thước batch và thiết kế API giảm lượt chuyển qua ranh giới native như thế nào?
Một extension nhận NumPy array từ Python nhưng giả định dữ liệu luôn contiguous và đúng dtype, khiến truy cập native sai ở một view bị cắt bước, bạn thiết kế validation shape, strides và alignment như thế nào?
Một native function nhận buffer writable nhưng code Python truyền bytes bất biến, bạn xác định kiểm tra buffer protocol và cách tạo bản sao an toàn khi cần sửa dữ liệu như thế nào?
Một API dùng memoryview để xử lý không sao chép dữ liệu nhưng vô tình tạo bytes mỗi lần gọi extension, bạn xác định điểm phát sinh copy và đo tác động băng thông bộ nhớ như thế nào?
Một nhóm cho rằng C extension tự động nhanh hơn Python với mọi kiểu dữ liệu, bạn thiết kế benchmark bao gồm chi phí chuyển kiểu, cấp phát, kiểm tra lỗi và tính toán thực tế như thế nào?
Một ứng dụng CPU-bound chạy hai Python thread và không đạt tốc độ gấp đôi trên bản CPython có GIL, bạn giải thích ranh giới thực thi Python bytecode và cách chọn mô hình song song như thế nào?
Một chương trình xử lý nhiều kết nối I/O chuyển từ tuần tự sang ThreadPoolExecutor và cải thiện throughput, bạn giải thích vì sao tác vụ chờ I/O có thể có lợi dù runtime dùng GIL như thế nào?
Một extension thực hiện phép tính C dài và không tương tác với Python object trong lúc tính, bạn xác định khi nào an toàn nhả GIL và điều kiện lấy lại khóa trước khi dùng C API như thế nào?
Một C extension nhả GIL nhưng vẫn đọc và sửa PyObject qua con trỏ trong vùng code không được bảo vệ, bạn xác định race và cách tổ chức vùng truy cập Python object hợp lệ như thế nào?
Một ứng dụng dùng Python threading.Lock cho cache nhưng vẫn có deadlock do hai thread lấy hai khóa khác thứ tự, bạn phân tích vì sao GIL không thay thế chiến lược đồng bộ nghiệp vụ như thế nào?
Một chương trình dựa vào tính nguyên tử quan sát được của thao tác list hoặc dict trong một bản CPython, bạn đánh giá độ bền của giả định này khi thay phiên bản hoặc dùng build free-threaded như thế nào?
Một chương trình Python tạo thread phụ rồi main thread thoát trước khi tác vụ hoàn tất, bạn phân tích khác biệt daemon và non-daemon thread, chính sách join và khả năng hủy tác vụ như thế nào?
Một tác vụ worker bị kẹt vì gọi Future.result trong khi toàn bộ executor thread đang chờ kết quả của chính nhau, bạn truy vết chu kỳ phụ thuộc và thiết kế tránh thread-pool deadlock như thế nào?
Một tác vụ CPU-bound chuyển từ threads sang ProcessPoolExecutor nhưng chậm hơn vì object cần pickle rất lớn, bạn xác định chi phí truyền dữ liệu và tiêu chí chọn kích thước chunk như thế nào?
Một ứng dụng dùng multiprocessing với start method fork trong tiến trình đã có thread nền và phát sinh hành vi không ổn định, bạn đánh giá lựa chọn spawn hoặc forkserver và cách khởi tạo tài nguyên như thế nào?
Một hàm chạy được trong thread nhưng không thể gửi vào process pool vì closure hoặc tài nguyên chứa bên trong không thể pickle, bạn thiết kế ranh giới nhiệm vụ và dữ liệu trao đổi ra sao?
Một job xử lý video dùng nhiều process nhưng mỗi process sao chép một mô hình lớn, khiến tổng RSS vượt giới hạn máy, bạn lựa chọn vùng nhớ chia sẻ, batching hoặc kiến trúc worker như thế nào?
Một chương trình có nhiều thread cùng sửa biến đếm mà không đồng bộ, bạn phân biệt race ở cấp thao tác nghiệp vụ với quan sát kết quả ngẫu nhiên trên một lịch chạy cụ thể như thế nào?
Một thư viện cần tương tác với subinterpreter ở phiên bản Python có hỗ trợ nhưng đang giữ global state trong C extension, bạn phân tích nguy cơ chia sẻ trạng thái và yêu cầu an toàn theo interpreter như thế nào?
Một nhóm muốn thử GIL riêng cho từng interpreter và cho rằng mọi extension dùng static global đều an toàn, bạn thiết kế phép kiểm tra tương thích module state, allocator và phân tách tài nguyên ra sao?
Một sản phẩm chuyển sang build CPython free-threaded ở phiên bản có hỗ trợ tùy chọn, bạn kiểm tra khả năng runtime đang bật GIL và mức sẵn sàng của các extension trước khi đo song song như thế nào?
Một C extension cũ giả định luôn có GIL và cập nhật biến global không khóa, khi chạy với build free-threaded phát sinh race, bạn thiết kế chiến lược bảo vệ state và đánh giá chi phí như thế nào?
Một ứng dụng thử chế độ free-threaded thấy tốc độ đơn luồng giảm nhưng công việc đa luồng cải thiện, bạn xây phép đo so sánh theo workload, cấu hình build và mức tiêu thụ bộ nhớ như thế nào?
Một thư viện phát hành wheel cho CPython thông thường và free-threaded build trên nhiều nền tảng, bạn xác định cách tách ABI tag và kiểm thử đường gọi native phù hợp như thế nào?
Một hệ thống sử dụng contextvars để gắn request ID qua async task nhưng đổi sang thread pool và mất ngữ cảnh, bạn phân biệt cơ chế context propagation giữa task và thread như thế nào?
Một ứng dụng chạy cả asyncio và thread executor rồi ghi log sai thứ tự do dữ liệu được chia sẻ, bạn thiết kế ranh giới sở hữu và đồng bộ khi chuyển giữa hai mô hình như thế nào?
Một module native tạo callback vào Python từ thread do C++ tự tạo, bạn xác định yêu cầu gắn thread state và sự tương thích với nhiều interpreter khi gọi C API như thế nào?
Một nhóm nhận xét GIL khiến mọi đối tượng Python không thể xuất hiện race và bỏ khóa dữ liệu khỏi code, bạn xây tình huống phản chứng có thao tác gồm nhiều bước để kiểm tra tính đúng như thế nào?
Một chương trình chậm sau khi thay một đoạn code bằng async nhưng phần lớn thời gian dành cho tính toán thuần CPU, bạn dùng phép đo nào để phân biệt scheduling overhead với chi phí tính toán như thế nào?
Một API xử lý dữ liệu chạy chậm trên production dù test microbenchmark của hàm thuần tính nhanh, bạn thiết kế profiling đầu-cuối để phân chia thời gian I/O, parse, cấp phát và tính toán như thế nào?
Một đội dùng time.time để đo các lời gọi cực ngắn và nhận số liệu nhiều lần bằng không, bạn chọn clock phù hợp và cách lặp phép đo để giảm nhiễu như thế nào?
Một người đo thời gian chạy thuật toán bằng timeit nhưng bỏ qua bước warm-up và khác biệt giữa lần gọi đầu với lần gọi sau, bạn thiết kế benchmark có so sánh cold và steady-state như thế nào?
Một benchmark Python chạy cùng mã trên máy tính xách tay đang thay đổi tần số CPU và nhiều process nền, bạn thiết kế lần đo lặp, đối chứng và báo cáo độ phân tán như thế nào?
Một ứng dụng cần xác định thời gian CPU thực so với thời gian chờ I/O nhưng chỉ đo wall time, bạn kết hợp các đồng hồ thời gian và phân tích chênh lệch theo workload như thế nào?
Một profile cProfile cho thấy hàm điều phối có cumulative time rất cao nhưng self time thấp, bạn phân biệt thời gian tự thân của hàm với thời gian ở các lời gọi con như thế nào?
Một hệ thống dùng cProfile để tối ưu tuyến request nhưng kết quả khác hẳn production do profiling overhead, bạn lựa chọn khi nào dùng deterministic profiler hoặc sampling profiler như thế nào?
Một hàm được gọi hàng triệu lần hiện nổi bật trong thống kê pstats nhưng tổng thời gian chỉ chiếm tỷ lệ nhỏ, bạn xác định ưu tiên tối ưu theo tổng thời gian, số lần gọi và khả năng cải thiện ra sao?
Một module dùng line profiler để tìm dòng tốn thời gian nhưng các thao tác dưới native extension gộp trong một dòng, bạn phân tích giới hạn độ phân giải của công cụ này như thế nào?
Một dịch vụ có độ trễ p99 tăng mạnh nhưng thời gian trung bình gần như không đổi, bạn thiết kế phép đo theo phân vị và phân biệt tail latency với throughput như thế nào?
Một đội dùng flame graph từ sampling profiler và cho rằng độ rộng khung là thời gian chính xác tuyệt đối của mọi lời gọi, bạn giải thích cơ chế lấy mẫu và cách đối chiếu thống kê như thế nào?
Một ứng dụng bị chậm khi tạo nhiều object nhỏ và profiler CPU không chỉ ra một hàm nóng rõ rệt, bạn kết hợp allocation profiling, tracemalloc và số liệu GC như thế nào?
Một hàm tạo list mới ở mỗi vòng lặp rồi truyền sang C extension, bạn đo chi phí cấp phát và copy trước khi quyết định chuyển sang iterator hoặc buffer như thế nào?
Một nhóm thay mọi vòng lặp Python bằng list comprehension và cho rằng luôn nhanh hơn, bạn xây benchmark với dữ liệu, side effect và áp lực bộ nhớ tương đương như thế nào?
Một chương trình chuyển tính toán số từ Python loop sang NumPy vectorization nhưng dùng nhiều array trung gian lớn, bạn đánh giá trade-off thời gian CPU, băng thông và peak memory như thế nào?
Một quy trình phân tích dữ liệu gọi C extension từng phần tử và đo thấy overhead chiếm đa số, bạn xác định cách chuyển sang xử lý mảng theo khối trước khi viết thêm mã C như thế nào?
Một thư viện muốn dùng Cython để tăng tốc hàm nhưng chỉ thêm decorator mà không khai báo kiểu dữ liệu, bạn phân tích tỷ lệ thời gian vẫn chạy ở Python object layer như thế nào?
Một nhóm muốn thay phần nóng bằng Rust, C hoặc C++ nhưng chưa có kết quả profiling ổn định, bạn lập tiêu chí xác định nút thắt, chi phí bảo trì và khả năng tận dụng thư viện sẵn có như thế nào?
Một thuật toán native rất nhanh nhưng wrapper Python chuyển hàng triệu object Python thành struct C, bạn đo tổng chi phí API qua ranh giới ngôn ngữ để đánh giá lợi ích ròng như thế nào?
Một lỗi hiệu năng xuất hiện sau khi nâng phiên bản CPython và bytecode có tối ưu mới, bạn thiết kế benchmark so sánh chính xác compiler flags, dependency, runtime build và dataset như thế nào?
Một dịch vụ Python thỉnh thoảng dừng lâu đúng thời điểm thu gom rác, bạn kết hợp gc.callbacks, số liệu độ trễ và allocation profile để xác minh tương quan như thế nào?
Một nhóm sử dụng py-spy hoặc profiler lấy mẫu bên ngoài tiến trình trong môi trường có giới hạn quyền hệ điều hành, bạn đánh giá khả năng gắn profiler và mức ảnh hưởng đến dữ liệu nhạy cảm như thế nào?
Một ứng dụng có peak RSS cao trong lần tải dữ liệu đầu nhưng ổn định sau đó, bạn thiết kế phép kiểm tra cold start và steady-state để không báo nhầm memory leak như thế nào?
Một hàm C extension bị crash nhưng traceback Python chỉ chỉ tới dòng gọi, bạn xây quy trình gỡ lỗi bằng build debug, symbol native và công cụ memory sanitizer như thế nào?
Một extension C++ ghi vào buffer vượt chiều dài mà Python cấp phát, nhưng lỗi chỉ lộ khi garbage collection chạy, bạn xác định ranh giới kiểm tra kích thước và công cụ phát hiện memory corruption như thế nào?
Một nhóm muốn cho C extension nhả GIL để tăng throughput nhưng hàm vẫn gọi callback Python bên trong vòng tính toán, bạn phân chia đoạn native an toàn và điểm cần lấy lại interpreter lock như thế nào?
Một thư viện sử dụng Py_LIMITED_API để tạo wheel abi3 nhưng vô tình gọi macro hoặc hàm private của CPython, bạn thiết kế quy trình kiểm tra header, biểu tượng liên kết và phiên bản tối thiểu như thế nào?
Một dự án đóng gói phần mở rộng C++ cho Windows, Linux và macOS nhưng binary chỉ chạy trên máy build, bạn lập ma trận wheel tag, thư viện liên kết, kiến trúc và kiểm thử cài đặt như thế nào?
Một sản phẩm cần lựa chọn giữa tối ưu Python thuần, multiprocessing, vectorization và native extension, bạn xây tiêu chí quyết định dựa trên profiler, dữ liệu chia sẻ, độ trễ và chi phí vận hành như thế nào?
