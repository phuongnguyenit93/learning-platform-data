Một ứng dụng Python có nhánh xử lý hiếm khi được chạy nhưng chứa lỗi cú pháp, khiến cả module không thể import dù dữ liệu thực tế chưa bao giờ đi vào nhánh đó.
Một nhóm tối ưu hàm tính giá bằng cách nhìn mã nguồn rồi cho rằng mỗi dòng tương đương một lệnh máy, nhưng kết quả dis cho thấy một dòng Python có nhiều opcode và thao tác runtime.
Một bản nâng cấp CPython làm kết quả disassembly của cùng hàm khác trước, khiến bộ test so khớp chuỗi opcode cũ thất bại dù hành vi nghiệp vụ của hàm không thay đổi.
Một hàm có nhiều biểu thức hằng xuất hiện ở thời điểm định nghĩa, nhưng nhóm cho rằng tất cả phép tính đều thực hiện lại mỗi lần gọi và dùng benchmark để suy diễn sai chi phí.
Một công cụ phân tích AST của module để thống kê lời gọi hàm nhưng coi mọi nút cú pháp là lệnh bytecode được thực thi, khiến báo cáo hiệu năng không phản ánh thực tế runtime.
Một chương trình tạo hàm bằng compile và exec từ chuỗi cấu hình do người dùng nhập, khiến nội dung không tin cậy được thực thi trong process có quyền truy cập tài nguyên nội bộ.
Một nhóm biên dịch biểu thức bằng compile ở chế độ eval nhưng sau đó cố thực thi mã có câu lệnh gán, khiến lỗi biên dịch xuất hiện trước bước đánh giá dữ liệu.
Một lệnh CLI dùng eval để tính công thức khách hàng cung cấp và chỉ giới hạn danh sách biến truyền vào, nhưng lại có nguy cơ chạy thao tác ngoài mục đích tính toán thông thường.
Một hàm định nghĩa tham số mặc định là danh sách rỗng rồi thêm dữ liệu vào danh sách khi chạy, khiến các lượt gọi độc lập của API chia sẻ cùng nội dung mặc định qua thời gian.
Một hàm bên trong đọc tên biến đã khai báo ở scope ngoài nhưng có thêm phép gán cho tên đó tại nhánh khác, khiến runtime báo UnboundLocalError trước khi đi tới phép gán.
Một ứng dụng tạo nhiều lambda trong vòng lặp để xử lý từng trường dữ liệu, nhưng sau khi vòng lặp hoàn tất mọi callback cùng đọc giá trị biến lặp cuối cùng.
Một hàm trả closure dùng biến trạng thái của scope ngoài và được gọi sau khi hàm tạo đã return, khiến nhóm nhầm tưởng biến cục bộ phải biến mất ngay khi frame kết thúc.
Một decorator ghi nhận thời gian chạy được áp lên nhiều hàm, nhưng wrapper làm mất chữ ký và metadata khiến framework đăng ký endpoint sai tham số.
Một generator có print ở đầu thân hàm nhưng log chỉ xuất hiện khi caller bắt đầu lặp, khiến nhóm kiểm tra điểm bắt đầu thực thi sai khi tìm lỗi trong pipeline.
Một coroutine được tạo ra khi gọi async function nhưng chưa được await hoặc schedule, khiến một tác vụ dự kiến cập nhật cache thực tế không chạy trong toàn bộ request.
Một hàm có nhiều lớp try, except và finally nhưng bảng đếm opcode dựa trên phiên bản CPython cũ không còn phản ánh cấu trúc bytecode exception của interpreter mới.
Một công cụ ghi traceback sau lỗi nhưng chỉ lưu thông điệp exception mà không giữ frame và vị trí nguồn, khiến không thể truy ra vị trí opcode gây lỗi khi sự cố chỉ xuất hiện ở production.
Một lập trình viên bật sys.settrace để thu sự kiện từng dòng trên toàn bộ ứng dụng nhằm đo độ trễ, khiến chính công cụ theo dõi tạo overhead lớn và làm méo kết quả đo.
Một trình gỡ lỗi giữ nhiều đối tượng frame sau khi exception đã được xử lý, khiến các biến local trong stack cũ tiếp tục sống và bộ nhớ tăng trong suốt phiên debug.
Một module lớn chạy nhiều thao tác đọc file và tạo kết nối ngay ở top-level, khiến lệnh import vốn chỉ cần một hàm tiện ích cũng kéo dài thời gian khởi động dịch vụ.
Một dịch vụ import cùng module từ hai nơi và kỳ vọng câu lệnh khởi tạo ở top-level chạy lại, nhưng cache sys.modules làm trạng thái module tồn tại qua nhiều lượt import.
Một plugin được nạp bằng importlib với tên module khác so với tên đã import trước đó, khiến mã khởi tạo chạy thêm một lần và tạo hai singleton khác nhau trong cùng process.
Một dự án đặt file tên json.py cạnh entry point rồi phát hiện thư viện chuẩn bị che khuất khi import, khiến parser dùng nhầm module cục bộ thay vì gói mong đợi.
Một ứng dụng có hai module import qua lại và mỗi module truy cập thuộc tính bên kia ngay khi khởi tạo, khiến một module đang ở trạng thái khởi tạo dở gây lỗi khó hiểu.
Một nhóm sửa file nguồn của module trong process đang chạy rồi gọi import lần nữa để lấy bản mới, nhưng module cache vẫn giữ đối tượng và code cũ đang được tham chiếu.
Một bộ cài đóng gói bytecode .pyc tạo từ interpreter khác rồi cố phân phối như artifact dùng chung, khiến môi trường đích từ chối hoặc không thể chạy code object đó.
Một hệ thống tạo file .pyc trong thư mục chỉ đọc bị lỗi quyền, nhưng chương trình vẫn có thể import từ mã nguồn và nhóm tưởng cache bytecode luôn là điều kiện bắt buộc.
Một dự án có plugin dùng import hook tùy biến để tải module từ vị trí riêng, nhưng loader quên cung cấp metadata cần thiết khiến đường dẫn nguồn và thông báo lỗi không nhất quán.
Một chương trình Python chạy hàng loạt tệp nguồn theo đường dẫn tương đối, nhưng thứ tự sys.path khác giữa chạy file và chạy module làm cùng một lệnh import chọn hai gói khác nhau.
Một tính năng khởi động chậm được nhóm quy cho vòng lặp nghiệp vụ, nhưng profile startup cho thấy phần lớn thời gian nằm ở import, thực thi top-level và đăng ký plugin.
Một nhóm dùng sys.getrefcount để kiểm tra số biến đang trỏ tới object rồi nhận giá trị cao hơn số tên họ đếm được, khiến báo cáo về vòng đời tham chiếu của object không chính xác.
Một ứng dụng gọi del với tên biến giữ một đối tượng lớn rồi mong bộ nhớ được giải phóng ngay, nhưng object vẫn còn trong collection được giữ bởi module khác.
Một dịch vụ giữ danh sách tất cả request đã xử lý nhằm phục vụ debug, khiến bộ nhớ tăng theo thời gian dù từng request không còn được người dùng truy cập.
Một hàm tạo hai đối tượng Node trỏ lẫn nhau rồi xóa các tên biến ban đầu, khiến nhóm nhầm rằng reference counting tự xử lý mọi chu trình tham chiếu tức thì.
Một đối tượng chứa callback là bound method của chính một service khác, nhưng service không được giải phóng sau khi unregister một thành phần giao diện vì callback vẫn giữ tham chiếu tới instance.
Một closure dùng biến chứa buffer lớn để xử lý một lệnh được lưu vào bảng callback dùng lâu dài, khiến buffer không được giải phóng sau khi lệnh đã hoàn tất.
Một generator bị dừng giữa chừng khi consumer không duyệt tiếp, nhưng local variable giữ một batch dữ liệu lớn trong frame của generator vẫn còn sống.
Một traceback được lưu vào lịch sử lỗi trong bộ nhớ của ứng dụng, khiến cả chuỗi frame cùng các biến local trong những hàm bị lỗi tiếp tục giữ nhiều object không cần thiết.
Một ứng dụng giữ exception đã bắt trong một cache để phân tích sau, nhưng không giới hạn dung lượng cache và các traceback đi kèm khiến RSS tăng theo mỗi lỗi mới.
Một bộ đăng ký event của thư viện giữ các listener là bound method, khiến các object của màn hình đã đóng vẫn không bị thu hồi dù danh sách giao diện không còn chứa chúng.
Một đối tượng có phương thức __del__ được kỳ vọng giải phóng file descriptor đúng lúc khi tên biến mất, nhưng chương trình vẫn giữ một tham chiếu gián tiếp qua đối tượng khác.
Một nhóm dùng with để mở file trong một vòng lặp rồi nhận thấy thời điểm đóng file ổn định hơn cách chờ object bị hủy, nhưng code cũ vẫn dựa vào __del__ ở các nhánh lỗi.
Một bộ nhớ đệm dựa trên dict sử dụng khóa là đối tượng người dùng, khiến các object này tiếp tục tồn tại sau khi mọi màn hình không còn tham chiếu tới chúng.
Một cache sử dụng WeakKeyDictionary cho metadata tạm thời nhưng giá trị của một entry lại giữ tham chiếu mạnh tới chính đối tượng khóa, khiến entry khó biến mất như dự kiến.
Một ứng dụng dùng weakref để tham chiếu một session không cần sở hữu, nhưng giữa lúc kiểm tra weakref và truy cập lần sau object đã bị thu hồi nên thao tác thất bại không ổn định.
Một callback weakref được kỳ vọng luôn chạy ngay khi một object không còn tên biến nào, nhưng sự tồn tại của tham chiếu khác và chu trình object làm thời điểm callback không phù hợp giả định.
Một lớp gói tài nguyên chứa tham chiếu ngược từ resource về owner, khiến object graph tạo chu trình và thao tác giải phóng không diễn ra tại thời điểm nhóm đã dự đoán theo refcount.
Một class Python khai báo hàng triệu object nhỏ có cùng bộ thuộc tính, nhưng mỗi instance dùng dict riêng khiến RAM tăng mạnh so với mục tiêu thiết kế bộ dữ liệu.
Một nhóm chuyển một data class sang dùng __slots__ để giảm overhead mỗi instance rồi phát hiện code động gắn thêm thuộc tính mới không còn hoạt động như trước.
Một hệ thống sử dụng class có __slots__ và thêm cơ chế weakref cache, nhưng đối tượng không thể được tạo weak reference theo cấu hình slot hiện tại.
Một hàm dùng sys.getsizeof để báo tổng bộ nhớ của object chứa danh sách hàng triệu chuỗi, nhưng giá trị thu được chỉ phản ánh phần nông của container thay vì toàn bộ object graph.
Một báo cáo lấy số lượng object từ gc.get_objects rồi coi đó là toàn bộ đối tượng Python còn sống, bỏ qua những loại object không được cơ chế theo dõi GC đưa vào danh sách.
Một chương trình thêm rất nhiều phần tử vào list từng lượt và thấy bộ nhớ tăng theo các bước thay vì đúng bằng số byte của phần tử mới, khiến nhóm bỏ qua cơ chế dự trữ dung lượng của list.
Một pipeline sao chép list chứa các object mutable rồi sửa property của một phần tử trên bản sao, khiến dữ liệu danh sách nguồn cũng thay đổi dù hai list có danh tính riêng.
Một tác vụ đọc toàn bộ file vài gigabyte bằng read trước khi parse rồi giữ bản sao kết quả, khiến mức sử dụng RAM cao hơn nhiều so với kích thước dữ liệu đầu vào.
Một ứng dụng dùng memoryview để tránh copy một phần của bytes hoặc bytearray, nhưng view được giữ trong cache làm vùng dữ liệu gốc không thể được thu hồi sau khi tác vụ kết thúc.
Một thư viện dùng mmap cho file lớn rồi nhóm diễn giải kích thước virtual memory mapping như bộ nhớ vật lý đã chiếm ngay, khiến báo cáo khả năng mở rộng bị sai.
Một dịch vụ giải phóng rất nhiều object nhỏ sau mỗi batch nhưng chỉ số RSS không giảm tương ứng, khiến đội ngũ nhầm rằng mọi object đã xóa vẫn còn sống trong Python.
Một hệ thống trộn cấp phát object sống lâu và sống ngắn qua nhiều kích thước khác nhau, khiến memory footprint duy trì cao sau nhiều chu kỳ tải ngay cả khi lượng dữ liệu đang xử lý đã giảm.
Một chương trình trả một slice rất nhỏ của chuỗi hoặc byte buffer lớn rồi giữ lâu, khiến nhóm không kiểm tra phần dữ liệu nào được sao chép và phần nào có thể giữ lại backing storage.
Một dịch vụ tạo chu trình tham chiếu trong quá trình xử lý request nhưng đã tắt cyclic garbage collector để giảm độ trễ, khiến lượng object không thể thu hồi chỉ bằng reference counting tăng dần.
Một nhóm tắt gc bằng gc.disable để đo tác động lên CPU rồi kết luận mọi object sẽ không được giải phóng, dù phần lớn object không có chu trình vẫn mất tham chiếu cuối cùng và được thu hồi.
Một API gọi gc.collect sau từng request với hy vọng giảm RAM, nhưng latency phân vị cao tăng đáng kể khi có nhiều object được theo dõi và công việc thu gom lặp lại quá thường xuyên.
Một worker xử lý dữ liệu theo từng batch lớn và chỉ đo thời gian chạy bình quân, khiến những khoảng dừng do cyclic garbage collection bị che khuất trong số liệu throughput chung.
Một cấu hình GC được điều chỉnh theo một phiên bản CPython cụ thể rồi áp dụng nguyên xi cho phiên bản mới hơn, khiến nhóm đọc sai ý nghĩa số thế hệ và ngưỡng thu gom đang được hỗ trợ.
Một ứng dụng dùng gc.get_stats để so sánh số lượt thu gom trước và sau khi thay đổi cấu trúc object, nhưng đội ngũ không đối chiếu sự khác biệt phiên bản interpreter và môi trường chạy.
Một test tạo object có phương thức __del__ rồi giả định finalizer của các object trong chu trình luôn chạy theo thứ tự tạo, khiến trạng thái cuối của tài nguyên phụ thuộc hành vi dọn dẹp khó dự đoán.
Một đối tượng thực hiện resurrection bằng cách tự thêm mình vào danh sách toàn cục trong __del__, khiến nhóm ngạc nhiên khi object vẫn còn truy cập được sau khi quá trình finalization đã diễn ra.
Một bộ đếm số object sống được tính bằng việc theo dõi constructor và __del__, nhưng các object tạo chu trình và các trường hợp hồi sinh làm số liệu không khớp bộ nhớ thực tế.
Một công cụ debug dùng gc.get_referrers để truy tìm owner của object nhưng lại vô tình giữ các object kết quả trong danh sách lịch sử, làm chính thao tác chẩn đoán ngăn việc giải phóng.
Một lập trình viên thấy object không xuất hiện trong gc.get_objects rồi kết luận object đã được giải phóng, dù kiểu object đó có thể không được cyclic garbage collector theo dõi.
Một server pre-fork chạy khởi tạo dữ liệu lớn trước khi fork worker, nhưng các cập nhật object và hoạt động thu gom sau fork gây copy-on-write và làm mức dùng RAM toàn cụm cao hơn dự kiến.
Một ứng dụng tăng bộ nhớ sau khi import thư viện lớn và nhóm cố tối ưu bằng gc.collect, trong khi phần memory footprint đó là dữ liệu vẫn có tham chiếu cần được giữ đến hết process.
Một service tạo nhiều object Python nhỏ trong đợt tải cao rồi xóa chúng, nhưng allocator vẫn giữ các vùng cấp phát để tái sử dụng khiến RSS không trở về mức ban đầu ngay lập tức.
Một nhóm so sánh mức RAM còn trống trước và sau khi xóa list lớn rồi kết luận có memory leak, nhưng chưa phân biệt kích thước object còn sống với memory arena mà allocator chưa trả cho hệ điều hành.
Một chương trình sử dụng tracemalloc để tìm đoạn mã cấp phát nhiều nhất nhưng chỉ bật theo dõi sau khi service đã tải phần lớn cache, khiến snapshot không bao gồm các allocation trước đó.
Một nhóm lấy hai tracemalloc snapshot vào những thời điểm tải khác nhau rồi so sánh theo dòng mã mà không loại các nguồn nhiễu như import và test harness, khiến thứ hạng điểm nóng không ổn định.
Một báo cáo dùng tracemalloc.get_traced_memory để theo dõi dòng cấp phát theo thời gian nhưng chỉ xem peak mà không xem current, khiến mức tăng tạm thời bị hiểu nhầm là object leak kéo dài.
Một ứng dụng dùng tracemalloc để đối chiếu RSS và thấy phần bộ nhớ native do thư viện C tự malloc không được phản ánh đầy đủ, khiến nhóm đánh giá thấp mức dùng bộ nhớ của process.
Một hệ thống bật tracemalloc với nhiều frame traceback trong môi trường xử lý hàng nghìn request mỗi giây, khiến chi phí đo đạc tạo thêm bộ nhớ và làm thay đổi latency của ứng dụng.
Một lập trình viên dùng sys.getsizeof cho một cấu trúc dữ liệu lồng nhau để giải thích số RSS của process, nhưng báo cáo bỏ sót object được tham chiếu và các thành phần memory native.
Một đội ngũ sử dụng chỉ số peak RSS từ resource.getrusage để xác định bộ nhớ hiện đang được dùng, khiến biểu đồ không giảm dù dữ liệu tạm đã được giải phóng.
Một nhóm giám sát process bằng psutil thấy RSS lớn nhưng không phân biệt phần memory dùng riêng với những trang dùng chung, khiến ước tính tổng RAM của nhiều worker bị cộng trùng.
Một ứng dụng tạo nhiều thread để xử lý I/O và sau đó thấy virtual memory tăng đáng kể, nhưng nhóm quy toàn bộ mức tăng cho Python object mà chưa xét vùng stack dự trữ cho thread.
Một hệ thống thu thập số object Python được cấp phát qua sys.getallocatedblocks ở hai thời điểm nhưng so sánh trực tiếp với dung lượng byte của heap, khiến số object và số byte bị đánh đồng.
Một bộ xử lý dùng functools.lru_cache không giới hạn với khóa chứa ID mỗi request mới, khiến vùng nhớ cache tiếp tục phình ra mặc dù những response cũ không còn được dùng.
Một service dùng cached_property trên các đối tượng tồn tại suốt phiên người dùng để lưu kết quả phân tích lớn, khiến object giữ thêm dữ liệu sau một lần truy cập và memory footprint tăng theo thời gian.
Một ứng dụng ghi nhớ toàn bộ kết quả parse JSON trong một dict cache, nhưng chỉ làm sạch khi dịch vụ khởi động lại khiến chiến lược giải phóng object không còn phù hợp lưu lượng tăng dài hạn.
Một pipeline tạo nhiều asyncio.Task rồi giữ task trong danh sách global để xem kết quả sau, nhưng không xóa các task đã xong và exception cùng traceback tiếp tục được giữ trong bộ nhớ.
Một công cụ chuyển đổi file lớn thực hiện read toàn bộ rồi tạo nhiều bản bytes tạm cho từng phép biến đổi, khiến peak memory vượt giới hạn container dù kích thước file đầu vào không quá lớn.
Một ứng dụng CPython dùng ThreadPoolExecutor để xử lý phép tính số học thuần Python trên nhiều lõi CPU, nhưng benchmark không tăng throughput như kỳ vọng dù máy có rất nhiều core.
Một dịch vụ xử lý request chủ yếu chờ HTTP và database tạo nhiều thread, nhưng nhóm kết luận GIL khiến mọi I/O hoàn toàn tuần tự và bỏ qua thời gian GIL được nhả khi chờ hệ thống.
Một worker tính hash bằng thư viện có phần thực thi native và người viết giả định mọi thao tác native đều giữ GIL, khiến cách lựa chọn thread hay process không được kiểm chứng bằng profile thực tế.
Một chương trình hai thread cùng cập nhật một biến đếm qua chuỗi thao tác đọc, tính và gán nhưng không dùng khóa, khiến kết quả cuối thiếu lượt cập nhật dưới tải nhiều luồng.
Một đội ngũ cho rằng GIL tự bảo vệ tính nhất quán của mọi cấu trúc dữ liệu dùng chung, nhưng một thao tác nghiệp vụ gồm nhiều bước vẫn bị chen ngang và tạo trạng thái không hợp lệ.
Một ứng dụng duyệt dict ở một thread trong lúc thread khác thay đổi kích thước dict, khiến thao tác duyệt phát sinh lỗi hoặc trả trạng thái không nhất quán.
Một nhóm điều chỉnh sys.setswitchinterval để chữa data race trên các biến dùng chung, nhưng lỗi chỉ khó tái hiện hơn mà không có bảo đảm đồng bộ dữ liệu.
Một dịch vụ dùng threading.Lock bảo vệ cache nhưng một nhánh code giữ lock trong lúc gọi callback có thể gọi lại cache, khiến cùng thread rơi vào tình huống chờ khóa của chính mình.
Một thao tác cần lấy hai lock bảo vệ tài khoản nguồn và đích, nhưng hai thread đặt thứ tự lấy lock ngược nhau và cùng bị kẹt khi thực hiện chuyển tiền.
Một pipeline dùng threading.Condition để chờ hàng đợi có dữ liệu nhưng chỉ kiểm tra điều kiện bằng if, khiến một lần thức không phù hợp trạng thái thật dẫn tới xử lý phần tử không tồn tại.
Một ứng dụng gọi queue.Queue.task_done không tương ứng với số lần lấy phần tử, khiến thread gọi queue.join đợi mãi hoặc phát sinh lỗi đếm tác vụ đã hoàn tất.
Một server tạo thread nền không có cơ chế hủy rồi khởi động lại component nhiều lần, khiến số thread và tài nguyên hệ thống tăng theo thời gian dù giao diện cũ đã đóng.
Một nhóm đánh dấu mọi thread làm daemon để process thoát nhanh, nhưng khi shutdown dữ liệu đang được ghi trong các thread nền bị bỏ dở mà không có bước kết thúc an toàn.
Một thư viện sử dụng threading.local lưu user context, nhưng ứng dụng dùng pool thread tái sử dụng giữa các request và không xóa trạng thái, khiến request mới thấy thông tin cũ.
Một ứng dụng chuyển xử lý CPU nặng từ thread sang ProcessPoolExecutor nhưng hàm cần chạy nằm trong closure khó pickle, khiến worker process không nhận được công việc đã gửi.
Một chương trình dùng multiprocessing trên môi trường có cơ chế spawn nhưng lại đặt việc tạo process ở top-level module, khiến tiến trình con import module và tạo thêm process ngoài dự kiến.
Một dịch vụ xây cache lớn ở process cha rồi dùng multiprocessing với cơ chế fork, nhưng nhóm không đánh giá các socket và khóa được kế thừa làm process con hoạt động khó dự đoán.
Một chương trình dùng nhiều process xử lý batch nhỏ nhưng mỗi nhiệm vụ phải serialize đối tượng Python lớn để gửi giữa process, khiến chi phí IPC vượt lợi ích song song CPU.
Một nhóm dùng multiprocessing.shared_memory cho vùng dữ liệu lớn rồi không thống nhất bên nào có trách nhiệm close và unlink, khiến phân đoạn shared memory còn tồn tại sau khi job thất bại.
Một hệ thống sử dụng Pool.map để xử lý mọi bản ghi nhưng tải mỗi task rất không đều, khiến một số worker rảnh từ sớm trong khi nhóm còn phải đợi các phần việc rất lớn.
Một tác vụ có tính toán CPU nặng và phần gọi dịch vụ bên ngoài, nhưng nhóm chỉ đo tổng thời gian nên chọn thread pool thay vì tách hai giai đoạn có tính chất tải khác nhau.
Một dịch vụ có hàng trăm coroutine I/O nhưng callback bên trong dùng time.sleep để chờ, khiến event loop bị chặn và các task khác cùng chậm dù chúng không tranh chấp GIL.
Một coroutine gọi trực tiếp thư viện xử lý ảnh đồng bộ tốn CPU trên event loop, khiến độ trễ của các request khác tăng dù ứng dụng được triển khai dưới ASGI.
Một chương trình gọi asyncio.to_thread cho một phép tính Python thuần CPU với kỳ vọng tự động chạy song song trên mọi lõi, nhưng giới hạn GIL của build CPython hiện tại làm kết quả khác dự kiến.
Một ứng dụng trộn threading và asyncio rồi gọi hàm thay đổi event loop từ thread khác không qua API an toàn luồng, khiến callback chạy sai thời điểm hoặc sinh lỗi trong log.
Một dịch vụ dùng signal handler để dừng worker thread nhưng đặt logic đăng ký tín hiệu trong thread phụ, khiến runtime báo lỗi do giới hạn xử lý tín hiệu của Python ở thread chính.
Một hệ thống đánh giá bản CPython hỗ trợ chế độ free-threaded nhưng vẫn giả định extension C cũ tự động thread-safe, khiến khả năng chạy không GIL cần được rà soát trước khi triển khai.
Một nhóm dùng hai interpreter khác nhau để chạy cùng chương trình đa luồng rồi so sánh kết quả như thể mọi implementation Python có hành vi GIL và chính sách đồng bộ giống nhau.
Một chương trình sử dụng ThreadPoolExecutor nhưng quên thu kết quả từ Future, khiến exception trong tác vụ nền không được xử lý và lệnh chính báo hoàn tất dù nhiều tác vụ thất bại.
Một service thực hiện shutdown pool trong lúc vẫn nhận request mới, khiến một số task bị từ chối và những task đã gửi không có chính sách chờ hoàn tất hoặc hủy rõ ràng.
Một nhóm đo tốc độ hàm bằng thời gian đồng hồ thực rồi nhận kết quả thay đổi khi máy chỉnh giờ hệ thống, khiến so sánh hiệu năng giữa hai bản phát hành không ổn định.
Một lập trình viên chỉ gọi hàm cần tối ưu đúng một lần bằng timeit với đầu vào nhỏ rồi kết luận thuật toán nhanh nhất, dù chi phí import và khởi tạo dữ liệu lấn át phần tính toán thực tế.
Một phiên bản CPython mới có cơ chế tối ưu các đường thực thi thường gặp, khiến nhóm dùng duy nhất lần chạy đầu để so sánh bytecode mà không xét ảnh hưởng khởi động và warm-up.
Một ứng dụng chạy cProfile rồi sắp xếp kết quả theo số lần gọi, nhưng những hàm được gọi nhiều nhất lại rất ngắn nên không tương ứng với điểm nghẽn tổng thời gian.
Một báo cáo pstats chỉ xem thời gian tự thân của từng hàm mà bỏ qua cumulative time, khiến một hàm điều phối chậm do gọi nhiều hàm con bị coi là không đáng chú ý.
Một pipeline tải dữ liệu từ nhiều dịch vụ có wall time cao nhưng CPU time rất thấp, khiến nhóm tập trung tối ưu vòng lặp Python thay vì phân tích thời gian chờ I/O.
Một dịch vụ xử lý ảnh có phần lớn CPU nằm trong thư viện native, nhưng profiler chỉ cho thấy thời gian trong một lời gọi Python nên nhóm không định vị được hàm C thực sự tiêu tốn tài nguyên.
Một kỹ sư bật profiler ghi sự kiện từng hàm trong toàn bộ production và thấy độ trễ tăng, khiến dữ liệu benchmark có thể phản ánh chi phí instrumentation nhiều hơn hiệu năng bình thường.
Một nhóm sử dụng profiler lấy mẫu để phân tích tải thật nhưng thời lượng lấy mẫu quá ngắn, khiến các đường chạy hiếm và các hàm chỉ chạy rất nhanh không xuất hiện trong báo cáo.
Một chương trình có nhiều thread chờ khóa, nhưng biểu đồ CPU mẫu không thể hiện rõ thời gian chờ, khiến nhóm nhầm hiện tượng lock contention với thiếu công suất xử lý số học.
Một hàm có nhiều dòng thao tác khác nhau nhưng cProfile chỉ trả thời gian ở mức hàm, khiến nhóm không biết đoạn nào bên trong hàm tạo object tạm nhiều nhất.
Một API có thời gian phản hồi biến động theo kích thước payload, nhưng benchmark chỉ dùng một bản ghi cố định và bỏ qua độ phân bố đầu vào ngoài đời thực.
Một thay đổi tối ưu mã nguồn giúp microbenchmark nhanh hơn nhưng p95 latency của toàn dịch vụ xấu đi do tăng allocation và gây thu gom rác thường xuyên hơn.
Một nhóm so sánh hai bản build trên các máy có mức tải nền và chế độ CPU khác nhau rồi khẳng định nhanh hơn vài phần trăm, dù sai số đo chưa được kiểm soát.
Một chương trình tối ưu hàm chiếm dưới một phần trăm CPU dựa trên ước đoán chủ quan, khiến toàn bộ throughput hầu như không thay đổi sau một đợt refactor lớn.
Một pipeline gọi extension C cho từng phần tử của mảng với hàng triệu lời gọi nhỏ, khiến chi phí qua ranh giới Python–native lớn hơn thời gian tính toán bên trong mỗi lời gọi.
Một bài toán thao tác số học trên mảng lớn đang chạy chậm trong vòng for Python, nhưng nhóm chuẩn bị tự viết extension C++ trước khi thử xử lý theo batch bằng thư viện native đã có.
Một extension C tạo object Python trong mỗi lượt gọi nhưng không quản lý đúng số tham chiếu mới nhận được, khiến bộ nhớ process tăng qua mỗi batch dù code Python không lưu kết quả.
Một extension giữ lại con trỏ tới object Python lấy từ một borrowed reference sau khi container sở hữu ban đầu bị thay đổi, khiến về sau có thể truy cập bộ nhớ không còn hợp lệ.
Một wrapper C++ sử dụng RAII cho vùng nhớ native nhưng không quản lý đúng ownership của PyObject khi đưa dữ liệu về Python, khiến object bị giải phóng quá sớm trong một nhánh lỗi.
Một hàm native gọi Py_DECREF hoặc thao tác trên object Python khi thread không có trạng thái interpreter và cơ chế đồng bộ phù hợp, khiến ứng dụng lỗi không ổn định dưới tải đa luồng.
Một extension thực hiện lời gọi I/O blocking kéo dài trong khi giữ GIL ở một bản CPython có GIL, khiến các thread Python khác không được tiến hành như kỳ vọng.
Một extension nhả GIL để thực hiện tính toán native dài rồi gọi callback Python ngay trong đoạn không có GIL mà chưa khôi phục trạng thái thread phù hợp, khiến runtime có nguy cơ sập.
Một module C++ có hàm tính toán native ném exception qua lớp wrapper nhưng không chuyển nó thành lỗi Python ở ranh giới API, khiến tiến trình bị kết thúc thay vì trả exception để caller xử lý.
Một dịch vụ ghi nhận segmentation fault trong thư viện mở rộng sau khi nâng cấp compiler, nhưng code bao bên ngoài bằng try/except không thể cô lập được lỗi truy cập bộ nhớ native.
Một extension cho phép Python tạo memoryview trên buffer native rồi giải phóng vùng nhớ trước khi view ngừng được sử dụng, khiến consumer truy cập dữ liệu đã bị thu hồi.
Một gói mở rộng C++ được build thành wheel chỉ cho một ABI và kiến trúc máy cụ thể, nhưng hệ thống phát hành lại đưa cùng artifact lên nhiều nền tảng khiến việc import module thất bại.
Một nhóm dùng những thành phần CPython C API thay đổi giữa các phiên bản rồi công bố wheel như thể tương thích mọi phiên bản Python, khiến bản nâng cấp interpreter làm gói native không còn dùng được.
Một tiện ích native tối ưu thao tác mã hóa nhưng không có test trường hợp dữ liệu rỗng, Unicode, đầu vào sai và lỗi allocation, khiến lỗi hiếm xuất hiện thành crash thay vì exception Python.
Một nhóm định chuyển một thuật toán sang C/C++ vì profile cho thấy Python tốn CPU, nhưng chưa tính chi phí build, kiểm thử memory safety, tương thích ABI và việc triển khai trên các hệ điều hành đích.
