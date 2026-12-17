Khi thiết kế một đối tượng Python có thể dùng trực tiếp trong biểu thức điều kiện, bạn sẽ chọn triển khai __bool__ hay __len__ theo những quy tắc nào và kiểm tra kết quả ra sao?
Một đối tượng biểu diễn tập dữ liệu hỗ trợ cú pháp in nhưng chưa định nghĩa __contains__; Python sẽ tìm đường thực thi nào và bạn sẽ thử nghiệm thứ tự fallback như thế nào?
Trong một thư viện toán học, phép cộng giữa hai kiểu tự định nghĩa có thể gọi __add__ hoặc __radd__; bạn sẽ phân tích cơ chế lựa chọn phương thức và vai trò của NotImplemented ra sao?
Một kiểu giá trị hỗ trợ so sánh bằng nhau nhưng được dùng làm khóa dictionary; bạn sẽ thiết kế hợp đồng __eq__ và __hash__ thế nào để không làm hỏng phép tra cứu?
Tại sao một lớp ghi đè __eq__ mà không định nghĩa __hash__ có thể trở thành không hashable, và bạn sẽ quyết định có nên khôi phục khả năng băm bằng cách nào?
Khi một đối tượng trả về chuỗi dùng cho người đọc và chuỗi giúp debug, bạn sẽ phân biệt mục đích __str__ với __repr__ và xây các kiểm thử nào cho cả hai?
Một đối tượng tiền tệ cần hiển thị theo format specifier, bạn sẽ thiết kế __format__ thế nào để giữ hợp đồng định dạng rõ ràng mà không làm sai dữ liệu gốc?
Khi một lớp cần khống chế việc tạo instance bất biến, bạn sẽ phân chia trách nhiệm __new__ và __init__ ra sao, và trường hợp nào __init__ không được chạy?
Một kiểu đối tượng muốn có thể gọi như hàm, bạn sẽ thiết kế __call__ và cách quản lý trạng thái như thế nào để người dùng không nhầm nó với function thuần?
Khi muốn hỗ trợ cú pháp obj[index] cho một lớp tự viết, bạn sẽ cân nhắc __getitem__, lỗi chỉ số và kiểu khóa nào để tương thích với các quy ước Python?
Một kiểu container tự định nghĩa cần hỗ trợ phép gán và xóa phần tử bằng dấu ngoặc vuông; bạn sẽ phân biệt trách nhiệm của __setitem__ và __delitem__ ra sao?
Khi một đối tượng vừa có __iter__ vừa có __getitem__, Python chọn giao thức lặp thế nào và bạn sẽ thiết kế phép thử để không nhầm fallback cũ với iterator chủ động?
Bạn sẽ giải thích vì sao việc tự định nghĩa __len__ trả về số âm là vi phạm hợp đồng dữ liệu và thiết kế test để nhận diện vấn đề như thế nào?
Khi một API cần dùng đối tượng làm khóa trong set nhưng nội dung nội tại thay đổi được, bạn sẽ đánh giá rủi ro của hash phụ thuộc trạng thái và chọn thiết kế nào?
Một thư viện dùng isinstance và issubclass để kiểm tra kiểu của plugin; bạn sẽ phân biệt kế thừa danh nghĩa với việc tuân theo giao thức đối tượng như thế nào?
Khi một class tự định nghĩa hành vi toán tử nhưng không hỗ trợ loại operand kia, bạn sẽ quyết định lúc nào trả NotImplemented và lúc nào ném TypeError ra sao?
Một mô hình dữ liệu cần hỗ trợ in-place addition, bạn sẽ phân biệt __iadd__ với __add__ và đánh giá hậu quả đối với alias cùng chia sẻ tham chiếu thế nào?
Một đối tượng cần hoạt động với hàm built-in reversed, bạn sẽ quyết định triển khai __reversed__ hay dựa trên giao thức sequence và kiểm tra chi phí ra sao?
Khi dùng sorted cho một tập object riêng, bạn sẽ thiết kế giao thức thứ tự và giải thích giới hạn của việc chỉ viết __lt__ như thế nào?
Một đối tượng lưu tài nguyên native được gắn __del__ để dọn dẹp, bạn sẽ phân tích vì sao không nên dựa hoàn toàn vào thời điểm destructor và đề xuất hợp đồng sử dụng nào?
Một lớp cung cấp API động thông qua __getattr__, bạn sẽ phân biệt truy cập thuộc tính thiếu với lỗi phát sinh trong getter và giữ AttributeError đúng nghĩa ra sao?
Khi ghi đè __getattribute__ để log mọi truy cập, bạn sẽ tránh đệ quy vô hạn và giữ hoạt động của descriptor cùng thuộc tính nội bộ như thế nào?
Một mô hình đối tượng chặn việc gán property qua __setattr__, bạn sẽ xác định lúc nào phải gọi object.__setattr__ để tránh tự gọi lặp lại ra sao?
Khi class dùng __slots__ để giới hạn trường của instance, bạn sẽ cân nhắc bộ nhớ, __dict__, yếu tố kế thừa và weak reference trước khi áp dụng ra sao?
Một nhà phát triển tưởng mọi method bắt đầu bằng hai dấu gạch dưới đều tự động được Python gọi; bạn sẽ phân biệt special method lookup với truy cập attribute thông thường thế nào?
Bạn sẽ thiết kế một API chuỗi đối tượng có __iter__, __len__ và __contains__ thế nào để các giao thức nhất quán ngay cả khi nội dung thay đổi trong quá trình duyệt?
Khi hai lớp cha cung cấp cùng tên phương thức trong kế thừa nhiều lớp, bạn sẽ lần theo MRO để dự đoán kết quả lời gọi và kiểm chứng với __mro__ như thế nào?
Một hệ thống mixin gọi super() theo chuỗi nhưng một lớp cha gọi trực tiếp tên lớp khác; bạn sẽ phân tích vì sao thiết kế này làm đứt hợp tác theo MRO ra sao?
Khi super() được gọi từ một phương thức của lớp dẫn xuất, bạn sẽ giải thích nó bắt đầu tìm kiếm ở đâu trong MRO mà không đồng nhất với việc gọi đúng lớp cha trực tiếp?
Một thuộc tính cùng tên tồn tại trong instance.__dict__, class và base class; bạn sẽ dựng thứ tự tra cứu và đánh giá vai trò của data descriptor ra sao?
Khi một property ở lớp cha bị một giá trị bình thường có cùng tên trên instance cố ghi đè, bạn sẽ xác định property có ưu tiên hay không dựa trên điều kiện nào?
Một thư viện plugin dùng getattr(obj,name,default), bạn sẽ xem xét hành vi AttributeError của property và sự khác biệt với hasattr để tránh nuốt lỗi ngoài ý muốn ra sao?
Khi class kế thừa nhiều mixin có thuộc tính được cung cấp qua descriptor, bạn sẽ truy theo MRO và loại descriptor để giải thích kết quả quan sát như thế nào?
Một developer nhìn thấy obj.method là bound method nhưng Class.method chỉ là function; bạn sẽ giải thích cách descriptor tạo binding và cách truyền self trong hai cách gọi ra sao?
Khi một chương trình kiểm tra object.__dict__ để liệt kê trường nhưng class có __slots__ và descriptor, bạn sẽ đánh giá thiếu sót của phép quan sát này thế nào?
Bạn sẽ phân biệt trạng thái ở cấp class và cấp instance khi một mutable class attribute bị sửa qua nhiều đối tượng, và đề xuất thiết kế tránh chia sẻ ngoài ý muốn ra sao?
Một component muốn phát hiện property có tồn tại mà không kích hoạt getter có side effect, bạn sẽ chọn kỹ thuật introspection nào và nêu giới hạn của nó như thế nào?
Khi một subclass ghi đè __getattr__ còn base class có __getattribute__, bạn sẽ giải thích thứ tự gọi cùng điều kiện fallback dựa trên cơ chế tra thuộc tính nào?
Một decorator thêm logging cho function nhưng làm mất __name__ và __doc__, bạn sẽ sử dụng functools.wraps ra sao và kiểm tra metadata được bảo toàn như thế nào?
Khi một decorator nhận tham số cấu hình trước rồi mới nhận function đích, bạn sẽ giải thích cấu trúc decorator factory và thời điểm các closure được tạo ra sao?
Một hàm được gắn hai decorator theo thứ tự trên dưới, bạn sẽ lần theo thứ tự áp dụng và thứ tự thực thi khi gọi để xác minh side effect như thế nào?
Khi viết decorator chuyển đổi kết quả trả về, bạn sẽ giữ nguyên *args, **kwargs và các ngoại lệ của hàm gốc như thế nào để không phá hợp đồng API?
Một decorator dùng cache cấp module cho hàm có argument là list, bạn sẽ giải thích giới hạn hashability của functools.lru_cache và lựa chọn xử lý dữ liệu thế nào?
Khi dùng lru_cache cho method gắn với instance, bạn sẽ phân tích việc self tham gia cache key và nguy cơ giữ instance trong bộ nhớ ra sao?
Một decorator kiểm tra quyền truy cập được dùng trên cả hàm đồng bộ và async function, bạn sẽ thiết kế hai wrapper để không làm mất awaitable hay nuốt exception như thế nào?
Khi decorator đếm số lần gọi hoạt động sai trong môi trường nhiều thread, bạn sẽ xác định trạng thái chia sẻ ở closure và đề xuất cách đồng bộ phù hợp ra sao?
Một decorator che giấu lỗi bằng cách trả giá trị mặc định khiến code bên ngoài khó debug; bạn sẽ thiết kế chính sách bắt lỗi và logging như thế nào để không thay đổi ngầm contract?
Khi viết decorator đo thời gian thực thi nhưng không muốn thêm overhead lớn cho đường nóng, bạn sẽ tách quan sát instrumentation khỏi ngữ nghĩa hàm như thế nào?
Một class decorator thay thế class ban đầu bằng wrapper khác, bạn sẽ so sánh hậu quả với việc sử dụng metaclass hoặc __init_subclass__ trong thiết kế framework ra sao?
Khi gắn decorator lên một method rồi kết hợp @classmethod hoặc @staticmethod, bạn sẽ kiểm tra thứ tự bọc và cơ chế descriptor để bảo đảm lời gọi đúng như thế nào?
Một decorator tạo singleton bằng cách cache instance ở lần gọi đầu, bạn sẽ kiểm tra tác động tới isinstance, subclassing và vòng đời object như thế nào?
Một decorator sử dụng biến nonlocal để giữ state, bạn sẽ phân biệt trạng thái theo function đã trang trí với trạng thái theo từng lần gọi và rủi ro chia sẻ ra sao?
Khi một framework sử dụng decorator để đăng ký route ngay tại import, bạn sẽ thiết kế kiểm thử tránh phụ thuộc thứ tự import và đăng ký lặp lại thế nào?
Một decorator phải chấp nhận function có chữ ký đa dạng mà vẫn hỗ trợ static type checker, bạn sẽ khai báo ParamSpec và TypeVar như thế nào?
Khi người dùng inspect.signature trên hàm đã bọc, bạn sẽ giải thích vai trò __wrapped__ và giới hạn của functools.wraps trong việc bảo toàn chữ ký runtime ra sao?
Một decorator bắt buộc một tham số chỉ định phải có giá trị hợp lệ, bạn sẽ quyết định đặt kiểm tra tại lúc trang trí hay lúc gọi dựa vào yếu tố nào?
Khi một decorator được gọi lúc định nghĩa function thay vì mỗi lần function được gọi, bạn sẽ thiết kế ví dụ kiểm chứng khác biệt của hai thời điểm này ra sao?
Một plugin muốn sử dụng functools.singledispatch để chọn xử lý theo kiểu argument đầu tiên, bạn sẽ phân tích ưu nhược điểm so với if/elif và cơ chế đăng ký handler như thế nào?
Khi xây dựng container có thể lặp nhiều lần, bạn sẽ phân biệt đối tượng iterable với iterator và quyết định __iter__ nên trả gì trong mỗi kiểu thiết kế?
Một đối tượng iterator trả chính nó từ __iter__ nhưng không định nghĩa __next__, bạn sẽ giải thích lỗi giao thức và viết kiểm thử tối thiểu nào để phát hiện?
Khi một iterator đọc dòng từ mạng và đến cuối dữ liệu, bạn sẽ dùng StopIteration theo hợp đồng thế nào và phân biệt với lỗi kết nối thực tế ra sao?
Một iterator đã bị tiêu thụ hết được đưa vào hai vòng for liên tiếp, bạn sẽ phân tích vì sao vòng thứ hai không có dữ liệu và cách cung cấp iterable tái sử dụng thế nào?
Một phương thức __iter__ của collection tạo iterator mới mỗi lần được gọi, bạn sẽ thiết kế kiểm thử hai vòng lặp lồng nhau để xác minh không chia sẻ vị trí như thế nào?
Khi một hàm gọi next(iterator, sentinel), bạn sẽ giải thích cách phân biệt kết thúc dữ liệu với phần tử thật bằng cách nào để tránh va chạm sentinel?
Một pipeline đọc file lớn muốn tránh tạo list trung gian, bạn sẽ kết hợp iterator và các phép biến đổi lazy như thế nào để giới hạn bộ nhớ?
Một API nhận Iterable thay vì Iterator trong type annotation, bạn sẽ làm rõ kỳ vọng về khả năng duyệt lại và giới hạn không được đảm bảo thế nào?
Khi duyệt list và sửa cấu trúc container trong lúc lặp, bạn sẽ nhận diện các hành vi khó dự đoán và thiết kế lại đường xử lý như thế nào?
Một dự án dùng zip để ghép hai iterator có độ dài khác nhau, bạn sẽ quyết định có cần zip(strict=True) và giải thích hệ quả với dữ liệu bị bỏ qua ra sao?
Khi dùng itertools.tee để tách một iterator, hai consumer chạy với tốc độ rất khác nhau, bạn sẽ đánh giá lượng bộ nhớ đệm tích lũy và phương án thay thế thế nào?
Một người dùng itertools.groupby trên dữ liệu chưa sắp rồi nghĩ các key giống nhau sẽ gộp toàn cục, bạn sẽ giải thích việc nhóm theo các phần liên tiếp và kiểm chứng thế nào?
Khi một thư viện yêu cầu lặp ngược nhưng iterator chỉ hỗ trợ duyệt tiến, bạn sẽ chọn thu thập dữ liệu, thay đổi thiết kế hay triển khai __reversed__ theo tiêu chí nào?
Một iterator biểu diễn luồng tài nguyên ngoài có thể bị bỏ giữa chừng, bạn sẽ làm rõ trách nhiệm đóng tài nguyên và khả năng kiểm thử cleanup như thế nào?
Khi cần phân tích hiệu năng của phép lặp, bạn sẽ phân biệt iterator lazy với sequence có chỉ số ngẫu nhiên và đánh giá chi phí mỗi lần next ra sao?
Một giao thức lặp cần hỗ trợ bản ghi lỗi mà không nhầm StopIteration với lỗi nghiệp vụ, bạn sẽ thiết kế cách truyền kết quả và trạng thái lỗi như thế nào?
Một type hỗ trợ __getitem__ từ index 0 mà không có __iter__, bạn sẽ xác minh fallback sequence iteration và điều kiện kết thúc được Python sử dụng thế nào?
Một consumer sử dụng enumerate trên iterator vô hạn, bạn sẽ thiết kế điều kiện dừng tách khỏi nguồn như thế nào để không tạo vòng lặp vô hạn?
Một hàm dùng yield thay cho return thông thường, bạn sẽ giải thích sự khác biệt giữa lời gọi tạo generator và thời điểm code trong thân hàm được thực thi ra sao?
Khi một generator dùng yield nhiều lần nhưng được gọi next sau khi đã hoàn tất, bạn sẽ giải thích trạng thái exhaustion và điều kiện phát sinh StopIteration như thế nào?
Một generator cần nhận dữ liệu từ consumer qua send, bạn sẽ mô tả bước khởi động bằng next hoặc send(None) và cách kiểm tra thông điệp gửi vào ra sao?
Khi generator nhận ngoại lệ do consumer gửi qua throw, bạn sẽ thiết kế try/except trong generator thế nào để quyết định tiếp tục sinh dữ liệu hay dừng?
Một generator giữ file đang mở trong try/finally và consumer dừng trước cuối stream, bạn sẽ thiết kế cơ chế close hoặc with để tránh giữ tài nguyên như thế nào?
Khi generator bị close, bạn sẽ giải thích GeneratorExit và vì sao yield tiếp trong lúc xử lý đóng có thể gây RuntimeError ra sao?
Một generator con trả một giá trị cuối bằng return và generator cha dùng yield from, bạn sẽ giải thích nơi giá trị đó xuất hiện và cách kiểm tra đường truyền như thế nào?
Một pipeline phân trang dùng yield from để ủy quyền nguồn dữ liệu khác, bạn sẽ phân tích lợi ích và sự khác biệt với vòng for yield từng phần tử ra sao?
Khi generator vô tình raise StopIteration từ trong thân thay vì return, bạn sẽ giải thích việc chuyển thành RuntimeError và cách sửa cấu trúc điều khiển như thế nào?
Một generator expression được truyền vào sum thay vì list comprehension, bạn sẽ đánh giá tính lazy, bộ nhớ và thời điểm lỗi xảy ra như thế nào?
Khi truyền cùng một generator cho hai consumer, bạn sẽ giải thích vì sao có thể xảy ra hiện tượng tranh dữ liệu và thiết kế API tạo nguồn mới ra sao?
Một generator đang chạy dở mà bị tái nhập từ một lời gọi khác, bạn sẽ phân tích giới hạn reentrancy và thiết kế phương án tránh gọi lồng nhau như thế nào?
Khi viết generator pipeline dùng filter và map ở nhiều tầng, bạn sẽ nêu cách quan sát side effect và thứ tự thực thi thay vì giả định mọi dữ liệu được tính trước?
Một generator trả về dữ liệu từng phần nhưng nguồn phát sinh lỗi giữa chừng, bạn sẽ thiết kế contract giữa việc đã yield một phần và exception cuối như thế nào?
Một API nhận kết quả dưới dạng generator nhưng caller muốn biết số phần tử trước khi lặp, bạn sẽ thương lượng yêu cầu metadata, memory và tính một lần của nguồn ra sao?
Khi một generator dùng yield trong try và return trong finally, bạn sẽ phân tích tác động của cleanup lên completion và lỗi ban đầu như thế nào?
Một hệ thống tải dữ liệu lớn cần chunking có giới hạn kích thước và backpressure, bạn sẽ thiết kế generator cùng vòng lặp phía consumer như thế nào?
Một generator dùng context manager nội bộ và được giữ mà không duyệt, bạn sẽ xác định thời điểm tài nguyên thực sự được mở và cách kiểm thử việc trì hoãn thế nào?
Khi một đối tượng hỗ trợ async for, bạn sẽ thiết kế __aiter__ và __anext__ theo hợp đồng nào và phân biệt với iterable đồng bộ ra sao?
Một async iterator đến cuối nguồn và phát sinh StopIteration thay vì StopAsyncIteration, bạn sẽ chẩn đoán lỗi giao thức và sửa điều kiện dừng như thế nào?
Khi async generator đang đợi I/O và task bị hủy, bạn sẽ thiết kế khối finally và cách đóng tài nguyên sao cho không làm mất thông tin cancellation thế nào?
Một consumer thoát sớm khỏi async for trên async generator giữ kết nối mạng, bạn sẽ đánh giá việc đóng generator chủ động bằng aclose hoặc aclosing ra sao?
Một async context manager phải mở và đóng tài nguyên bất đồng bộ, bạn sẽ xây dựng __aenter__ và __aexit__ khác context manager đồng bộ như thế nào?
Khi viết decorator cho async generator, bạn sẽ phân biệt wrapper async function trả coroutine với wrapper trả async iterable để tránh làm hỏng async for ra sao?
Một async generator trả dữ liệu nhanh hơn consumer có thể xử lý, bạn sẽ giải thích backpressure trong mô hình async iteration và phương án giới hạn hàng đợi thế nào?
Một type checker nhận annotation AsyncIterator[T] trong khi implementation chỉ có __iter__, bạn sẽ lần theo sự khác biệt giao thức và chọn test runtime nào?
Một hệ thống muốn chuyển iterator đồng bộ chặn I/O thành async iterator, bạn sẽ đánh giá nguy cơ block event loop và phương án chạy I/O phù hợp ra sao?
Khi dùng asynccontextmanager từ contextlib, generator phải yield bao nhiêu lần mỗi lần vào context và bạn sẽ kiểm tra cleanup lúc lỗi như thế nào?
Một API file cần bảo đảm đóng handle khi code ở giữa khối with ném ngoại lệ, bạn sẽ thiết kế __enter__ và __exit__ với hợp đồng nào?
Khi __enter__ trả một đối tượng khác self, bạn sẽ giải thích biến sau as nhận giá trị gì và cách kiểm tra tài nguyên thực sự được quản lý như thế nào?
Một context manager muốn ghi log lỗi nhưng không muốn chặn exception của caller, bạn sẽ chọn giá trị trả về của __exit__ và kiểm tra exception propagation ra sao?
Khi __exit__ trả giá trị truthy, bạn sẽ giải thích hệ quả với ngoại lệ được ném bên trong with và thảo luận khi nào việc chặn lỗi là nguy hiểm?
Một context manager cần tạo tài nguyên tại __enter__ nhưng việc khởi tạo thất bại, bạn sẽ thiết kế cleanup phần khởi tạo dở dang như thế nào khi __exit__ không được gọi?
Một context manager dùng @contextmanager và yield đúng một lần, bạn sẽ tổ chức khối try/finally để đóng tài nguyên kể cả khi caller gặp lỗi ra sao?
Nếu một generator dùng @contextmanager vô tình yield hai lần, bạn sẽ dự đoán loại thất bại khi thoát context và thiết kế test kiểm tra hợp đồng như thế nào?
Một tác giả bắt exception ngay quanh yield trong @contextmanager rồi không ném lại, bạn sẽ phân tích vì sao lỗi của caller có thể bị nuốt và cách sửa thế nào?
Khi cần quản lý số lượng tệp thay đổi theo runtime, bạn sẽ dùng contextlib.ExitStack để đăng ký cleanup và phân tích thứ tự thoát như thế nào?
Một hàm có nhiều bước khởi tạo tài nguyên mà bước thứ ba thất bại, bạn sẽ sắp xếp ExitStack để giải phóng hai tài nguyên đã tạo ra sao?
Một ứng dụng dùng nested with cho khóa và connection, bạn sẽ phân tích thứ tự gọi __enter__ và __exit__ khi khối trong ném exception thế nào?
Một context manager chuyển cwd trong thời gian ngắn nhưng nhiều task cùng chia sẻ process, bạn sẽ đánh giá việc thay đổi trạng thái toàn cục và giới hạn an toàn ra sao?
Một thư viện cần context manager tùy chọn khi caller không cung cấp resource, bạn sẽ cân nhắc nullcontext và giữ giao diện nhất quán thế nào?
Khi muốn tự động gọi close trên một object có close nhưng chưa có context manager protocol, bạn sẽ áp dụng contextlib.closing và xác định hạn chế nào?
Một khối with dùng contextlib.suppress cho một loại lỗi cụ thể, bạn sẽ đặt phạm vi suppress và đánh giá nguy cơ che lỗi lập trình như thế nào?
Một decorator cần vừa hoạt động như context manager vừa bọc function, bạn sẽ đánh giá ContextDecorator và các ràng buộc về tái sử dụng context ra sao?
Khi tài nguyên yêu cầu await trong cleanup, bạn sẽ chọn AsyncExitStack thay cho ExitStack và đăng ký các callback bất đồng bộ ra sao?
Một API transaction có commit nếu thành công và rollback nếu lỗi, bạn sẽ thiết kế __exit__ để phân biệt đường kết thúc và không chặn ngoại lệ nghiệp vụ như thế nào?
Một người dùng dựa vào garbage collector để đóng socket thay vì context manager, bạn sẽ đánh giá tính xác định của cleanup và khả năng kiểm thử như thế nào?
Một context manager có thể được dùng lồng nhau nhiều lần trên cùng instance, bạn sẽ xác định yêu cầu reentrancy và quản lý stack trạng thái như thế nào?
Một dự án thêm annotation cho mọi hàm rồi giả định Python tự từ chối giá trị sai kiểu khi runtime, bạn sẽ giải thích phạm vi của type hints và kế hoạch kiểm chứng như thế nào?
Khi thiết kế hàm nhận đối tượng có method read mà không cần phụ thuộc class cụ thể, bạn sẽ cân nhắc typing.Protocol so với ABC theo tiêu chí nào?
Một Protocol mô tả method xử lý dữ liệu với signature rõ ràng, bạn sẽ kiểm tra tính tương thích cấu trúc bằng static type checker và test runtime như thế nào?
Khi sử dụng @runtime_checkable với Protocol, bạn sẽ giải thích giới hạn của isinstance trong việc xác minh đầy đủ chữ ký và hành vi như thế nào?
Một hàm generic nhận hai giá trị phải cùng kiểu và trả một giá trị cùng kiểu, bạn sẽ khai báo TypeVar để thể hiện ràng buộc tương quan ra sao?
Khi một TypeVar cần giới hạn trong vài loại cụ thể thay vì một base class chung, bạn sẽ phân biệt constrained TypeVar và bound TypeVar như thế nào?
Một decorator cần bảo toàn danh sách tham số của function đầu vào, bạn sẽ dùng ParamSpec cùng TypeVar để diễn đạt kiểu wrapper thế nào?
Một callback API nhận Callable[..., T] làm type hint, bạn sẽ giải thích vì sao dấu ba chấm làm mất thông tin về tham số và khi nào nên thay thế như thế nào?
Một phương thức fluent trả instance cùng kiểu với subclass, bạn sẽ cân nhắc typing.Self để hỗ trợ static analysis ra sao?
Khi một API có nhiều dạng đầu vào và kiểu trả về tương ứng, bạn sẽ dùng @overload để mô tả hợp đồng và giữ đúng một implementation runtime như thế nào?
Một team dùng typing.cast để sửa lỗi type checker và cho rằng cast đã chuyển đổi dữ liệu khi chạy, bạn sẽ chẩn đoán nhầm lẫn đó và chọn test phù hợp ra sao?
Một function trả Optional[str], người gọi thao tác như luôn có string; bạn sẽ trình bày các cách narrow kiểu trước khi dùng như thế nào?
Khi một dictionary dữ liệu API có các khóa bắt buộc và tùy chọn với kiểu khác nhau, bạn sẽ thiết kế TypedDict và NotRequired để diễn đạt cấu trúc ra sao?
Một library dùng Literal để phân biệt lựa chọn mode cố định, bạn sẽ giải thích lợi ích cho type checking và giới hạn runtime của annotation như thế nào?
Một dự án muốn cấm rebind một tên theo ý nghĩa typing.Final, bạn sẽ giải thích sự khác biệt giữa cảnh báo tĩnh và bất biến runtime ra sao?
Khi một class có field cấu hình thuộc cấp class nhưng type checker hiểu là thuộc instance, bạn sẽ khai báo ClassVar và giải thích tác động của nó thế nào?
Một API muốn gắn metadata kiểm tra hợp lệ vào annotation mà không biến nó thành kiểu mới, bạn sẽ dùng Annotated như thế nào và tách enforcement ở runtime ra sao?
Một framework lấy annotation bằng typing.get_type_hints, bạn sẽ đánh giá forward references, namespace và rủi ro thực thi biểu thức annotation trong dữ liệu không tin cậy như thế nào?
Một function nhận Iterable[str] rồi chuyển sang Iterator[str] trong khai báo, bạn sẽ đánh giá thay đổi contract về khả năng dùng lại nguồn ra sao?
Khi thiết kế annotation cho generator gửi vào số và yield chuỗi, bạn sẽ dùng Generator[YieldType, SendType, ReturnType] để diễn đạt ba vai trò như thế nào?
Một hàm có @contextmanager được annotate sai kiểu return của generator, bạn sẽ trình bày cách tách kiểu yield với kiểu context manager người gọi nhận như thế nào?
Một library lưu trạng thái plugin với NewType để tách định danh người dùng và định danh phiên làm việc, bạn sẽ giải thích kiểm tra tĩnh và biểu diễn runtime khác nhau ra sao?
Khi tham số kiểu được mô tả là covariant nhưng container lại cho phép cập nhật phần tử, bạn sẽ phân tích tính soundness và chọn giao diện đọc/ghi riêng như thế nào?
Một team xây bộ kiểm tra kiểu cho API public, bạn sẽ xác định phần nào dựa vào mypy hoặc pyright và phần nào buộc phải viết validation runtime như thế nào?
Khi một class định nghĩa một attribute bằng descriptor có __get__, bạn sẽ giải thích thứ tự Python chuyển truy cập obj.attr thành lời gọi descriptor như thế nào?
Một descriptor có cả __get__ và __set__ còn instance.__dict__ chứa khóa trùng tên, bạn sẽ phân tích loại descriptor và giá trị nào có ưu tiên khi đọc ra sao?
Một non-data descriptor có cùng tên với field trong instance.__dict__, bạn sẽ dự đoán cách tra cứu attribute và thiết kế test xác minh thế nào?
Một descriptor lưu trực tiếp giá trị vào self.value của descriptor, bạn sẽ phân tích vì sao trạng thái có thể bị chia sẻ giữa nhiều instance và sửa thiết kế ra sao?
Khi xây descriptor kiểm tra giá trị tuổi, bạn sẽ dùng __set__ để xác thực và xác định vị trí lưu trên từng instance như thế nào?
Một descriptor cần biết tên attribute được gán lúc tạo class, bạn sẽ dùng __set_name__(owner,name) trong thiết kế và xem xét trường hợp gắn vào class sau đó ra sao?
Khi truy cập descriptor từ chính class thay vì từ một instance, bạn sẽ xử lý nhánh obj is None trong __get__ và lựa chọn giá trị trả về như thế nào?
Một descriptor dùng WeakKeyDictionary để lưu trạng thái theo instance, bạn sẽ đánh giá yêu cầu weakref/hashability và sự tương tác với __slots__ như thế nào?
Khi tạo property bằng @property, bạn sẽ chỉ ra vai trò descriptor trong getter, setter và deleter và phương pháp xác minh quyền truy cập như thế nào?
Một class muốn tính toán attribute một lần rồi cache bằng cached_property, bạn sẽ giải thích cơ chế lưu cache và tác động của việc thay đổi dữ liệu nguồn như thế nào?
Khi áp dụng cached_property lên object dùng __slots__ không có __dict__, bạn sẽ xác định giới hạn và lựa chọn cache thay thế như thế nào?
Một descriptor __get__ truy cập lại obj.attr mà nó quản lý, bạn sẽ phát hiện đệ quy vô hạn và sửa đường truy cập backing storage như thế nào?
Khi một descriptor muốn cấm xóa attribute, bạn sẽ triển khai __delete__ hoặc ném AttributeError theo hợp đồng nào?
Một property ở base class được override bởi subclass bằng giá trị class thường, bạn sẽ kiểm tra thứ tự MRO và descriptor lookup để giải thích kết quả như thế nào?
Một developer tưởng decorator @staticmethod chỉ thay đổi cú pháp hiển thị, bạn sẽ giải thích vai trò non-data descriptor trong binding của method như thế nào?
Khi so sánh @classmethod với function method thông thường, bạn sẽ phân tích đối tượng được bind làm tham số đầu qua giao thức descriptor ra sao?
Một hệ thống schema có nhiều field cùng dùng một instance descriptor, bạn sẽ xác định vấn đề tên và trạng thái khi __set_name__ chạy nhiều lần như thế nào?
Khi một descriptor được dùng cho lazy loading và có khả năng ném ngoại lệ, bạn sẽ thiết kế quy ước AttributeError để không khiến getattr/hasattr hiểu sai ra sao?
Một thư viện kiểm tra descriptor bằng inspect.getattr_static thay vì getattr, bạn sẽ phân biệt kết quả thu được và trường hợp cần tránh kích hoạt side effect như thế nào?
Một class dùng descriptor để cưỡng chế quyền ghi nhưng dữ liệu vẫn có thể bị sửa qua __dict__, bạn sẽ đánh giá phạm vi bảo vệ và thiết kế lại API ra sao?
Một descriptor cần hỗ trợ phân cấp và nhiều instance nhưng vẫn tránh memory leak, bạn sẽ so sánh lưu trữ tại instance, weak mapping và external registry theo tiêu chí nào?
Khi một class Python được định nghĩa, bạn sẽ mô tả các bước tạo namespace, tính MRO, gọi metaclass và tạo class object theo thứ tự khái niệm nào?
Một metaclass tùy biến định nghĩa __prepare__, bạn sẽ sử dụng nó để kiểm soát namespace khi chạy class body và xem xét trường hợp nào thật sự cần?
Khi một framework dùng metaclass.__new__ để đăng ký field của class, bạn sẽ phân biệt tác vụ lúc tạo class với công việc khi tạo instance như thế nào?
Một metaclass ghi đè __call__ để kiểm soát khởi tạo instance, bạn sẽ phân biệt đường gọi type.__call__, __new__ và __init__ cùng rủi ro thay đổi hợp đồng ra sao?
Một nhóm triển khai singleton bằng metaclass, bạn sẽ xem xét inheritance, test isolation, thread safety và tác dụng phụ của cache instance như thế nào?
Khi hai base class dùng metaclass không tương thích, bạn sẽ giải thích nguyên nhân metaclass conflict và các chiến lược cấu trúc lại type hierarchy như thế nào?
Một plugin framework dùng metaclass để tự đăng ký subclasses, bạn sẽ so sánh với __init_subclass__ và class decorator theo độ phức tạp và khả năng bảo trì ra sao?
Khi __init_subclass__ được gọi lúc tạo subclass, bạn sẽ phân tích quan hệ với metaclass hooks và cách chuyển tham số khai báo class như thế nào?
Một class muốn có cú pháp GenericClass[T] để mô tả kiểu, bạn sẽ phân biệt __class_getitem__ với __getitem__ trên instance theo ngữ cảnh nào?
Một bộ tạo schema dùng metaclass để kiểm tra annotations nhưng type checker runtime không được kích hoạt, bạn sẽ xác định tầng enforcement và thời điểm báo lỗi như thế nào?
Khi một metaclass tạo class object rồi gắn descriptor vào class sau khi tạo, bạn sẽ giải thích vì sao __set_name__ có thể không chạy tự động và cách xử lý ra sao?
Một thư viện ORM tự khai báo field bằng descriptor và đăng ký bằng metaclass, bạn sẽ mô tả đường dữ liệu từ class body tới metadata và instance storage như thế nào?
Một người dùng tạo class động bằng type(name,bases,namespace) thay cho câu lệnh class, bạn sẽ xác định hook tạo lớp được kích hoạt và các khác biệt cần kiểm thử ra sao?
Một metaclass __new__ gọi super().__new__ không đúng cách làm mất xử lý descriptor, bạn sẽ đề xuất cách kiểm tra __set_name__, __init_subclass__ và các side effect như thế nào?
Khi một metaclass lưu registry class bằng tham chiếu mạnh và plugin liên tục nạp/xóa, bạn sẽ đánh giá memory lifetime và cân nhắc weak references ra sao?
Một class định nghĩa __mro_entries__ trên đối tượng dùng trong bases, bạn sẽ tìm hiểu cơ chế điều chỉnh base class và điểm cần kiểm tra với class creation như thế nào?
Một metaclass kiểm soát quyền gán thuộc tính class qua __setattr__, bạn sẽ phân biệt ghi vào class và ghi vào instance để dự đoán phạm vi áp dụng ra sao?
Một framework cần ngăn định nghĩa field trùng tên ngay trong class body, bạn sẽ cân nhắc __prepare__ với namespace tùy biến và so sánh phương án kiểm tra sau tạo lớp như thế nào?
Khi một ABC dùng ABCMeta để kiểm soát abstract methods, bạn sẽ phân tích ranh giới giữa yêu cầu triển khai trừu tượng và kiểm tra hành vi thực tế bằng test ra sao?
Một hệ thống dùng metaclass để cưỡng chế chuẩn plugin nhưng developer khó debug lỗi lúc import, bạn sẽ thiết kế thông báo lỗi, hook và cách cô lập test ra sao?
Một class decorator và metaclass cùng can thiệp cấu trúc class, bạn sẽ xác định thứ tự áp dụng, khả năng xung đột và điểm an toàn để thêm metadata như thế nào?
Một SDK Python muốn expose client hỗ trợ with, lặp qua kết quả và kiểm tra kiểu tĩnh, bạn sẽ thiết kế giao thức của client và chiến lược kiểm thử vòng đời như thế nào?
Một pipeline ETL đọc file lớn bằng generator, decorator đo thời gian và context manager quản lý handle, bạn sẽ phân tích thứ tự mở/đóng cùng trường hợp consumer dừng sớm ra sao?
Một framework nhận plugin class qua registry metaclass rồi trang trí method để thêm tracing, bạn sẽ phân biệt lỗi tạo class, lỗi decoration và lỗi gọi instance bằng phép thử nào?
Một API cấu hình dùng descriptors để xác thực, Protocol để mô tả hợp đồng và decorator để cache kết quả, bạn sẽ đánh giá tính nhất quán khi trường được cập nhật như thế nào?
Khi xây thư viện có thể mở rộng bằng subclass, bạn sẽ lựa chọn giữa metaclass, __init_subclass__, class decorator và hàm đăng ký tường minh theo các tiêu chí nào?
Một thư viện nội bộ cần ghi log việc tra thuộc tính, tránh side effect trong introspection và vẫn tương thích property, bạn sẽ thiết kế lớp công cụ debug như thế nào?
Một dịch vụ dùng async generator streaming cùng async context manager cho kết nối, bạn sẽ thiết kế đường cleanup trong các trường hợp hết stream, timeout và cancellation ra sao?
Một module được import nhiều lần trong các worker và decorator đăng ký handler có state cục bộ, bạn sẽ phát hiện đăng ký lặp, rò tài nguyên và race condition bằng phương pháp nào?
Một API public nhận Iterable[T] nhưng một implementation chỉ trả iterator dùng một lần, bạn sẽ xác định hợp đồng, tài liệu và phép thử tương thích cho consumer như thế nào?
Khi cần nâng cấp thư viện có descriptor/metaclass mà không làm vỡ plugin của người dùng, bạn sẽ xây bộ kiểm thử hành vi, typing và thứ tự hook để bảo vệ backward compatibility ra sao?
